# ABOUTME: Compares saved obligations, retaining prior checks and historical results during plan updates.

import json
import re

from record import IDENT, WITHDRAWN, Task, dependency_cycles, section_match


def obligations(spec):
    conditions = spec.conditions()
    return {i: [' '.join(s.split()) for s in [statement, *conditions[i]]]
            for i, statement, _, _ in spec.items()}


def valid_row(row):
    return (isinstance(row, list) and bool(row) and
            all(isinstance(s, str) and s.strip() for s in row) and
            (len(row) >= 2 or WITHDRAWN.search(row[0])))


def baseline(plan):
    def unique_entries(pairs):
        entries = {}
        for key, value in pairs:
            if key in entries:
                raise ValueError(f'duplicate entry for {key}')
            entries[key] = value
        return entries

    body = plan.section('Requirement baseline')
    if body is None:
        return None
    match = re.fullmatch(r'\s*```json\n(.*?)\n```\s*', body, re.S)
    if not match or plan.headings().count('requirement baseline') != 1:
        raise ValueError('malformed or duplicate requirement baseline')
    try:
        data = json.loads(match.group(1), object_pairs_hook=unique_entries)
    except ValueError as exc:
        raise ValueError(f'unreadable requirement baseline: {exc}') from exc
    if not isinstance(data, dict) or not data or any(
            not IDENT.fullmatch(i) or not valid_row(row) for i, row in data.items()):
        raise ValueError('invalid requirement baseline entries')
    return data


def differences(before, after):
    return {i for i in before.keys() | after.keys() if before.get(i) != after.get(i)}


def replace_section(text, name, body):
    match = section_match(text, name)
    if not match:
        raise ValueError(f'missing ## {name}')
    return text[:match.start(1)] + '\n\n' + body + '\n\n' + text[match.end(1):]


def compare(plan, tasks, spec):
    """Prepare every edit in memory. An invalid input must not erase the last comparison."""
    before = baseline(plan)
    after = obligations(spec)
    if not after or not all(valid_row(row) for row in after.values()):
        raise ValueError('need a current statement and scenario or criterion for every ID')
    changes = differences(before, after) if before is not None else set()
    active = {i for i, row in after.items() if not WITHDRAWN.search(row[0])}
    added = {i: set(after[i][1:]) - set(before[i][1:]) for i in changes & active & (before or {}).keys()}
    edges = {}
    for tid, task in tasks:
        for problem in task.header_problems():
            raise ValueError(f'{tid}: {problem}')
        edges[tid] = task.depends()
    if dependency_cycles(edges):
        raise ValueError('cannot replan a dependency cycle')
    unaffected = set()
    contracts = plan.section('Contracts and verification') or ''
    for a, b in re.findall(r'^- Unchanged (T\d+) -> (T\d+) — \S.+$', contracts, re.M):
        if a not in edges.get(b, []):
            raise ValueError(f'{a} -> {b} is not a prerequisite edge')
        unaffected.add((a, b))

    direct, affected, missing = {}, set(), set()
    for tid, task in tasks:
        if task.ident() != tid or set(edges[tid]) - edges.keys():
            raise ValueError(f'{tid}: resolve task identity and prerequisites before comparing')
        ids = set(task.covers())
        if ids - active:
            raise ValueError(f'{tid}: reconcile retired IDs with their prior results first')
        direct[tid] = set()
        for ident in ids & changes:
            previous = before.get(ident)
            current = after[ident]
            quoted = {' '.join(q.split()) for i, q in task.done_when() if i == ident}
            # Separate outcomes can share a requirement. A changed guest denial
            # does not invalidate a still-identical owner download.
            if (not previous or previous[0] != current[0] or not quoted or
                    not quoted.issubset(current[1:]) or quoted & added.get(ident, set())):
                direct[tid].add(ident)
        if before is None and ids and task.status() in ('Done', 'In progress'):
            missing.add(tid)
        if direct[tid] or tid in missing:
            affected.add(tid)

    # A decision about an unchanged consumer contract applies only to this comparison.
    parents = {tid: set() for tid in edges}
    while True:
        count = len(affected)
        for tid, prerequisites in edges.items():
            parents[tid].update(p for p in prerequisites if p in affected and (p, tid) not in unaffected)
            if parents[tid]:
                affected.add(tid)
        if len(affected) == count:
            break

    updated = []
    for tid, task in tasks:
        if tid not in affected or task.status() not in ('Done', 'In progress'):
            updated.append((tid, task))
            continue
        text = task.text
        reasons = sorted(direct[tid]) + sorted(parents[tid])
        if tid in missing:
            reasons.insert(0, 'missing prior evidence for ' + ', '.join(task.covers()))
        previous = task.field('Revalidate')
        if previous:
            reasons.insert(0, previous)
        flag = 'Revalidate: ' + ', '.join(dict.fromkeys(reasons))
        if previous:
            text = re.sub(r'^Revalidate:.*$', lambda _: flag, text, count=1, flags=re.M)
        else:
            text = re.sub(r'^Status:.*$', lambda m: m.group() + '\n' + flag, text, count=1, flags=re.M)
        if direct[tid] or tid in missing:
            old = {i: (before or {}).get(i) for i in task.covers()}
            old['Done when'] = (task.section('Done when') or '').strip()
            task_quotes = task.done_when()
            prior_quotes = [(i, q) for i, q in task_quotes
                            if ' '.join(q.split()) not in added.get(i, set())]
            if len(prior_quotes) != len(task_quotes):
                # A quote entered for the current plan cannot describe a result
                # recorded against the previous spec.
                old['Done when'] = '\n'.join(f'- {i}  {q}' for i, q in prior_quotes)
            entry = '- ' + json.dumps(old, ensure_ascii=False)
            history = task.section('Prior conditions')
            if history is None:
                section = section_match(text, 'Done when')
                if not section:
                    raise ValueError(f'{tid}: cannot archive missing ## Done when')
                text = (text[:section.start()] + '## Prior conditions\n\n' + entry +
                        '\n\n' + text[section.start():])
            else:
                text = replace_section(text, 'Prior conditions', history.strip() + '\n' + entry)
            quotes = []
            for ident in task.covers():
                current = after[ident][1:]
                kept = [q for i, q in task.done_when() if i == ident and ' '.join(q.split()) in current]
                prior = (before or {}).get(ident, [])[1:]
                if any(i == ident and ' '.join(q.split()) not in current for i, q in task.done_when()):
                    kept.extend(q for q in current if q not in prior and q not in kept)
                if not kept:
                    kept = current
                quotes.extend(f'- {ident}  {q}' for q in kept)
            text = replace_section(text, 'Done when', '\n'.join(quotes))
        updated.append((tid, Task(text, task.path)))

    if any(added.values()):
        assigned, covered = set(), set()
        for _, task in updated:
            ids = set(task.covers())
            covered.update(ids)
            assigned.update((i, ' '.join(q.split())) for i, q in task.done_when() if i in ids)
        omitted = {i for i, reason in plan.not_planned() if reason} - covered
        unassigned = [f'{i}: {q}' for i, quotes in sorted(added.items()) if i not in omitted
                      for q in sorted(quotes) if (i, q) not in assigned]
        if unassigned:
            raise ValueError('assign new conditions under ## Done when before comparing:\n  ' +
                             '\n  '.join(unassigned))

    text = plan.text
    if unaffected:
        reviewed = re.sub(r'^- Unchanged (?=T\d+ -> T\d+ — \S.+$)', '- Reviewed ', contracts, flags=re.M)
        text = replace_section(text, 'Contracts and verification', reviewed.strip())
    if before != after:
        body = '```json\n' + json.dumps(after, indent=2, ensure_ascii=False) + '\n```'
        if before is None:
            text = text.rstrip() + '\n\n## Requirement baseline\n\n' + body + '\n'
        else:
            text = replace_section(text, 'Requirement baseline', body)
    return text, updated

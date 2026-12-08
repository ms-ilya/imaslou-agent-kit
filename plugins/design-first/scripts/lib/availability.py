# ABOUTME: Derives task availability from scoped questions and the prerequisite graph for both plan tools.

import re

from record import OpenQuestion, TASK_ID, WITHDRAWN, _bullets, _placeholder
from replan import baseline, differences, obligations


class Availability:
    """One view of waits, independent of the status the task author asserted."""

    def __init__(self, plan, tasks, spec=None):
        self.tasks = dict(tasks)
        self.errors = []
        self.unknown = set()
        self.questions = {}
        self.blockers = {tid: set() for tid in self.tasks}
        self.waits = {tid: set() for tid in self.tasks}
        # A graph refresh cannot vouch for a retained result without a comparison.
        self.unverified = self.unverified_results(plan, spec)
        markers = (spec or plan).open_markers()
        self.markers = {self.norm(m): OpenQuestion(m).id for m in markers}
        definitions = {i: text for i, text, _, _ in spec.items() if not WITHDRAWN.search(text)} if spec else None
        links = {}
        carried = plan.section('Open questions carried from the spec') or ''
        label = re.compile(r'^[_*]*Scope[_*]*\s+[_*]*(Q\d+)[_*]*(.*)$', re.I)
        for raw in carried.splitlines():
            if label.match(raw.strip()):
                self.errors.append(f'invalid scope declaration, expected a bullet: {raw.strip()}')
                self.unknown.add('Scope')
        for line in _bullets(carried):
            # Strip emphasis from the label only. A malformed ID must stay invalid.
            match = label.match(line)
            if match:
                q, rest = match.groups()
                link = re.fullmatch(r':[_*]*\s+(.+?)\s+—\s+\S.*', rest)
                scope = OpenQuestion.parse_scope(link[1], allow_task_ids=True) if link else None
                links.setdefault(q.upper(), []).append(scope)
        for marker in markers:
            issue = OpenQuestion(marker)
            q = issue.id
            mentions = {i for i, text in (definitions or {}).items() if q and re.search(rf'\b{q}\b', text)}
            # A separate declaration can identify additional consumers of an
            # older marker. Inference is only a fallback when no scope is given.
            if not issue.explicit_scope and not issue.critical:
                mentions.update(issue.scope or ())
                issue.scope = mentions or None
                if q in links:
                    issue.scope = links[q][0] if len(links[q]) == 1 else None
            elif q in links:
                extended = links[q][0] if len(links[q]) == 1 else None
                if extended is not None and {i for i in extended if not TASK_ID.fullmatch(i)} == issue.scope:
                    issue.scope = extended
                else:
                    self.errors.append(f"{q}: conflicting scope declarations")
                    self.unknown.add(q)
            if issue.scope is not None and mentions - issue.scope:
                omitted = ', '.join(sorted(mentions - issue.scope))
                self.errors.append(f"{q}: scope omits {omitted} naming the open question")
                self.unknown.add(q)
            self.add(issue, definitions)
        for q in sorted(links.keys() - self.questions.keys()):
            self.errors.append(f'{q}: scope names an unknown question')
            self.unknown.add(q)
        for heading in ('Planning questions', 'Open questions carried from the spec'):
            if plan.headings().count(heading.lower()) > 1:
                self.errors.append(f'duplicate ## {heading} section')
                self.unknown.add(heading)
        planning = plan.section('Planning questions') or ''
        in_bullet = False
        for line in planning.splitlines():
            if not line.strip() or _placeholder(line):
                in_bullet = False
                continue
            if re.match(r'^\s*[-*+]\s+', line):
                in_bullet = True
            elif not in_bullet or not line[0].isspace() or re.match(r'^\s*[_*]*Q\d+\b', line):
                self.errors.append(f'invalid planning question: {line[:80]}')
                self.unknown.add('Planning questions')
        for line in _bullets(planning):
            line = re.sub(r'^([_*])(.+)\1$', r'\2', line)
            issue = OpenQuestion(line, allow_task_ids=True)
            if not issue.check or not issue.scope or ' · Affects:' not in line:
                self.errors.append(f"planning question needs Affects and Check: {line[:80]}")
            self.add(issue, definitions)

        for tid, task in tasks:
            for q, scope in self.questions.items():
                if tid in scope or scope.intersection(task.covers()):
                    self.blockers[tid].add(q)
            self.waits[tid].update(d for d in task.depends() if d not in self.tasks or d in self.unverified or
                                   self.tasks[d].status() != 'Done' or self.tasks[d].field('Revalidate'))

        # Use a fixed point even for incomplete or cyclic drafts. A retained Done
        # result cannot free children when a prerequisite is currently unavailable.
        changed = True
        while changed:
            changed = False
            for tid, task in tasks:
                for parent in task.depends():
                    if parent not in self.tasks:
                        continue
                    missing = self.blockers[parent] - self.blockers[tid]
                    if missing:
                        self.blockers[tid].update(missing)
                        changed = True
                    if self.waits[parent] and parent not in self.waits[tid]:
                        self.waits[tid].add(parent)
                        changed = True

    def unverified_results(self, plan, spec):
        retained = {tid: set(task.covers()) for tid, task in self.tasks.items()
                    if task.status() in ('Done', 'In progress') and task.covers()}
        try:
            prior = baseline(plan)
        except ValueError as exc:
            self.errors.append(str(exc))
            return set(retained)
        if prior is None:
            if retained:
                ids = ', '.join(sorted(retained))
                self.errors.append(f'missing requirement baseline for {ids} — compare with --replan')
            return set(retained)
        changed = differences(prior, obligations(spec)) if spec else set()
        if changed:
            ids = ', '.join(sorted(changed))
            self.errors.append(f'requirement baseline differs for {ids} — compare with --replan')
        return {tid for tid, ids in retained.items() if ids & changed}

    @staticmethod
    def norm(text):
        return ' '.join(text.split())

    def add(self, issue, definitions):
        q = issue.id
        if not q or q in self.questions:
            self.errors.append(f"missing or duplicate open question ID: {q or issue.issue}")
            self.unknown.add(q or 'Planning questions')
            return
        scope = issue.scope
        if scope is None or (issue.critical and not scope):
            self.errors.append(f"{q}: unresolved or invalid scope, identify affected requirement or task IDs")
            self.unknown.add(q)
        self.questions[q] = scope or set()
        task_ids = {ident for ident in self.questions[q] if TASK_ID.fullmatch(ident)}
        for tid in sorted(task_ids - self.tasks.keys()):
            self.errors.append(f"{q}: unknown affected task {tid}")
            self.unknown.add(q)
        if definitions is not None:
            for ident in sorted(self.questions[q] - task_ids - definitions.keys()):
                self.errors.append(f"{q}: unknown affected requirement {ident}")

    def label(self, tid):
        task = self.tasks[tid]
        reasons = []
        if self.unknown:
            reasons.append('Scope unknown: ' + ', '.join(sorted(self.unknown)))
        if self.blockers[tid]:
            reasons.append('Blocked: ' + ', '.join(sorted(self.blockers[tid])))
        if self.waits[tid]:
            reasons.append('Waiting: ' + ', '.join(sorted(self.waits[tid])))
        if tid in self.unverified:
            reasons.append('Compare requirement baseline')
        if task.field('Revalidate'):
            reasons.append('Revalidate: ' + task.field('Revalidate').replace('|', '&#124;'))
        if reasons:
            return ' · '.join(reasons)
        return 'Ready' if task.status() == 'Planned' else task.status()

    def validate(self):
        for tid, task in self.tasks.items():
            where = f'tasks/{tid}.md'
            expected = self.blockers[tid]
            status = task.status()
            raw = task.field('Blocked by') or ''
            named = set()
            if raw.startswith('[NEEDS CLARIFICATION:') and raw.endswith(']'):
                marker = raw.split(':', 1)[1][:-1]
                refs = [self.markers.get(self.norm(marker)) or raw]
            else:
                refs = [ref.strip() for ref in raw.split(',')] if raw else []
            for ref in refs:
                if ref in expected:
                    named.add(ref)
                elif ref in task.depends() and ref in self.tasks and (
                        self.blockers[ref] or ref in self.waits[tid]):
                    named.update(self.blockers[ref])
                else:
                    yield f"{where}: invalid blocker {ref} for this task"
            if expected and status == 'Planned':
                yield f"{where}: must be blocked by {', '.join(sorted(expected))}"
            if expected - named:
                yield f"{where}: missing blocker(s) {', '.join(sorted(expected - named))}"
            if raw and not expected and status != 'Blocked':
                yield f"{where}: stale blocker {raw} on a {status} task"
        yield from self.errors

    def summary(self):
        ready = [tid for tid in self.tasks if self.label(tid) == 'Ready']
        return f"Ready ({len(ready)}): {', '.join(ready) or 'none'}"

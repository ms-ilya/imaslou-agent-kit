"""A single coordinator owns the run. Workers exchange bounded JSON data only."""

import fcntl
import os
import sqlite3
import tempfile
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path

import apple
import checks
from inventory import (WORK, Inventory, decode, digest, encode, evaluate,
                       issue, require, safe_path, settings, unit_id)

DEPTH = ("quick", "standard", "full")
CATEGORIES = ("meaning", "naturalness", "grammar", "terminology", "ux", "voice", "context", "style")


@contextmanager
def workspace(root):
    """Refuse an unrelated directory or linked state before opening the database."""
    folder = root / WORK
    require(not folder.is_symlink(), "Linked work directory")
    marker = folder / "owner"
    if not folder.exists():
        folder.mkdir(mode=0o700)
        with marker.open("x") as stream:
            stream.write("mobile-localization v1\n")
    require(marker.is_file() and not marker.is_symlink() and marker.read_text() == "mobile-localization v1\n",
            f"Unrecognized work directory: {folder}")
    with marker.open() as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for file in folder.iterdir():
            require(not file.is_symlink() and file.is_file() and file.stat().st_nlink == 1,
                    f"Unexpected linked or non-file state: {file}")
        db = sqlite3.connect(folder / "run.sqlite")
        try:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS run (data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS units (id TEXT PRIMARY KEY, batch INTEGER, data TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS packets ON units(batch);
                CREATE TABLE IF NOT EXISTS decisions (id TEXT PRIMARY KEY, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS source_reviews (id TEXT PRIMARY KEY, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS candidate_wrappers
                    (ticket TEXT PRIMARY KEY, candidate TEXT, wrapper TEXT);
                CREATE TABLE IF NOT EXISTS log (event TEXT, data TEXT NOT NULL);
            """)
            yield db
        finally:
            db.close()


def run_info(db):
    result = db.execute("SELECT data FROM run").fetchone()
    require(result, "Scan the project first")
    return decode(result[0])


def record_for(db, row):
    found = db.execute("SELECT data FROM decisions WHERE id=?", (row["id"],)).fetchone()
    if found:
        result = decode(found[0])
        if result["fingerprint"] == row["fingerprint"]:
            return result
    return None


def complete(decision, depth):
    return bool(decision and not decision.get("reopened") and decision["verdict"] != "hold"
                and decision["review"] != "pending"
                and DEPTH.index(decision["depth"]) >= DEPTH.index(depth)
                and (decision["review"] == "independent" or
                     (depth != "full" and decision["risk"] == "routine")))


def blocked(issues):
    return any(f["severity"] == "blocker" for f in issues)


def store(db, decision):
    data = encode(decision)
    db.execute("INSERT OR REPLACE INTO decisions VALUES (?,?)", (decision["id"], data))
    db.execute("INSERT INTO log VALUES ('decision',?)", (data,))


def source_review(db, row, decision, *, reopen=False):
    """Keep consequential source findings across locale scans and explicit rechecks."""
    previous = db.execute("SELECT data FROM source_reviews WHERE id=?", (row["id"],)).fetchone()
    previous = decode(previous[0]) if previous else None
    review = {k: row[k] for k in ("file", "locale", "key", "variant", "source")}
    if reopen:
        # A session can stop before the next record. Invalidate dependent target
        # decisions in the same transaction that withdraws source acceptance.
        reason = "Source review reopened. Complete ux-review before reviewing translations."
        if previous and previous["source"] == row["source"] and previous["unresolved"]:
            reason = previous["reason"]
        review.update(unresolved=True, reason=reason, risk=row["context"].get("risk", "routine"),
                      revision=row["ticket"])
    else:
        unresolved = decision["verdict"] == "hold" or decision["severity"] in ("major", "blocker")
        if not unresolved and not previous and decision["risk"] == "routine":
            return
        if previous and previous["unresolved"] and not complete(decision, decision["depth"]):
            unresolved = True
        review.update(unresolved=unresolved, reason=decision["reason"], risk=decision["risk"], proposed=decision["proposed"],
                      revision=digest(decision))
    db.execute("INSERT OR REPLACE INTO source_reviews VALUES (?,?)", (row["id"], encode(review)))


def bind_source_reviews(db, inv):
    """A wrapper or a source-only plural branch can affect every translation of a key."""
    if inv.options["mode"] == "validate":
        return
    reviews = defaultdict(list)
    for (data,) in db.execute("SELECT data FROM source_reviews ORDER BY id"):
        item = decode(data)
        doc = inv.docs.get(item["file"])
        identity = item["locale"], item["key"], tuple(item["variant"])
        leaf = doc.entries.get(identity) if doc and item["locale"] == inv.source else None
        if leaf and leaf.value == item["source"]:
            reviews[item["file"], item["key"]].append(item)
    for row in inv.rows:
        active = reviews.get((row["source_file"], row["key"]))
        if not active:
            continue
        if any(r["risk"] == "high" for r in active):
            row["context"]["risk"] = "high"
        if inv.options["mode"] == "ux-review":
            # Context edits reopen assessment, but do not erase the existing question.
            row["source_questions"] = [r["reason"] for r in active if r["unresolved"]]
            continue
        row["fingerprint"] = digest([row["fingerprint"], [r["revision"] for r in active]])
        row["source_issues"] = []
        for review in active:
            if review["unresolved"]:
                identity = {k: review[k] for k in ("file", "key", "locale", "variant", "source")}
                row["source_issues"].append(dict(
                    **issue("source-review", "blocker", review["reason"]), **identity,
                    finding_id=digest(["source-review", identity])[:24], status="blocked",
                    context=row["context"], current=review["source"], proposed=review.get("proposed")))


def verified_for_run(decision, options):
    if not complete(decision, options["depth"]):
        return False
    # A reviewed draft does not establish that an audit examined the shipped text.
    return (decision["verdict"] == "keep" or options["mode"] != "audit"
            or decision["mode"] == "audit")


def group(row):
    screen = row["key"].partition(".")[0] if "." in row["key"] else ""
    return row["locale"], row["file"], str(row["context"].get("screen") or screen)


def snapshot(inv):
    return digest([inv.files, inv.evidence, inv.cfg, inv.rules])


def scan(db, inv, *, written=()):
    options = inv.options
    size = options["batch_size"]
    require(1 <= size <= 100, "Batch size must be 1–100")
    previous, count, number = None, 0, 0
    bind_source_reviews(db, inv)
    with db:
        db.execute("DELETE FROM units")
        db.execute("DELETE FROM run")
        # A reopened judgment must never be resubmitted from the previous packet.
        revisions = dict(db.execute("SELECT data,max(rowid) FROM log WHERE event='reopen' GROUP BY data"))
        for row in sorted(inv.rows, key=lambda r: (group(r), r["key"], r["variant"])):
            decision = record_for(db, row)
            if row["id"] in written:
                row["written"] = True
            if options["recheck"]:
                # Withdraw acceptance without dropping known risk or unresolved questions.
                if decision:
                    decision["reopened"] = True
                    db.execute("UPDATE decisions SET data=? WHERE id=?", (encode(decision), row["id"]))
                else:
                    db.execute("DELETE FROM decisions WHERE id=?", (row["id"],))
                revisions[row["id"]] = db.execute("INSERT INTO log VALUES ('reopen',?)", (row["id"],)).lastrowid
            row["ticket"] = digest([row["fingerprint"], options["depth"], options["mode"],
                                    revisions.get(row["id"]), decision and decision["ticket"]])
            if (options["recheck"] and options["mode"] == "ux-review"
                    and row["source"] is not None and not row.get("protected")):
                source_review(db, row, decision, reopen=True)
            batch = None
            if (options["mode"] != "validate" and row["source"] is not None and not row.get("protected")
                    and not row.get("source_issues") and not verified_for_run(decision, options)):
                current = group(row)
                if previous != current or count >= size:
                    number += 1
                    previous, count = current, 0
                batch = number
                count += 1
            db.execute("INSERT INTO units VALUES (?,?,?)", (row["id"], batch, encode(row)))
        meta = dict(options=options, source=inv.source, targets=inv.targets, snapshot=snapshot(inv),
                    errors=inv.errors, skipped=inv.skipped, style=inv.cfg.get("style", {}),
                    history=inv.cfg.get("history", []), exceptions=inv.cfg.get("exceptions", []),
                    files=len([v for v in inv.files.values() if v is not None]))
        db.execute("INSERT INTO run VALUES (?)", (encode(meta),))


def wrapper_id(row):
    return unit_id(row["file"], row["key"], row["locale"], ())


def proposed_wrapper(db, row):
    """A preceding packet may already have supplied the intended wrapper."""
    found = db.execute("SELECT data FROM units WHERE id=?", (wrapper_id(row),)).fetchone()
    previous = record_for(db, decode(found[0])) if found else None
    if previous and not previous.get("reopened"):
        return previous["proposed"]
    return None


def packet(db, number, blind=False, candidates=None):
    info = run_info(db)
    if number is None:
        number = db.execute("SELECT min(batch) FROM units").fetchone()[0]
    rows = []
    for (data,) in db.execute("SELECT data FROM units WHERE batch=? ORDER BY rowid", (number,)):
        row = decode(data)
        prior = record_for(db, row)
        if prior:
            row["prior_decision"] = {k: prior[k] for k in ("risk", "verdict", "severity", "reason",
                                                           "evidence", "review", "mode", "depth")}
            if prior.get("proposed") is not None:
                row["pending_candidate"] = prior["proposed"]
        row["fingerprint"] = row.pop("ticket")
        rows.append(row)
    if number is not None:
        require(rows, "No pending work in this batch. See report.json for available numbers.")
    if blind or candidates:
        by_id = {r["id"]: r for r in rows}
        rows = review_inputs(rows, candidates)
        # A partial record or an interrupted packet must not silently change
        # the sentence shown to the reviewer. Tickets cover explicit rechecks.
        with db:
            for item in rows:
                if "candidate_wrapper" not in item:
                    continue
                row = by_id[item["id"]]
                if candidates:
                    if item["candidate_wrapper"] is None:
                        item["candidate_wrapper"] = proposed_wrapper(db, row)
                    db.execute("INSERT OR REPLACE INTO candidate_wrappers VALUES (?,?,?)",
                               (row["fingerprint"], item["candidate"],
                                item["candidate_wrapper"] or row["current_wrapper"]))
                else:
                    # A shipped-text pass cannot certify a revised wrapper or
                    # displace the separate context of an already checked draft.
                    db.execute("INSERT OR IGNORE INTO candidate_wrappers VALUES (?,NULL,?)",
                               (row["fingerprint"], row["current_wrapper"]))
    return dict(batch=number, style=info["style"], items=rows)


def review_inputs(rows, path):
    """Expose just one candidate per ID. Never forward a worker's whole draft record."""
    drafts = {} if path is None else {d["id"]: d for d in read_list(path)}
    wrappers = {r["key"]: drafts[r["id"]].get("proposed") for r in rows
                if not r["variant"] and r["id"] in drafts}
    fields = ("id", "key", "variant", "locale", "profile", "source", "source_profile",
              "comment", "terms", "value_type", "arg_num", "plural_siblings", "source_substitutions", "source_wrapper")
    facts = ("screen", "component", "scenario", "variables", "constraints", "neighbors")
    result = []
    for row in rows:
        if path is not None:
            draft = drafts.pop(row["id"], None)
            if draft is None:
                continue
            require(draft.get("fingerprint") == row["fingerprint"], "Stale draft")
            value = draft.get("proposed")
            require(isinstance(value, str) and not checks.blank(value), "Missing draft")
        else:
            value = row["current"]
            if not value or checks.blank(value):
                continue
        context = {k: row["context"][k] for k in facts if k in row["context"]}
        item = dict({k: row[k] for k in fields}, context=context, candidate=value)
        if row["source_wrapper"] is not None:
            item["candidate_wrapper"] = row["current_wrapper"] if path is None else wrappers.get(row["key"])
        result.append(item)
    require(not drafts, "Draft IDs outside the selected packet")
    return result


def validate_decision(row, item, options, prior):
    fields = {"id", "fingerprint", "verdict", "proposed", "category", "severity",
              "reason", "review", "assessed", "evidence", "risk"}
    if item.get("review") == "independent":
        fields.update(("author", "reviewer"))
        require(all(isinstance(item.get(k), str) and not checks.blank(item[k]) for k in ("author", "reviewer"))
                and item["author"].strip().casefold() != item["reviewer"].strip().casefold(),
                "Identify the distinct author and independent reviewer")
    require(set(item) == fields, "Unexpected or missing decision fields")
    require(item["fingerprint"] == row["ticket"], "Stale review fingerprint")
    require(item["risk"] in ("routine", "high"), "Expected routine or high impact")
    require(row["context"].get("risk") != "high" or item["risk"] == "high", "Cannot downgrade project risk")
    require(not prior or prior["risk"] != "high" or item["risk"] == "high", "Cannot downgrade prior risk")
    require(item["category"] in CATEGORIES, "Unknown linguistic category")
    verdict, review, proposed = item["verdict"], item["review"], item["proposed"]
    require(review in ("independent", "self", "pending"), "Invalid review type")
    require(verdict in ("keep", "change", "hold"), "Invalid verdict")
    require(all(isinstance(item[k], str) and not checks.blank(item[k]) for k in ("reason", "evidence")),
            "A specific reason and evidence are required")
    if verdict == "change":
        require(not any(f["category"].startswith("source-") or f["category"] in ("metadata", "native-authoring")
                        for f in row["checks"] if f["severity"] == "blocker"),
                "Resolve source, metadata or native authoring issues before proposing a translation")
        require(item["severity"] in ("blocker", "major", "minor"), "A change requires a defect")
        require(isinstance(proposed, str) and not checks.blank(proposed) and "\0" not in proposed
                and proposed != row["current"], "Expected distinct proposed text")
        findings = [issue(*f) for f in evaluate(row, proposed)]
        require(not blocked(findings), f"Invalid proposal: {findings}")
    else:
        require(proposed is None, "Only a change can propose text")
        if verdict == "keep":
            require(row["current"] and not checks.blank(row["current"])
                    and item["severity"] in ("none", "preference") and not blocked(row["checks"]),
                    "Cannot accept a defective or missing value")
        else:
            require(review == "pending" and item["severity"] in ("blocker", "major", "minor"), "Invalid hold")
        findings = []
    candidate = proposed if verdict == "change" else row["current"]
    require(item["assessed"] == (None if review == "pending" else candidate),
            "Review does not cover this exact candidate")
    return dict(item, fingerprint=row["fingerprint"], ticket=row["ticket"], depth=options["depth"],
                mode=options["mode"], candidate_checks=findings)


def read_list(path):
    data = decode(path.read_bytes())
    require(isinstance(data, list) and data and all(isinstance(d, dict) and isinstance(d.get("id"), str)
                                                   for d in data), "Expected nonempty JSON array with IDs")
    require(len({d["id"] for d in data}) == len(data), "Duplicate selection or decision ID")
    return data


def assessed_wrapper(db, row, decision, submitted):
    wrapper = submitted.get(wrapper_id(row))
    proposed = wrapper.get("proposed") if wrapper else proposed_wrapper(db, row)
    prepared = db.execute("SELECT candidate,wrapper FROM candidate_wrappers WHERE ticket=?",
                          (row["ticket"],)).fetchone()
    if prepared:
        candidate, sentence = prepared
        if decision["verdict"] == "keep":
            if candidate != decision["assessed"]:
                return row["current_wrapper"]
            require(sentence == (proposed or row["current_wrapper"]),
                    "Record the reviewed wrapper before accepting unchanged forms")
            return sentence
        if candidate is not None:
            require(candidate == decision["assessed"], "Recheck the revised substitution candidate")
            return sentence
    return proposed or row["current_wrapper"]


def record(db, path):
    options = run_info(db)["options"]
    items = read_list(path)
    submitted = {item["id"]: item for item in items}
    require(len(items) <= options["batch_size"], "Too many decisions for one packet")
    batch = None
    with db:
        for item in items:
            found = db.execute("SELECT batch,data FROM units WHERE id=?", (item["id"],)).fetchone()
            require(found and found[0] and batch in (None, found[0]), "Record only one open packet at a time")
            batch = found[0]
            row = decode(found[1])
            decision = validate_decision(row, item, options, record_for(db, row))
            if row["source_wrapper"] is not None and decision["assessed"] is not None:
                decision["assessed_wrapper"] = assessed_wrapper(db, row, decision, submitted)
            store(db, decision)
            if options["mode"] == "ux-review":
                source_review(db, row, decision)
            # Held and pending rows return at the next scan, never loop in this one.
            db.execute("UPDATE units SET batch=NULL WHERE id=?", (item["id"],))
    return dict(batch=batch, recorded=len(items))


@contextmanager
def output(path):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        try:
            yield stream
            stream.flush()
            os.replace(stream.name, path)
        finally:
            Path(stream.name).unlink(missing_ok=True)


def report(db, root):
    info, work = run_info(db), root / WORK
    options = info["options"]
    counts, categories = defaultdict(Counter), defaultdict(Counter)
    blockers, examples = len(info["errors"]), []
    reported_reviews = set()
    source_errors = defaultdict(list)
    for error in info["errors"]:
        categories[error.get("locale", "project")][error["category"]] += 1
        if "key" in error:
            source_errors[error["file"], error["key"]].append(error)
    batches = Counter()
    with output(work / "results.jsonl") as stream:
        for batch, data in db.execute("SELECT batch,data FROM units ORDER BY rowid"):
            row = decode(data)
            del row["ticket"]
            protected = row.get("protected", False)
            decision = record_for(db, row) if options["mode"] != "validate" and not protected else None
            stats = counts[row["locale"]]
            stats["units"] += 1
            if batch:
                batches[batch] += 1
            verified = verified_for_run(decision, options)
            accepted = verified and decision["verdict"] == "keep"
            if protected:
                stats["protected"] += 1
                state = "protected"
            else:
                stats["reviewed" if accepted else "unconfirmed"] += 1
                state = "blocked" if row.get("source_issues") else "unreviewed"
            findings = row["checks"] + row.get("source_issues", [])
            if decision:
                state = decision["verdict"] if verified else "pending"
                if accepted:
                    stats[decision["review"]] += 1
                elif decision["verdict"] == "change" and verified:
                    stats["reviewed_proposals"] += 1
                    stats[decision["review"] + "_proposals"] += 1
                else:
                    stats["pending"] += 1
                if row.pop("written", False):
                    state = "applied"
                    stats["applied"] += 1
                elif decision["verdict"] != "keep":
                    # The decision already explains the repair in full. Count a
                    # missing translation or enforced glossary defect only once.
                    causes = {f["category"] for f in row["checks"] if f["severity"] == "blocker"}
                    same_defect = decision["verdict"] == "change" and (
                        "missing" in causes or (decision["category"] == "terminology" and
                                                causes.intersection({"locked-term", "forbidden-term"})))
                    if not same_defect:
                        findings.append({k: decision[k] for k in ("category", "severity", "reason")})
                    findings.extend(decision["candidate_checks"])
                    if decision["verdict"] == "change":
                        stats["proposed"] += 1
                        if verified and row["locale"] != info["source"] and not info["errors"]:
                            row["approval"] = digest(decision)
            for index, flag in enumerate(findings):
                owner = row
                if flag["category"] == "source-review":
                    if flag["finding_id"] in reported_reviews:
                        continue
                    reported_reviews.add(flag["finding_id"])
                    owner = flag
                else:
                    flag["finding_id"] = f'{row["id"]}-{index + 1}'
                categories[owner["locale"]][flag["category"]] += 1
                if flag["severity"] in ("blocker", "major"):
                    blockers += 1
                    if len(examples) < 10:
                        examples.append(f'{owner["locale"]} {owner["file"]} {owner["key"]} · {flag["reason"]}')
            # Link each affected translation to its source diagnostics. Their
            # stable IDs and totals belong to the source, once across locales.
            errors = source_errors.get((row["source_file"], row["key"]))
            if errors:
                findings.extend(errors)
                state = "blocked"
            if errors or blocked(row["checks"]):
                stats["technical_blockers"] += 1
            if options["pseudo"] and row["source"]:
                row["pseudo"] = checks.pseudo(row["source"])
            row.update(status=state, decision=decision, findings=findings,
                       proposed=decision["proposed"] if decision else None)
            del row["checks"]
            # Keep each JSON record intact for readers that split on Unicode line separators.
            stream.write(encode(row).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
                         .replace("\x85", "\\u0085") + "\n")
    for stats in counts.values():
        for field in ("reviewed", "independent", "self", "unconfirmed", "protected", "proposed", "applied", "technical_blockers",
                      "reviewed_proposals", "independent_proposals", "self_proposals", "pending"):
            stats.setdefault(field, 0)
    full = options["depth"] == "full" and options["mode"] in ("localize-all", "audit")
    gate = "blocked" if blockers else "incomplete"
    uncovered = sorted(set(info["targets"]) - {loc for loc, c in counts.items() if c["units"] > c["protected"]})
    if full and not blockers and counts and not uncovered and all(
            c["units"] - c["protected"] == c["independent"] == c["reviewed"] and not c["proposed"] for c in counts.values()):
        gate = "technical-and-linguistic-checks-passed"
    summary = dict(info, counts=counts, categories=categories, blockers=blockers, gate=gate,
                   pending_batches=dict(batches), unverified=["visual fit", "native-language human assessment",
                                                              "platform build and unsupported resource formats"])
    if uncovered:
        summary["unverified"].append("no reviewable units for " + ", ".join(uncovered))
    with output(work / "report.json") as stream:
        stream.write(encode(summary) + "\n")
    table = ["# Mobile localization", "", f"**{gate}** · {blockers} blocking findings · {len(batches)} open packets",
             "", f'{options["mode"]} · {options["depth"]} · {info["files"]} files · source {info["source"]}',
             f'Targets · {", ".join(info["targets"])} · ' +
             (f'key filter active ({len(options["key"])} selected, see report.json)' if options["key"] else "all keys"),
             "", "| Locale | Units | Protected | Current accepted | Independent | Unconfirmed | Proposed | Drafts reviewed | Applied | Technical blockers |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for locale, c in counts.items():
        table.append("| " + locale + " | " + " | ".join(str(c[k]) for k in (
            "units", "protected", "reviewed", "independent", "unconfirmed", "proposed", "reviewed_proposals",
            "applied", "technical_blockers")) + " |")
    table.extend(["", "## Blocking examples", ""])
    examples = [f'{f["file"]} · {f["reason"]}' for f in info["errors"]] + examples
    for line in examples[:10]:
        table.append("    " + " ".join(line.split())[:300])
    if not examples:
        table.append("No blocking findings in the checked scope.")
    table.extend(["", "## Recurring issues", ""])
    for locale, issues in categories.items():
        table.append(f"- {locale} · " + ", ".join(f"{key} ({n})" for key, n in issues.most_common(5)))
    if not categories:
        table.append("No issue categories recorded.")
    table += ["", f"Skipped units or protected keys · {info['skipped']}",
              "Unchecked by this script · " + ", ".join(summary["unverified"]),
              "", "See report.json for scope, terminology decisions, exceptions and open packets.",
              "See results.jsonl for full findings, evidence and review status per unit."]
    with output(work / "report.md") as stream:
        stream.write("\n".join(table) + "\n")
    return dict(gate=gate, blockers=blockers, counts=counts, next_batch=min(batches, default=None),
                report=str(work / "report.md"))


def fresh(db, root):
    meta = run_info(db)
    inv = Inventory(root, meta["options"])
    require(snapshot(inv) == meta["snapshot"], "Resources, evidence, configuration or rules changed. Rescan.")
    bind_source_reviews(db, inv)
    return inv


def write_resource(root, name, data, expected):
    path = safe_path(root, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            safe_path(root, name)
            if expected is None:
                os.link(temp, path)  # exclusive creation, including case-insensitive filesystems
            else:
                require(path.stat().st_nlink == 1, f"Refusing hard-linked file: {name}")
                temp.chmod(path.stat().st_mode & 0o777)
                require(digest(path.read_bytes()) == expected, f"Concurrent edit: {name}")
                os.replace(temp, path)
            require(path.read_bytes() == data, f"Post-write mismatch: {name}")
        finally:
            temp.unlink(missing_ok=True)


def check_substitutions(db, rows, decisions, options):
    """Keep each selected substitution in its assessed sentence across packet boundaries."""
    touched = {wrapper_id(rows[uid]) for uid in decisions}
    kept = defaultdict(dict)
    for row in rows.values():
        if row["source_wrapper"] is None:
            continue
        parent = wrapper_id(row)
        if parent not in touched:
            continue
        uid = row["id"]
        form = record_for(db, row)
        hint = f"Recheck --key {row['key']} with --recheck and select all related substitution edits"
        if form and form["verdict"] == "change":
            require(uid in decisions, hint)
        if parent in decisions:
            # A changed wrapper also changes how unchanged forms read.
            require(verified_for_run(form, options)
                    and form.get("assessed_wrapper") == decisions[parent]["proposed"], hint)
            if form["verdict"] == "keep":
                kept[row["file"]][uid] = form
        elif uid in decisions:
            wrapper = record_for(db, rows[parent]) if parent in rows else None
            require(form["assessed_wrapper"] == row["current_wrapper"]
                    and (not wrapper or (wrapper["verdict"] == "keep" and verified_for_run(wrapper, options))), hint)
    return kept


def apply(db, root, selection):
    inv = fresh(db, root)
    require(not inv.errors and inv.options["mode"] not in ("validate", "ux-review"), "No writable run")
    selected = read_list(selection)
    rows = {r["id"]: r for r in inv.rows}
    edits, decisions, by_file = defaultdict(dict), {}, defaultdict(list)
    for entry in selected:
        row = rows.get(entry["id"])
        require(row and row["locale"] != inv.source and not row.get("protected"), "Unknown ID or protected change")
        decision = record_for(db, row)
        require(not row.get("source_issues") and verified_for_run(decision, inv.options) and decision["verdict"] == "change"
                and entry == dict(id=row["id"], approval=digest(decision)), "Unreviewed or stale selection")
        identity = row["locale"], row["key"], row["variant"]
        edits[row["file"]][identity] = decision["proposed"]
        decisions[row["id"]] = decision
        by_file[row["file"]].append(row["id"])
    kept = check_substitutions(db, rows, decisions, inv.options)
    evidence = set()
    for file in inv.evidence:
        status = safe_path(root, file).stat()
        evidence.add((status.st_dev, status.st_ino))
    overlay = {}
    for name, changes in edits.items():
        doc = inv.docs.get(name)
        if doc is None:
            require(name.endswith(".strings"), f"Missing target requires native authoring: {name}")
            doc = apple.parse(Path(name), b"")
        else:
            status = safe_path(root, name).stat()
            require(status.st_nlink == 1, f"Refusing hard-linked file: {name}")
            require((status.st_dev, status.st_ino) not in evidence, f"Selected resource is also review evidence: {name}")
        overlay[name] = doc.render(changes)
    staged = Inventory(root, inv.options, overlay)
    bind_source_reviews(db, staged)
    require(not staged.errors, f"Staging failed: {staged.errors}")
    expected = inv.files | {name: digest(raw) for name, raw in overlay.items()}
    require(staged.files == expected and staged.cfg == inv.cfg and staged.evidence == inv.evidence
            and staged.rules == inv.rules, "Inputs changed during preflight. Rescan.")
    updated = {r["id"]: r for r in staged.rows}
    new_groups = set()
    for forms in kept.values():
        for uid, form in forms.items():
            row = updated.get(uid)
            require(row and row["current"] == form["assessed"] and row["current_wrapper"] == form["assessed_wrapper"]
                    and not blocked(row["checks"]), f"Staged substitution failed validation: {uid}")
    for uid, decision in decisions.items():
        row = updated.get(uid)
        require(row and row["current"] == decision["proposed"] and not blocked(row["checks"]),
                f"Staged value failed validation: {uid}")
        if rows[uid]["current"] is None and "plural" in row["variant"][::2]:
            new_groups.add((row["file"], row["locale"], row["key"], row["variant"][:-1]))
    for row in staged.rows:
        if (row["file"], row["locale"], row["key"], row["variant"][:-1]) in new_groups:
            require(row["current"] is not None, f"Select all missing plural forms for {row['key']}")
    written = []
    try:
        for name, data in overlay.items():
            ids = by_file[name]
            require(settings(root) == inv.cfg, "Settings changed during apply")
            for file in {f for u in ids for f in rows[u]["context"].get("evidence", [])}:
                require(digest(safe_path(root, file).read_bytes()) == inv.evidence[file], f"Evidence changed: {file}")
            for source in {rows[u]["source_file"] for u in ids}:
                require(digest(safe_path(root, source).read_bytes()) == inv.files[source], f"Source changed: {source}")
            with db:
                db.execute("INSERT INTO log VALUES ('planned',?)", (encode(dict(file=name, sha256=digest(data))),))
            write_resource(root, name, data, inv.files[name])
            written.append(name)
            with db:
                for uid in ids:
                    # Preserve the original finding in the log. The current text
                    # is now accepted, and only this run performed the write.
                    store(db, dict(decisions[uid], fingerprint=updated[uid]["fingerprint"], applied=True,
                                   verdict="keep", proposed=None, severity="none",
                                   reason="Applied the reviewed correction. See the decision log for the original finding."))
                for uid, form in kept[name].items():
                    store(db, dict(form, fingerprint=updated[uid]["fingerprint"]))
                db.execute("INSERT INTO log VALUES ('written',?)", (encode(name),))
        current = Inventory(root, inv.options)
        require(snapshot(current) == snapshot(staged), "Post-write inventory differs from preflight")
        current.options["recheck"] = False
        scan(db, current, written=decisions)
        return dict(written=written, applied=len(decisions), **report(db, root))
    except (OSError, ValueError, sqlite3.Error) as exc:
        raise ValueError(f"{exc}. Verified writes: {written}. Inspect diff and rescan before retrying.") from exc

"""A single coordinator owns the run. Workers exchange bounded JSON data only."""

import fcntl
import os
import re
import sqlite3
import tempfile
from collections import Counter, defaultdict
from contextlib import contextmanager, nullcontext
from pathlib import Path

import apple
from artifacts import Artifacts
import checks
from inventory import (WORK, Inventory, check_resource_spelling, decode, digest, encode, evaluate,
                       issue, plugin_versions, require, rule_hash, safe_path, settings, unit_id)

DEPTH = ("quick", "standard", "full")
SCHEMA_VERSION = 1
DECISION_FIELDS = {"id", "fingerprint", "verdict", "proposed", "category", "severity",
                   "reason", "review", "assessed", "evidence", "risk"}
CATEGORIES = ("meaning", "naturalness", "grammar", "terminology", "ux", "voice", "context", "style")


class Journal(sqlite3.Connection):
    task = None
    artifacts = None


@contextmanager
def memory():
    db = sqlite3.connect(":memory:", factory=Journal)
    try:
        init(db)
        yield db
    finally:
        db.close()


def init(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS run (data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS units (id TEXT PRIMARY KEY, batch INTEGER, data TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS packets ON units(batch);
        CREATE TABLE IF NOT EXISTS decisions (id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS source_reviews (id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS candidate_wrappers
            (ticket TEXT PRIMARY KEY, candidate TEXT, wrapper TEXT);
        CREATE TABLE IF NOT EXISTS log (event TEXT, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS artifacts
            (name TEXT PRIMARY KEY, owner TEXT, inode TEXT, sha TEXT, size INTEGER);
        CREATE TABLE IF NOT EXISTS storage (created INTEGER, removed INTEGER, database_bytes INTEGER);
        CREATE TABLE IF NOT EXISTS lead (task TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS review_sequence (last INTEGER NOT NULL);
        INSERT INTO review_sequence SELECT coalesce(max(rowid), 0) FROM candidate_wrappers
            HAVING NOT EXISTS (SELECT 1 FROM review_sequence);
    """)


@contextmanager
def workspace(root, *, preview=False, task=None):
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
        db = sqlite3.connect(folder / "run.sqlite", factory=Journal)
        try:
            init(db)
            with db:
                if not db.execute("SELECT 1 FROM storage").fetchone():
                    db.execute("INSERT INTO storage VALUES (?,0,0)", (marker.stat().st_size,))
            if preview:
                with memory() as isolated:
                    isolated.artifacts = Artifacts(db, folder)
                    isolated.task = task
                    yield isolated
            else:
                lead = db.execute("SELECT task FROM lead").fetchone()
                require(not lead or lead[0] == task, "Another task owns this run. Resume with its --task ID.")
                db.task = task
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


def prior_facts(decision):
    return {k: decision[k] for k in ("risk", "verdict", "category", "severity", "reason",
                                     "evidence", "review", "mode", "depth")}


def complete(decision, depth):
    return bool(decision and not decision.get("reopened") and decision["verdict"] != "hold"
                and decision["review"] != "pending"
                and (decision["review"] != "independent" or
                     (decision.get("review_id") and decision.get("isolation") == "confirmed"))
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
    revision = previous["revision"] if previous else None
    review = {k: row[k] for k in ("file", "locale", "key", "variant", "source")}
    if reopen:
        # A session can stop before the next record. Invalidate dependent target
        # decisions in the same transaction that withdraws source acceptance.
        reason = "Source review reopened. Complete ux-review before reviewing translations."
        if previous and previous["source"] == row["source"] and previous["unresolved"]:
            reason = previous["reason"]
        review.update(unresolved=True, reason=reason, risk=row["context"].get("risk", "routine"),
                      revision=digest([revision, "reopen", row["fingerprint"]]))
    else:
        unresolved = decision["verdict"] == "hold" or decision["severity"] in ("major", "blocker")
        if not unresolved and not previous and decision["risk"] == "routine":
            return
        if previous and previous["unresolved"] and not complete(decision, decision["depth"]):
            unresolved = True
        # Equivalent source decisions can come from independent journals.
        # Chain the evidence and reopenings, keeping local receipts out of it.
        basis = {k: decision.get(k) for k in DECISION_FIELDS | {"mode", "depth", "isolation"}}
        review.update(unresolved=unresolved, reason=decision["reason"], risk=decision["risk"], proposed=decision["proposed"],
                      revision=digest([revision, basis]))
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
        row["binding"]["source_review"] = digest([r["revision"] for r in active])
        row["fingerprint"] = digest(row["binding"])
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
    return digest([inv.files, inv.evidence, inv.cfg, inv.rules, inv.versions])


def approval(info, decision):
    """Local selection handle. Only explicit user consent authorises the write."""
    return digest([info["approval_scope"], info["snapshot"], decision])


def differences(row, decision):
    previous = decision.get("binding", {})
    return sorted(k for k in previous.keys() | row["binding"].keys() if previous.get(k) != row["binding"].get(k))


def external_match(row, decision, form_matches=None):
    """Recognise an exact reviewed proposal integrated outside the active write operation."""
    members = row["binding"].get("substitution_ids")
    reviewed = (decision["verdict"] == "change" and decision["proposed"] == row["current"]) or (
        decision["verdict"] == "keep" and (row["source_wrapper"] is not None or members))
    if not (reviewed and complete(decision, decision["depth"]) and row["current"] == decision["assessed"]
            and row["source_locale"] != row["locale"] and not row.get("protected")
            and row["current_wrapper"] == decision.get("assessed_wrapper") and not blocked(row["checks"])
            and not row.get("source_issues")):
        return False
    changes = differences(row, decision)
    if changes in (["current", "forms"], ["forms"]):
        # A sentence and its nouns may have been integrated together. Verify
        # every new or retained form in that sentence before accepting it.
        return bool(members and form_matches and all(form_matches(uid) for uid in members))
    return changes == ["current"]


def accepted_text(row, decision, origin):
    if decision["verdict"] == "keep" and row["source_wrapper"] is None:
        # The wrapper itself stayed unchanged. Refresh its validated forms
        # without attributing another write or external edit to the wrapper.
        return dict(decision, fingerprint=row["fingerprint"], binding=row["binding"])
    # Origin records how the edit arrived. Keep the actual reviewer's reasoning
    # identical across copies, including when replaying an import after apply.
    return dict(decision, fingerprint=row["fingerprint"], binding=row["binding"], origin=origin,
                verdict="keep", proposed=None, candidate_checks=[],
                severity=decision["severity"] if decision["verdict"] == "keep" else "none")


def reconcile(db, row, forms):
    def form_matches(uid):
        form = forms.get(uid)
        previous = db.execute("SELECT data FROM decisions WHERE id=?", (uid,)).fetchone()
        if not form or not previous:
            return False
        answer = decode(previous[0])
        return (answer.get("assessed_wrapper") == row["current"] and complete(answer, decision["depth"])
                and (external_match(form, answer) or
                     (answer["fingerprint"] == form["fingerprint"] and answer["verdict"] == "keep")))

    previous = db.execute("SELECT data FROM decisions WHERE id=?", (row["id"],)).fetchone()
    if not previous:
        return None
    decision = decode(previous[0])
    if decision["fingerprint"] == row["fingerprint"]:
        return decision
    if external_match(row, decision, form_matches):
        accepted = accepted_text(row, decision, "external")
        store(db, accepted)
        return accepted
    row["recheck_reasons"] = differences(row, decision) if "binding" in decision else ["legacy review"]
    # Preserve the warning through an upgrade or a translation-only edit.
    # Older journals provide only the stable resource, locale, key and variant.
    if decision["risk"] == "high" and set(row["recheck_reasons"]) <= {
            "legacy review", "rules", "plugin_version", "current", "forms"}:
        row["prior_decision"] = prior_facts(decision)
        return dict(decision, reopened=True)
    return None


def scan(db, inv, *, written=()):
    options = inv.options
    size = options["batch_size"]
    require(1 <= size <= 100, "Batch size must be 1–100")
    previous, count, number = None, 0, 0
    bind_source_reviews(db, inv)
    forms = {r["id"]: r for r in inv.rows if r["source_wrapper"] is not None}
    with db:
        # A local response belongs to the issuing journal, even when two
        # projects have identical text. Exchange uses portable evidence instead.
        prior = db.execute("SELECT data FROM run").fetchone()
        journal_id = (prior and decode(prior[0]).get("journal_id")) or os.urandom(16).hex()
        if db.task:
            db.execute("INSERT OR IGNORE INTO lead VALUES (?)", (db.task,))
        db.execute("DELETE FROM units")
        db.execute("DELETE FROM run")
        # A reopened judgment must never be resubmitted from the previous packet.
        revisions, unresolved = {}, set()
        for uid, revision, latest in db.execute("""SELECT data,
                max(CASE WHEN event='reopen' THEN rowid END), max(rowid) FROM log
                WHERE event IN ('reopen','rechecked') GROUP BY data"""):
            revisions[uid] = latest
            if revision == latest:
                unresolved.add(uid)
        withdrawn = {data for data, in db.execute("SELECT data FROM log WHERE event='withdrawn'")}
        for row in sorted(inv.rows, key=lambda r: (group(r), r["key"], r["variant"])):
            decision = None if options["mode"] == "validate" else reconcile(db, row, forms)
            if row["id"] in written:
                row["written"] = True
            # Empty wrapper paths sort before their forms in the same group.
            # A different mode can reopen a proposal without changing file bytes.
            changed_sentence = False
            if decision and decision.get("reopened") and decision.get("recheck_reasons"):
                row["recheck_reasons"] = decision["recheck_reasons"]
            if row["source_wrapper"] is not None and verified_for_run(decision, options):
                projected = proposed_wrapper(db, row, options)
                changed_sentence = decision.get("assessed_wrapper") != (projected or row["current_wrapper"])
                if changed_sentence:
                    row["recheck_reasons"] = ["wrapper"]
            if options["recheck"] or changed_sentence:
                # Withdraw acceptance without dropping known risk or unresolved questions.
                if decision:
                    decision["reopened"] = True
                    if "recheck_reasons" in row:
                        decision["recheck_reasons"] = row["recheck_reasons"]
                    db.execute("UPDATE decisions SET data=? WHERE id=?", (encode(decision), row["id"]))
                else:
                    db.execute("DELETE FROM decisions WHERE id=?", (row["id"],))
                revisions[row["id"]] = db.execute("INSERT INTO log VALUES ('reopen',?)", (row["id"],)).lastrowid
                db.execute("INSERT INTO log VALUES ('withdrawn',?)", (row["fingerprint"],))
                unresolved.add(row["id"])
            # Closing the dispute frees a new pair for exchange. Reverting to
            # the disputed pair must not revive an old reply or exported verdict.
            disputed = row["id"] in unresolved or (not decision and row["fingerprint"] in withdrawn)
            row["recheck"] = revisions.get(row["id"]) if disputed else None
            row["ticket"] = digest([journal_id, row["fingerprint"], options["depth"], options["mode"],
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
        meta = dict(options=options, source=inv.source, targets=inv.targets, snapshot=snapshot(inv), journal_id=journal_id,
                    schema_version=SCHEMA_VERSION, plugin_version=inv.versions, project_id=inv.cfg.get("project_id"),
                    resources=sorted(name for name, value in inv.files.items() if value is not None),
                    existing_locales=inv.existing_locales, approval_scope=os.urandom(16).hex(),
                    inputs=dict(files=inv.files, evidence=inv.evidence, config=digest(inv.cfg), rules=inv.rules),
                    errors=inv.errors, skipped=inv.skipped, style=inv.cfg.get("style", {}),
                    history=inv.cfg.get("history", []), exceptions=inv.cfg.get("exceptions", []),
                    files=len([v for v in inv.files.values() if v is not None]))
        db.execute("INSERT INTO run VALUES (?)", (encode(meta),))


def wrapper_id(row):
    return unit_id(row["file"], row["key"], row["locale"], ())


def proposed_wrapper(db, row, options):
    """A preceding packet may already have supplied the intended wrapper."""
    found = db.execute("SELECT data FROM units WHERE id=?", (wrapper_id(row),)).fetchone()
    previous = record_for(db, decode(found[0])) if found else None
    if verified_for_run(previous, options):
        return previous["proposed"]
    return None


def require_wrapper(db, row, sentence):
    if row["source_wrapper"] is not None:
        require(isinstance(sentence, str) and not checks.blank(sentence),
                "Include the candidate wrapper with the forms or record it first.")
        parent = db.execute("SELECT data FROM units WHERE id=?", (wrapper_id(row),)).fetchone()
        require(parent, "The substitution wrapper is outside the review scope")
        # A nonempty sentence can still have lost, escaped or reassigned its count.
        issues = [reason for _, severity, reason in evaluate(decode(parent[0]), sentence) if severity == "blocker"]
        require(not issues, f"Invalid substitution wrapper: {issues}")


def check_inputs(root, info, rows):
    """Hash each affected input once per packet. Full rediscovery still precedes writes."""
    inputs = info.get("inputs")
    require(inputs, "Missing input snapshot. Rescan.")
    require(digest(settings(root)) == inputs["config"], "Configuration changed. Rescan.")
    require(plugin_versions() == info["plugin_version"], "Plugin version changed. Rescan.")
    for source, target in {(r["source_profile"], r["profile"]) for r in rows}:
        require(rule_hash(source, target) == inputs["rules"][target], f"Rules changed for {target}. Rescan.")
    files = {r[field] for r in rows for field in ("file", "source_file")}
    # A new stringsdict can supersede an existing plain value in Foundation.
    for name in list(files):
        if name.endswith((".strings", ".stringsdict")):
            files.update(str(Path(name).with_suffix(ext)) for ext in (".strings", ".stringsdict"))
    entries = {}
    for group, names in (
        ("files", files),
        ("evidence", {name for r in rows for name in r["context"].get("evidence", [])}),
    ):
        for name in names:
            path = safe_path(root, name)
            if group == "files":
                check_resource_spelling(root, name, entries, allow_missing=True)
            actual = digest(path.read_bytes()) if path.exists() else None
            require(actual == inputs[group].get(name), f"{group.capitalize()} changed: {name}. Rescan.")


def handoff_key(uid, ticket):
    """Keep the stable unit prefix searchable when the review fingerprint changes."""
    return uid + ":" + ticket


def review_id(row, options, issued):
    # The ticket covers the original snapshot. Repeat the durable parts here
    # so another workspace can check them after the candidate becomes current.
    subject = {k: v for k, v in row["binding"].items() if k not in ("current", "forms")}
    return digest([row["id"], subject, options["depth"], options["mode"], issued])


def packet(db, root, number, blind=False, candidates=None):
    info = run_info(db)
    if number is None:
        number = db.execute("SELECT min(batch) FROM units").fetchone()[0]
    else:
        require(0 < number < 2 ** 63, "Invalid batch number")
    rows = []
    for (data,) in db.execute("SELECT data FROM units WHERE batch=? ORDER BY rowid", (number,)):
        row = decode(data)
        prior = record_for(db, row)
        if prior:
            row["prior_decision"] = prior_facts(prior)
            if prior.get("proposed") is not None:
                row["pending_candidate"] = prior["proposed"]
        row["fingerprint"] = row.pop("ticket")
        rows.append(row)
    if number is not None:
        require(rows, "No pending work in this batch. See report.json for available numbers.")
    check_inputs(root, info, rows)
    if blind or candidates is not None:
        by_id = {r["id"]: r for r in rows}
        rows = review_inputs(rows, candidates)
        # Reuse the journal's per-ticket candidate slot. Each neutral issue
        # supersedes its predecessor, even if an earlier spelling returns.
        with db:
            # Closed handoffs can be discarded. Never let SQLite recycle a
            # revision and resurrect a reply from an earlier issue.
            revision, = db.execute("SELECT last FROM review_sequence").fetchone()
            for item in rows:
                row = by_id[item["id"]]
                if candidates is not None and "candidate_wrapper" in item and item["candidate_wrapper"] is None:
                    item["candidate_wrapper"] = proposed_wrapper(db, row, info["options"]) or row["current_wrapper"]
                # Blind audits must show defective shipped sentences too. Acceptance
                # still requires a valid wrapper when the decision is recorded.
                if candidates is not None:
                    require_wrapper(db, row, item.get("candidate_wrapper"))
                binding = (handoff_key(row["id"], row["fingerprint"]), item["candidate"], item.get("candidate_wrapper"))
                revision += 1
                db.execute("INSERT OR REPLACE INTO candidate_wrappers(rowid,ticket,candidate,wrapper) "
                           "VALUES (?,?,?,?)", (revision, *binding))
                # Retire earlier tickets for this stable unit, even across a
                # change of text or mode.
                db.execute("DELETE FROM candidate_wrappers WHERE ticket GLOB ? AND rowid != ?",
                           (handoff_key(row["id"], "*"), revision))
                # Forms may be dispatched before the wrapper in separate
                # batches. Retire only those issued for a different sentence,
                # even if a later handoff restores the original wording.
                for uid in row["binding"].get("substitution_ids", ()):
                    db.execute("DELETE FROM candidate_wrappers WHERE ticket GLOB ? AND wrapper IS NOT ?",
                               (handoff_key(uid, "*"), item["candidate"]))
                item["review_id"] = review_id(row, info["options"], [revision, *binding])
            db.execute("UPDATE review_sequence SET last=?", (revision,))
    style = info["style"]
    if blind or candidates is not None:
        style = neutral({k: style[k] for k in ("voice", "tone", "address", "audience", "constraints", "platform")
                         if k in style})
    return dict(batch=number, style=style, items=rows)


def neutral(value, arguments=()):
    """Keep structural facts. The lead must also check free text for editorial hints."""
    if isinstance(value, list):
        return [neutral(v, arguments) for v in value]
    if isinstance(value, dict):
        private = {"author", "reviewer", "hint", "hints", "history", "decision", "reason", "verdict",
                   "feedback", "grade", "severity", "checks", "findings", "proposed", "prior_decision",
                   "assessed", "assessed_wrapper", "candidate", "candidate_checks", "candidate_wrapper",
                   "pending_candidate", "previous_proposal", "proposed_wrapper", "review_required",
                   "source_questions", "source_issues", "review", "review_id", "approval"}
        return {k: neutral(v, arguments if k in ("short", "long") else ())
                for k, v in value.items() if k.casefold() not in private or k in arguments}
    return value


def review_inputs(rows, path):
    """Expose just one candidate per ID. Never forward a worker's whole draft record."""
    drafts = {} if path is None else {d["id"]: d for d in read_list(path)}
    wrappers = {r["key"]: drafts[r["id"]].get("proposed") for r in rows
                if not r["variant"] and r["id"] in drafts}
    fields = ("id", "key", "variant", "locale", "profile", "source", "source_profile",
              "comment", "terms", "value_type", "arg_num", "plural_siblings", "source_substitutions", "source_wrapper")
    facts = ("screen", "component", "scenario", "variables", "constraints", "neighbors", "uses", "samples",
             "layout_risk", "number_roles", "line_breaks", "count_domain", "concepts")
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
        context = {k: neutral(row["context"][k]) for k in facts if k in row["context"]}
        if "variables" in context or "samples" in context:
            catalog = row["source_file"].endswith(".xcstrings")
            arguments = checks.argument_names(row["source"], catalog=catalog)
            if row["source_wrapper"]:
                arguments.update(checks.argument_names(row["source_wrapper"], catalog=catalog))
            for key in ("variables", "samples"):
                if key in context:
                    context[key] = neutral(row["context"][key], arguments)
        item = dict({k: row[k] for k in fields}, context=context, candidate=value)
        item["terms"] = [{k: term[k] for k in ("id", "source", "meaning", "context", "approved", "forbidden",
                                             "inflection", "locked", "brand", "source_forms") if k in term}
                         for term in row["terms"]]
        if row["source_wrapper"] is not None:
            item["candidate_wrapper"] = row["current_wrapper"] if path is None else wrappers.get(row["key"])
        elif row["current_wrapper"] is not None:
            # A plain .strings source may map to a count-only .stringsdict.
            # That wrapper has no separate packet or editable sentence.
            item["candidate_wrapper"] = row["current_wrapper"]
        result.append(item)
    require(not drafts, "Draft IDs outside the selected packet")
    return result


def validate_decision(row, item, options, prior):
    fields = DECISION_FIELDS.copy()
    if item.get("review") == "independent":
        fields.update(("author", "reviewer"))
        fields.update(item.keys() & {"review_id", "isolation"})
        require(item.get("isolation", "unknown") in ("confirmed", "exposed", "unknown"),
                "Expected confirmed, exposed or unknown reviewer isolation")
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


def read_input(source):
    return decode(source if isinstance(source, bytes) else source.read_bytes())


def read_list(path):
    data = read_input(path)
    require(isinstance(data, list) and data and all(isinstance(d, dict) and isinstance(d.get("id"), str)
                                                   for d in data), "Expected nonempty JSON array with IDs")
    require(len({d["id"] for d in data}) == len(data), "Duplicate selection or decision ID")
    return data


def bind_review(db, row, decision, submitted, options):
    wrapper = submitted.get(wrapper_id(row))
    sentence = row["current_wrapper"]
    if row["source_wrapper"] is not None:
        proposed = wrapper.get("proposed") if wrapper else proposed_wrapper(db, row, options)
        sentence = proposed or row["current_wrapper"]
    if decision["review"] == "independent":
        issued = db.execute("SELECT rowid,ticket,candidate,wrapper FROM candidate_wrappers WHERE ticket=?",
                            (handoff_key(row["id"], row["ticket"]),)).fetchone()
        if row["source_wrapper"] is not None:
            require(issued, "Issue the form for its current wrapper with --blind or --candidates.")
        require(issued and issued[2] == decision["assessed"],
                "Candidate differs from the neutral packet or was never issued. Repeat --blind or --candidates.")
        if "review_id" in decision:
            require(decision["review_id"] == review_id(row, decision, issued), "Stale review ID. Repeat the neutral review.")
            decision["review_revision"] = issued[0]
        if row["source_wrapper"] is not None:
            parent = db.execute("SELECT batch FROM units WHERE id=?", (wrapper_id(row),)).fetchone()
            require(parent, "The substitution wrapper is outside the review scope")
            if wrapper or parent[0] is None or decision["verdict"] == "keep":
                require(issued[3] == sentence, "Recheck the candidate in the revised wrapper")
            sentence = issued[3]
        decision.setdefault("isolation", "unknown")
        if not decision.get("review_id") or decision["isolation"] != "confirmed":
            decision.update(review="pending", assessed=None,
                            review_required="Repeat this exact pair in a clean context with its new review ID.")
    if (row["source_wrapper"] is not None or sentence is not None) and decision["assessed"] is not None:
        require_wrapper(db, row, sentence)
        decision["assessed_wrapper"] = sentence


def record(db, root, path):
    info = run_info(db)
    options = info["options"]
    items = read_list(path)
    submitted = {item["id"]: item for item in items}
    require(len(items) <= options["batch_size"], "Too many decisions for one packet")
    batch, pending = None, []
    records, rows = [], []
    for item in items:
        found = db.execute("SELECT batch,data FROM units WHERE id=?", (item["id"],)).fetchone()
        require(found, "Unknown review ID")
        row = decode(found[1])
        rows.append(row)
        prior = record_for(db, row)
        current = found[0]
        if current is None:
            require(prior and prior.get("batch") and prior.get("response") == digest(item)
                    and prior["ticket"] == row["ticket"],
                    "Conflicting or closed review. Use --recheck for disputed decisions.")
            current = prior["batch"]
        else:
            records.append((row, item, prior))
        require(batch in (None, current), "Record only one open packet at a time")
        batch = current
    check_inputs(root, info, rows)
    with db:
        for row, item, prior in records:
            decision = validate_decision(row, item, options, prior or row.get("prior_decision"))
            bind_review(db, row, decision, submitted, options)
            decision.update(batch=batch, response=digest(item), binding=row["binding"], project_id=info["project_id"])
            if "review_required" in decision:
                pending.append(dict(id=row["id"], isolation=decision["isolation"], reason=decision["review_required"]))
            store(db, decision)
            if row["recheck"] is not None and complete(decision, options["depth"]):
                db.execute("INSERT INTO log VALUES ('rechecked',?)", (row["id"],))
            if options["mode"] == "ux-review":
                source_review(db, row, decision)
            # Held and pending rows return at the next scan, never loop in this one.
            db.execute("UPDATE units SET batch=NULL WHERE id=?", (item["id"],))
    return dict(batch=batch, recorded=len(records), review_required=pending)


def _previous_proposals(db, project_id):
    """Keep the last draft for history only. It grants no coverage or write eligibility."""
    drafts = {}
    # Filter the append-only journal before decoding. SQLite JSON extensions
    # are optional on the supported Python versions.
    for (data,) in db.execute("SELECT data FROM log WHERE event='decision' AND instr(data, ?) ORDER BY rowid",
                              ('"verdict":"change"',)):
        item = decode(data)
        if item.get("project_id") == project_id and item["verdict"] == "change":
            drafts[item["id"]] = item["proposed"]
    return drafts


def _report_axes(validate, technical_blockers, covered, reviewed, written, external, previous):
    """Use the same axes for one unit and the combined scope."""
    return dict(technical="blocked" if technical_blockers else "passed",
                linguistic="not-checked" if validate else "complete" if covered else "incomplete",
                reviewed_proposals=None if validate else reviewed, written_this_run=written,
                matched_external=None if validate else external, previous_proposals=None if validate else previous,
                build="unverified", ui="unverified")


def _layout_risk(row, decision):
    """Keep user-identified screens even when no expansion warning fired."""
    context = row["context"]
    predictions = []
    proposed = decision["candidate_checks"] if decision and decision["verdict"] == "change" else []
    for label, findings in (("current", row["checks"]), ("proposal", proposed)):
        if any(f["category"] == "overflow" for f in findings):
            predictions.append(label)
    if context.get("layout_risk") or predictions:
        details = {k: context[k] for k in ("screen", "component", "layout_risk", "uses", "samples", "constraints")
                   if k in context}
        return dict({k: row[k] for k in ("id", "file", "key", "locale", "variant")},
                    **details, predicted_overflow=predictions, ui="unverified")


def report(db, root, *, prefix="", inline=False, final=False, handoff=False):
    artifacts = None if inline else db.artifacts or Artifacts(db, root / WORK)
    try:
        return _report(db, root, artifacts, prefix, final, handoff)
    finally:
        if artifacts:
            artifacts.close()


def _report(db, root, artifacts, prefix, final, handoff):
    info, work = run_info(db), root / WORK
    info.pop("inputs", None)
    info.pop("journal_id", None)
    options = info["options"]
    validate = options["mode"] == "validate"
    previous = {} if validate else _previous_proposals(db, info["project_id"])
    counts, categories = defaultdict(Counter), defaultdict(Counter)
    states, rechecks = defaultdict(Counter), defaultdict(Counter)
    risks, samples, unchecked = [], {}, set()
    queues = {k: Counter() for k in ("unchecked", "source", "existing", "project", "missing", "new_locale", "unconfirmed")}
    blockers = 0
    reported_sources = set()
    source_errors = defaultdict(list)

    def finding(owner, flag):
        nonlocal blockers
        locale = owner.get("locale", "project")
        category = flag["category"]
        categories[locale][category] += 1
        if flag["severity"] not in ("blocker", "major"):
            return
        blockers += 1
        if category == "parse":
            queue = "unchecked"
            unchecked.add(owner["file"])
        elif category.startswith("source-") or category == "missing-source" or locale == info["source"]:
            queue = "source"
        elif category == "missing":
            queue = "missing" if locale in info["existing_locales"] else "new_locale"
        else:
            queue = "project" if locale == "project" or category == "native-authoring" else "existing"
        queues[queue][locale] += 1
        group = samples.setdefault((queue, locale), {})
        if category not in group:
            group[category] = dict(queue=queue, locale=locale, file=owner["file"], key=owner.get("key"),
                                   variant=owner.get("variant"), category=category, reason=flag["reason"])

    for error in info["errors"]:
        finding(error, error)
        if "key" in error:
            source_errors[error["file"], error["key"]].append(error)
    batches = Counter()
    batches_by_locale = defaultdict(list)
    if artifacts:
        prefix = artifacts.prefix(prefix, db.task)
    results = [] if not artifacts and validate else None
    with artifacts.stage(prefix + "results.jsonl") if artifacts else nullcontext() as stream:
        for batch, data in db.execute("SELECT batch,data FROM units ORDER BY rowid"):
            row = decode(data)
            del row["ticket"]
            protected = row.get("protected", False)
            decision = record_for(db, row) if not validate and not protected else None
            stats = counts[row["locale"]]
            stats["units"] += 1
            if row["state"]:
                states[row["locale"]][row["state"]] += 1
            if row.get("recheck_reasons") and (not decision or decision.get("reopened")):
                rechecks[row["locale"]].update(row["recheck_reasons"])
            risk = _layout_risk(row, decision)
            if risk:
                risks.append(risk)
            if batch:
                if batch not in batches:
                    batches_by_locale[row["locale"]].append(batch)
                batches[batch] += 1
            verified = verified_for_run(decision, options)
            # A retained form checked in a new sentence is evidence for that
            # proposed wrapper only. It becomes current after a matching write.
            projected = (verified and decision["verdict"] == "keep" and row["source_wrapper"] is not None
                         and decision.get("assessed_wrapper") != row["current_wrapper"])
            accepted = verified and decision["verdict"] == "keep" and not projected
            external = bool(accepted and decision.get("origin") == "external")
            written = row.pop("written", False)
            historical = previous.get(row["id"])
            if not protected and historical and (not decision or historical != decision["proposed"]):
                row["previous_proposal"] = historical
                stats["previous_proposals"] += 1
            if external:
                stats["matched_external"] += 1
            if protected:
                stats["protected"] += 1
                state = "protected"
            else:
                stats["reviewed" if accepted else "unconfirmed"] += 1
                if not accepted and not validate:
                    queues["unconfirmed"][row["locale"]] += 1
                state = "blocked" if row.get("source_issues") else "unreviewed"
            findings = row["checks"] + row.get("source_issues", [])
            errors = source_errors.get((row["source_file"], row["key"]))
            if errors:
                # The inventory already checked every source plural branch, including
                # fallbacks used by multiple target variants. Keep its finding IDs.
                known = {(tuple(e["variant"]), e["category"]) for e in errors if e["category"].startswith("source-")}
                findings = [f for f in findings if f["severity"] != "blocker" or
                            (tuple(f.get("variant", row["variant"])), f["category"]) not in known]
            prior = row.get("prior_decision")
            if not decision and prior and prior["verdict"] == "hold" and not protected:
                # The question is still open, even though its old evidence
                # cannot be credited under the current review rules.
                state = "pending"
                stats["pending"] += 1
                findings.append({k: prior[k] for k in ("category", "severity", "reason")})
            if decision:
                state = decision["verdict"] if verified else "pending"
                if projected:
                    state = "unreviewed"
                    row["proposed_wrapper"] = decision["assessed_wrapper"]
                    stats["reviewed_in_wrapper"] += 1
                if accepted:
                    stats[decision["review"]] += 1
                elif verified:
                    stats["reviewed_proposals"] += 1
                    stats[decision["review"] + "_proposals"] += 1
                else:
                    stats["pending"] += 1
                if written:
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
                            row["approval"] = approval(info, decision)
            for index, flag in enumerate(findings):
                owner = row
                if flag["category"].startswith("source-"):
                    if flag["category"] == "source-review":
                        owner = flag
                    else:
                        owner = dict(row, file=row["source_file"], locale=row["source_locale"],
                                     variant=flag.get("variant", row["variant"]))
                        flag["finding_id"] = digest([owner["file"], owner["key"], owner["variant"],
                                                     flag["category"], flag["reason"]])[:24]
                    if flag["finding_id"] in reported_sources:
                        continue
                    reported_sources.add(flag["finding_id"])
                else:
                    flag["finding_id"] = f'{row["id"]}-{index + 1}'
                finding(owner, flag)
            # Link each affected translation to its source diagnostics. Their
            # stable IDs and totals belong to the source, once across locales.
            if errors:
                findings.extend(errors)
                state = "blocked"
            technical = bool(errors or blocked(row["checks"]))
            if technical:
                stats["technical_blockers"] += 1
            row["axes"] = _report_axes(validate or protected, technical, accepted,
                                       int(verified and not accepted), int(written), int(external),
                                       int("previous_proposal" in row))
            if options["pseudo"] and row["source"]:
                row["pseudo"] = checks.pseudo(row["source"], catalog=row["source_file"].endswith(".xcstrings"),
                                               source_substitutions=row["source_substitutions"],
                                               plural_arg_num=row["arg_num"])
            row.update(status=state, decision=decision, findings=findings,
                       proposed=decision["proposed"] if decision else None)
            del row["checks"]
            # Keep each JSON record intact for readers that split on Unicode line separators.
            if results is not None:
                results.append(row)
            if stream:
                stream.write(encode(row).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
                         .replace("\x85", "\\u0085") + "\n")
    for stats in counts.values():
        for field in ("reviewed", "independent", "self", "unconfirmed", "protected", "proposed", "applied", "technical_blockers",
                      "reviewed_proposals", "independent_proposals", "self_proposals", "pending", "previous_proposals",
                      "matched_external", "reviewed_in_wrapper"):
            stats.setdefault(field, 0)
    full = options["depth"] == "full" and options["mode"] in ("localize-all", "audit")
    gate = "blocked" if blockers else "incomplete"
    uncovered = sorted(set(info["targets"]) - {loc for loc, c in counts.items() if c["units"] > c["protected"]})
    if full and not blockers and counts and not uncovered and all(
            c["units"] - c["protected"] == c["independent"] == c["reviewed"] and not c["proposed"] for c in counts.values()):
        gate = "technical-and-linguistic-checks-passed"
    totals = Counter()
    for stats in counts.values():
        totals.update(stats)
    axes = _report_axes(validate, info["errors"] or totals["technical_blockers"],
                        counts and not uncovered and not info["errors"] and not totals["unconfirmed"],
                        totals["reviewed_proposals"], totals["applied"], totals["matched_external"],
                        totals["previous_proposals"])
    # Give each queue and locale a turn before showing another category in that group.
    ranked = [(index, list(queues).index(queue), locale, example)
              for (queue, locale), group in samples.items() for index, example in enumerate(group.values())]
    examples = [item[-1] for item in sorted(ranked)[:10]]
    shared = dict(counts=counts, blockers=blockers, gate=gate, axes=axes, queues=queues,
                  xcode_states=states, examples=examples)
    info.pop("approval_scope", None)
    summary = dict(info, **shared, categories=categories, unchecked_files=sorted(unchecked),
                   layout_risks=risks, rechecks=rechecks, batches_by_locale=batches_by_locale,
                   pending_batches=dict(batches), unverified=["visual fit", "native-language human assessment",
                                                              "platform build and unsupported resource formats"])
    if uncovered:
        summary["unverified"].append("no reviewable units for " + ", ".join(uncovered))
    if not artifacts:
        summary["storage"] = dict(created_bytes=0, removed_bytes=0, remaining_bytes=0)
        if results is not None:
            summary["results"] = results
        return summary
    ready = not blockers and not batches and not uncovered and not totals["pending"]
    if not validate:
        ready = ready and totals["unconfirmed"] == totals["reviewed_proposals"]
    finished = final and ready
    summary["task"] = db.task
    summary["finished"] = finished
    artifacts.publish(prefix + "results.jsonl", db.task)
    storage = artifacts.summarize(prefix, db.task, summary, _report_markdown)
    with db:
        if finished and not validate:
            # Replay uses the recorded decision. Keep other scopes' issued
            # candidates intact, including those from an interrupted scan.
            closed = []
            for ticket, data in db.execute("""SELECT c.ticket, u.data FROM candidate_wrappers c
                    JOIN units u ON u.id = substr(c.ticket, 1, instr(c.ticket, ':') - 1)
                    WHERE u.batch IS NULL"""):
                row = decode(data)
                if ticket == handoff_key(row["id"], row["ticket"]):
                    closed.append((ticket,))
            db.executemany("DELETE FROM candidate_wrappers WHERE ticket=?", closed)
        if finished or handoff:
            db.execute("DELETE FROM lead")
        elif db.task and not prefix:
            db.execute("INSERT OR IGNORE INTO lead VALUES (?)", (db.task,))
    return dict(shared, next_batch=min(batches, default=None), report=str(work / (prefix + "report.md")),
                storage=storage, finished=finished, task=db.task)


def _report_markdown(summary, prefix):
    options, axes = summary["options"], summary["axes"]
    batches, examples = summary["pending_batches"], summary["examples"]
    categories, risks = summary["categories"], summary["layout_risks"]
    table = ["# Mobile localization", "",
             f"**{summary['gate']}** · {summary['blockers']} blocking findings · {len(batches)} open packets",
             "", f"Technical · {axes['technical']}  ", f"Linguistic · {axes['linguistic']} (current text)  ",
             "Platform build · unverified  ", "UI · unverified",
             "", f'{options["mode"]} · {options["depth"]} · {summary["files"]} files · source {summary["source"]}',
             f'Targets · {", ".join(summary["targets"])} · ' +
             (f'key filter active ({len(options["key"])} selected, see {prefix}report.json)' if options["key"] else "all keys"),
             ""]
    storage = summary["storage"]
    table.extend([f"Workspace bytes · created {storage['created_bytes']} · removed {storage['removed_bytes']} "
                  f"· remaining {storage['remaining_bytes']}", ""])
    validate = options["mode"] == "validate"
    columns = dict(units="Units", protected="Protected")
    if not validate:
        columns.update(reviewed="Current accepted", independent="Independent", unconfirmed="Unconfirmed",
                       proposed="Proposed", reviewed_proposals="Drafts reviewed", applied="Applied")
    columns["technical_blockers"] = "Technical blockers"
    table.extend(["| Locale | " + " | ".join(columns.values()) + " |", "|---|" + "---:|" * len(columns)])
    for locale, counts in summary["counts"].items():
        table.append("| " + locale + " | " + " | ".join(str(counts[k]) for k in columns) + " |")
    if validate:
        table.extend(["", "Validation excludes language decisions. No proposals or previous reviews were counted."])
    else:
        table.extend(["", f"Applied in this run · {axes['written_this_run']}  ",
                      f"Reviewed pairs matched after external integration · {axes['matched_external']}  ",
                      f"Earlier proposals in the journal · {axes['previous_proposals']} units"])
        retained = sum(c["reviewed_in_wrapper"] for c in summary["counts"].values())
        if retained:
            table.extend(["", f"Drafts reviewed include {retained} retained forms checked in proposed sentences."])
    table.extend(["", "## Blocking examples", ""])
    for item in examples:
        line = (f'{item["locale"]} {item["category"]} · {item["file"]} {item["key"] or ""} '
                f'{"/".join(item["variant"] or [])} · {item["reason"]}')
        table.append("    " + " ".join(line.split())[:300])
    if not examples:
        table.append("No blocking findings in the checked scope.")
    for label, grouped in (("Work queues", summary["queues"]), ("Xcode states", summary["xcode_states"]),
                           ("Reasons to recheck", summary["rechecks"])):
        if any(grouped.values()):
            table.extend(["", f"## {label}", ""])
            for name, entries in grouped.items():
                if entries:
                    heading = "Unconfirmed current units" if name == "unconfirmed" else name.replace("_", " ")
                    table.append(f"- {heading} · " + ", ".join(
                        f"{' '.join(key.split())} ({n})" for key, n in entries.most_common()))
    if batches:
        table.extend(["", "## Open packets by locale", ""])
        for locale, numbers in summary["batches_by_locale"].items():
            suffix = f" and {len(numbers) - 6} more" if len(numbers) > 6 else ""
            table.append(f"- {locale} · " + ", ".join(map(str, numbers[:6])) + suffix)
    if risks:
        table.extend(["", f"## Layout risks · {len(risks)}", "",
                      f"Predictions and declared risks only. See {prefix}report.json for all screens and samples.", ""])
        for risk in sorted(risks, key=lambda r: not r.get("layout_risk"))[:5]:
            line = (f'{risk["locale"]} {risk["key"]} · {risk.get("screen", risk["file"])} · '
                    f'{risk.get("layout_risk") or "Predicted expansion"}')
            table.append("    " + " ".join(line.split())[:300])
    table.extend(["", "## Recurring issues", ""])
    for locale, issues in categories.items():
        table.append(f"- {locale} · " + ", ".join(f"{key} ({n})" for key, n in issues.most_common(5)))
    if not categories:
        table.append("No issue categories recorded.")
    table += ["", f"Skipped units or protected keys · {summary['skipped']}",
              "Unchecked by this script · " + ", ".join(summary["unverified"]),
              "", f"See {prefix}report.json for scope, terminology decisions, exceptions and open packets.",
              f"See {prefix}results.jsonl for full findings, evidence and review status per unit."]
    if summary["task"]:
        table.append(f"Task · {summary['task']}")
    if prefix:
        table.append("The active scan and its open packets are unchanged.")
    else:
        table.append("Each scan replaces the active packets. Use scan PROJECT --mode validate --preview for a separate check.")
        if batches:
            task = f" --task {summary['task']}" if summary["task"] else ""
            table.append(f"Resume with packet PROJECT --batch {min(batches)}{task}.")
    return "\n".join(table) + "\n"


def fresh(db, root):
    meta = run_info(db)
    inv = Inventory(root, meta["options"])
    require(snapshot(inv) == meta["snapshot"], "Resources, evidence, configuration or rules changed. Rescan.")
    bind_source_reviews(db, inv)
    return inv


def exchange_info(db, root):
    """Only explicit project identities can join otherwise independent workspaces."""
    info = run_info(db)
    require(info.get("project_id"), "Set the same unique project_id in each copy and rescan before exchange.")
    require(info["options"]["mode"] in ("translate", "localize-all", "audit") and not info["errors"],
            "Exchange requires a readable target review. Resolve source holds at the lead.")
    fresh(db, root)
    return info


def check_references(decision):
    absolute = r"""file:/+|(?:^|[\s(\[=`"':])(?:/(?![ /])|[a-z]:\\|\\\\[^\\\s]+\\)\S+"""
    for key in ("author", "reviewer", "reason", "evidence"):
        value = decision.get(key, "")
        require(isinstance(value, str) and not re.search(absolute, value, re.I),
                f"Use relative paths in {key} for {decision['id']}")


def export_reviews(db, root):
    info = exchange_info(db, root)
    bundle = {k: info[k] for k in ("project_id", "schema_version", "plugin_version")}
    items = []
    for (data,) in db.execute("SELECT data FROM units ORDER BY id"):
        row = decode(data)
        decision = record_for(db, row)
        if row.get("protected") or row.get("source_issues") or not verified_for_run(decision, info["options"]):
            continue
        # Exclude local response bookkeeping and any claim of writing the destination.
        fields = DECISION_FIELDS | {"mode", "depth", "binding", "assessed_wrapper", "review_id", "review_revision",
                                    "ticket", "isolation", "author", "reviewer", "project_id"}
        entry = {k: row[k] for k in ("id", "file", "key", "locale", "variant", "source", "current")}
        entry["decision"] = {k: decision[k] for k in fields if k in decision}
        check_references(decision)
        items.append(entry)
    bundle["items"] = items
    return dict(bundle, checksum=digest(bundle))


def incoming_decision(db, row, received, info, external):
    """Recheck the portable evidence using local technical and decision constraints."""
    candidate = received["assessed"]
    require_wrapper(db, row, received.get("assessed_wrapper"))
    if received["review"] == "independent":
        binding = [received.get("review_revision"), handoff_key(row["id"], received["ticket"]),
                   candidate, received.get("assessed_wrapper")]
        require(type(binding[0]) is int and received.get("review_id") == review_id(row, received, binding)
                and received.get("isolation") == "confirmed", "Unconfirmed or inconsistent neutral handoff")
    if external:
        received = accepted_text(row, received, "external")
    fields = DECISION_FIELDS | {"author", "reviewer", "review_id", "isolation"}
    response = {k: received[k] for k in fields if k in received}
    response["fingerprint"] = received["ticket"]
    validated = validate_decision(dict(row, ticket=received["ticket"]), response, received, None)
    for key in ("review_revision", "assessed_wrapper", "binding", "project_id"):
        if key in received:
            validated[key] = received[key]
    require(verified_for_run(validated, info["options"]), "Review depth, mode or risk requires reassessment")
    validated["origin"] = received.get("origin", "imported")
    return validated


def import_reviews(db, root, path, accept):
    info = exchange_info(db, root)
    bundle = read_input(path)
    require(isinstance(bundle, dict) and set(bundle) == {"project_id", "schema_version", "plugin_version",
                                                         "items", "checksum"}, "Unknown exchange format")
    checksum = bundle.pop("checksum")
    require(checksum == digest(bundle), "Changed exchange data. Export again.")
    require(type(bundle["schema_version"]) is int, "Expected integer schema_version")
    for name in ("schema_version", "project_id", "plugin_version"):
        require(bundle[name] == info[name], f"Different {name}. Compare projects and versions before reassessment.")
    require(isinstance(bundle["items"], list), "Expected an array of review items")
    candidates, seen = {}, set()
    plan = dict(ready=[], duplicates=[], conflicts=[], stale=[])
    # Validate forms before their wrapper regardless of bundle or packet order.
    matched_forms = set()
    require(all(isinstance(entry, dict) for entry in bundle["items"]), "Invalid exchange item")
    for entry in sorted(bundle["items"], key=lambda item: not item.get("variant")):
        require(isinstance(entry.get("id"), str) and entry["id"] not in seen,
                "Invalid or duplicate exchange item")
        uid = entry["id"]
        seen.add(uid)
        review = entry.get("decision")
        require(isinstance(review, dict) and DECISION_FIELDS | {"ticket", "mode", "depth", "binding"} <= review.keys()
                and review["id"] == uid and review.get("project_id") == info["project_id"]
                and isinstance(review["ticket"], str) and re.fullmatch(r"[a-f0-9]{64}", review["ticket"])
                and review["depth"] in DEPTH and review["mode"] in ("translate", "audit", "localize-all")
                and isinstance(review["binding"], dict) and digest(review["binding"]) == review["fingerprint"]
                and "origin" not in review and "approval" not in review, f"Malformed decision: {uid}")
        check_references(review)
        item = {k: entry.get(k) for k in ("id", "file", "key", "locale", "variant")}
        found = db.execute("SELECT data FROM units WHERE id=?", (uid,)).fetchone()
        if not found:
            plan["stale"].append(dict(item, reasons=["outside active scope"]))
            continue
        row = decode(found[0])
        reasons = differences(row, review)
        if row.get("source_issues") or row.get("protected"):
            reasons.append("source hold or protected resource")
        if any(row[k] != v for k, v in item.items()) or row["source"] != entry.get("source"):
            reasons.append("source or identity")
        external = external_match(row, review, matched_forms.__contains__)
        if reasons and not (external and reasons in (["current"], ["current", "forms"], ["forms"])):
            plan["stale"].append(dict(item, reasons=reasons))
            continue
        require(external or entry.get("current") == row["current"], f"Inconsistent current text: {uid}")
        if not (complete(review, info["options"]["depth"]) if external else verified_for_run(review, info["options"])):
            plan["stale"].append(dict(item, reasons=["depth, mode or insufficient evidence"]))
            continue
        incoming = incoming_decision(db, row, review, info, external)
        prior = record_for(db, row) or row.get("prior_decision")
        if prior and not prior.get("reopened") and all(prior.get(k) == incoming.get(k)
                for k in DECISION_FIELDS | {"review_id", "assessed_wrapper", "author", "reviewer", "depth", "mode"}):
            plan["duplicates"].append(item)
        elif prior or row["recheck"] is not None:
            plan["conflicts"].append(dict(item, local=prior, incoming=incoming,
                                          resolution="Resolve locally with --key and --recheck."))
            continue
        else:
            # A partial bundle may omit a form already reviewed in a different
            # sentence here. Do not silently reopen that form on the next scan.
            for form_id in row["binding"].get("substitution_ids", ()):
                found = db.execute("SELECT data FROM units WHERE id=?", (form_id,)).fetchone()
                form = record_for(db, decode(found[0])) if found else None
                if verified_for_run(form, info["options"]) and form.get("assessed_wrapper") != incoming["assessed"]:
                    plan["conflicts"].append(dict(item, local=form, incoming=incoming,
                                                  resolution="Use --key and --recheck for the wrapper and its forms."))
                    break
            else:
                candidates[uid] = row, item, incoming
        if (row["source_wrapper"] is not None and incoming["verdict"] == "keep"
                and row["current_wrapper"] == incoming.get("assessed_wrapper")):
            matched_forms.add(uid)
    ready = []
    for row, item, incoming in candidates.values():
        if row["source_wrapper"] is not None:
            parent = candidates.get(wrapper_id(row))
            projected = parent[2]["proposed"] if parent else proposed_wrapper(db, row, info["options"])
            if incoming.get("assessed_wrapper") != (projected or row["current_wrapper"]):
                plan["conflicts"].append(dict(item, incoming=incoming,
                                              resolution="Resolve the wrapper first and reassess dependent forms."))
                continue
        ready.append(incoming)
        plan["ready"].append(dict(item, current=row["current"], assessed=incoming["assessed"],
                                  verdict=incoming["verdict"], origin=incoming["origin"]))
    plan["plan_digest"] = digest([checksum, info["approval_scope"], info["snapshot"], plan])
    if accept is not None:
        require(accept == plan["plan_digest"], "Import comparison changed. Preview again.")
        with db:
            for decision in ready:
                store(db, decision)
                db.execute("UPDATE units SET batch=NULL WHERE id=?", (decision["id"],))
        plan["imported"] = len(ready)
    return plan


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


def apply(db, root, selection, *, preview=False, expect=None, final=True):
    inv = fresh(db, root)
    info = run_info(db)
    require(not inv.errors and inv.options["mode"] not in ("validate", "ux-review"), "No writable run")
    selected = read_list(selection)
    rows = {r["id"]: r for r in inv.rows}
    edits, decisions, by_file = defaultdict(dict), {}, defaultdict(list)
    for entry in selected:
        row = rows.get(entry["id"])
        require(row and row["locale"] != inv.source and not row.get("protected"), "Unknown ID or protected change")
        decision = record_for(db, row)
        require(not row.get("source_issues") and verified_for_run(decision, inv.options) and decision["verdict"] == "change"
                and entry == dict(id=row["id"], approval=approval(info, decision)), "Unreviewed or stale selection")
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
            and staged.rules == inv.rules and staged.versions == inv.versions, "Inputs changed during preflight. Rescan.")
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
    selection_digest = digest([selected, expected])
    require(expect is None or expect == selection_digest, "Preview differs from this selection. Preview again.")
    if preview:
        changes = [dict({k: rows[uid][k] for k in ("id", "file", "locale", "key", "variant", "current")},
                        proposed=d["proposed"], checks=updated[uid]["checks"]) for uid, d in decisions.items()]
        retained = [{k: rows[uid][k] for k in ("id", "file", "locale", "key", "variant", "current")}
                    for forms in kept.values() for uid in forms]
        return dict(changes=changes, selection_digest=selection_digest, written=[], applied=0, retained_forms=retained)
    written = []
    try:
        for name, data in overlay.items():
            ids = by_file[name]
            check_inputs(root, info, [rows[uid] for uid in ids])
            with db:
                db.execute("INSERT INTO log VALUES ('planned',?)", (encode(dict(file=name, sha256=digest(data))),))
            write_resource(root, name, data, inv.files[name])
            written.append(name)
            # A later edit may be the companion table. Its freshness check
            # must see these verified bytes, including any intervening drift.
            info["inputs"]["files"][name] = expected[name]
            with db:
                for uid in ids:
                    # Preserve the original finding in the log. The current text
                    # is now accepted, and only this run performed the write.
                    store(db, dict(accepted_text(updated[uid], decisions[uid], "applied"), applied=True))
                for uid, form in kept[name].items():
                    store(db, dict(form, fingerprint=updated[uid]["fingerprint"], binding=updated[uid]["binding"]))
                db.execute("INSERT INTO log VALUES ('written',?)", (encode(name),))
        current = Inventory(root, inv.options)
        require(snapshot(current) == snapshot(staged), "Post-write inventory differs from preflight")
        current.options["recheck"] = False
        scan(db, current, written=decisions)
        return dict(written=written, applied=len(decisions), **report(db, root, final=final))
    except (OSError, ValueError, sqlite3.Error) as exc:
        raise ValueError(f"{str(exc).rstrip('.')}. Verified writes: {written}. Inspect diff and rescan before retrying.") from exc

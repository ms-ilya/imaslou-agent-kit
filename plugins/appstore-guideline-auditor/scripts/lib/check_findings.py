# ABOUTME: Checks a subagent's findings against the catalogue they claim to come from — the rule exists, and its guideline and severity are the catalogue's.
#
# The schema says what a finding must LOOK like. It cannot say whether the
# finding is about a rule that exists, because the schema does not have the
# catalogue: a document naming rule "totally-invented-rule-id" at guideline
# "7.9.9(z)" — a section Apple does not have — is schema-valid, and so is a real
# rule cited at the wrong number with a softened severity.
#
# The contract's two rules about invention are R2, never emit a finding for a
# rule not in the catalogue, and R3, never state a guideline number a rule does
# not carry. In the skill they are instructions, and an instruction is a request
# made of a language model; this check is what makes them hold.
#
# Severity is included because the agent card already says "Severity comes from
# the rule and you do not change it". A claim stated in prose and enforced
# nowhere is a claim that holds until the first run that ignores it.

import json
import os
import sys

from check_catalogue import build_index, citation_drift, incomplete_text

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(os.path.dirname(HERE))
CATEGORIES = ["safety", "performance", "business", "design", "legal"]


def load_catalogue(rules_dir):
    """Returns (rule id -> the fields a finding may not restate wrongly, missing files).

    A category file that is not there is reported, not skipped: with it absent,
    every finding from that category would be refused as citing an invented
    rule, which blames the subagent for a broken installation.
    """
    catalogue, missing = {}, []
    for category in CATEGORIES:
        path = os.path.join(rules_dir, f"{category}.json")
        if not os.path.exists(path):
            missing.append(path)
            continue
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        for rule in doc.get("rules", []):
            catalogue[rule["id"]] = {
                "category": doc.get("category"),
                "guideline": rule.get("guideline"),
                "severity": rule["severity"],
                "verifiability": rule["verifiability"],
                "applies_to": rule.get("applies_to"),
                "always_manual": (
                    rule["verifiability"] == "MANUAL" and not rule.get("applies_to") and
                    rule["detection"]["clauses"] == [{"kind": "always", "present": True}]
                ),
            }
    return catalogue, missing


def check_item(item, record, guideline_state, where, kind, problems):
    if record is None:
        problems.append(
            f"{where}: rule {item.get('rule')!r} is not in the catalogue — R2 forbids "
            "emitting a finding for a rule that has not passed the entry gate"
        )
        return

    if item.get("guideline") != record["guideline"]:
        problems.append(
            f"{where}: cites guideline {item.get('guideline')!r}, but the catalogue records "
            f"{record['guideline']!r} for this rule — R3 forbids restating it"
        )
    if item.get("severity") != record["severity"]:
        problems.append(
            f"{where}: states severity {item.get('severity')!r}, but the catalogue records "
            f"{record['severity']!r} — severity comes from the rule and is not the agent's to change"
        )

    if item.get("applies_to") != record["applies_to"]:
        problems.append(f"{where}: storefront and effective-date scope must match the catalogue")
    citations = item["citations"]
    if record["applies_to"] and not any(c["source"] == "policy" for c in citations):
        problems.append(f"{where}: a regional or dated requirement needs its policy source state")
    verified_sources = {c["source"] for c in citations if c["state"] == "verified"}
    if verified_sources - {"guidelines"}:
        problems.append(f"{where}: only a guideline number can be verified by the catalogue checker")
    if guideline_state == "drifted":
        problems.append(f"{where}: the retrieved guideline drifted for {item['rule']!r}; withhold this rule")
    elif guideline_state != "verified" and "guidelines" in verified_sources:
        problems.append(f"{where}: verified requires a numbered guideline confirmed by this run's guideline text")

    # Verifiability is a ceiling, not an equality: a PROVEN rule may yield a
    # PROBABLE finding. What it may never do is grade above the ceiling, or
    # emit a MANUAL rule as a finding at all.
    ceiling = record["verifiability"]
    if kind == "finding":
        if ceiling == "MANUAL":
            problems.append(
                f"{where}: rule is MANUAL in the catalogue, so it produces a checklist item, "
                "never a finding"
            )
        elif ceiling == "PROBABLE" and item.get("verifiability") == "PROVEN":
            problems.append(
                f"{where}: graded PROVEN, but the catalogue caps this rule at PROBABLE"
            )
    elif ceiling != "MANUAL":
        problems.append(
            f"{where}: appears as a checklist item, but the catalogue grades this rule "
            f"{ceiling} — a rule code can decide belongs in the findings"
        )


def check_file(path, catalogue, guideline_states):
    problems = []
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)

    name = os.path.basename(path)
    category = doc.get("category")
    if name in {f"findings-{key}.json" for key in CATEGORIES}:
        if name != f"findings-{category}.json":
            problems.append(f"{name}: declared category {category!r} does not match the requested category file")
        # A canonical category result accounts for every unconditional manual item,
        # including a rule explicitly withheld because its Apple citation drifted.
        covered = {item["rule"] for key in ("checklist", "withheld") for item in doc.get(key, [])}
        for rule_id, rule in catalogue.items():
            if rule["category"] == category and rule["always_manual"] and rule_id not in covered:
                problems.append(f"{name}: missing unconditional checklist item {rule_id!r}")
    for item in doc.get("withheld", []):
        rule_id = item["rule"]
        record = catalogue.get(rule_id)
        if record is None or record["category"] != category:
            problems.append(f"{name}: withheld rule {rule_id!r} does not belong to {category!r}")
        elif record["always_manual"] and guideline_states.get(rule_id) != "drifted":
            problems.append(f"{name}: unconditional checklist item {rule_id!r} has no confirmed citation drift")
    for kind, key in (("finding", "findings"), ("checklist item", "checklist")):
        for i, item in enumerate(doc.get(key, [])):
            where = f"{name} {key}[{i}]"
            record = catalogue.get(item.get("rule"))
            check_item(item, record, guideline_states.get(item["rule"]), where, kind, problems)
            # A category subagent reporting another category's rule means the
            # fan-out overlapped, and the same finding will arrive twice.
            if record is not None and category and record["category"] != category:
                problems.append(
                    f"{where}: rule belongs to category {record['category']!r}, but this file "
                    f"reports category {category!r}"
                )
    return problems


def main(argv):
    if len(argv) < 2:
        print("usage: check_findings.py <findings.json> [rules-dir [guideline-text]]", file=sys.stderr)
        return 2
    rules_dir = argv[2] if len(argv) > 2 else os.path.join(PLUGIN, "rules")
    catalogue, missing = load_catalogue(rules_dir)
    if missing:
        for path in missing:
            print(f"      catalogue file {path} does not exist — the findings cannot be "
                  "checked against an incomplete catalogue")
        return 1
    guideline_states = {}
    if len(argv) > 3 and argv[3]:
        try:
            with open(argv[3], encoding="utf-8") as fh:
                index = build_index(fh.read())
        except (OSError, UnicodeError) as exc:
            print(f"cannot read guideline text: {exc}", file=sys.stderr)
            return 1
        if not incomplete_text(catalogue.values(), index):
            guideline_states = {key: "drifted" if citation_drift(rule["guideline"], index) else "verified"
                                for key, rule in catalogue.items() if rule["guideline"]}
    problems = check_file(argv[1], catalogue, guideline_states)
    for problem in problems:
        print(f"      {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

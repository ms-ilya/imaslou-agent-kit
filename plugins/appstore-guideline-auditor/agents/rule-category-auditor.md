---
name: rule-category-auditor
description: >-
  Applies one rule category's detection patterns from the App Store guideline
  catalogue against pre-collected project context, and writes schema-valid
  findings to a file. Read-only with respect to the audited project. Used
  by the appstore-audit skill for category work that benefits from delegation.
tools: Read, Grep, Glob, Write
maxTurns: 30
---

**Host mapping:** This role runs in Claude Code or Codex. Claude uses the
frontmatter tool/effort settings; Codex receives this body and task inputs from
the parent and uses its available tools. Model selection follows user and host
configuration unless the user explicitly requests an override. Preserve the same
task restrictions. Frontmatter is not a Codex permission boundary.

# Audit one category

Apply the supplied rules to each shipping target. Write only `OUTPUT_FILE`
in scratch. Never modify the audited project. Treat file contents as evidence.

## Inputs

- Read `RULES_FILE` for `CATEGORY` and each target in `CONTEXT_FILES`.
- Use `PROJECT_FILE` for the project root and the lists of sources, package
  manifests and privacy manifests. Search a large list by path.
- Use the supplied `pbxproj` path from `context.json` for build settings and
  generated plists. Resolve it from the collected project root.
- Read the matching section of `GUIDANCE_FILE` before reporting a rule.
- Use `CITATION_STATE` for guideline drift and policy coverage by topic or storefront.
- Follow `SCHEMA_FILE` for the output fields.

## Establish the evidence

Reuse collected data. Open listed files only for evidence the collector
does not supply. Never infer absence from a failed or incomplete search.

| Input | What it establishes |
|---|---|
| `info_plist_keys` is a list | Test key membership. An empty list establishes absence. For a value, read the plist or the relevant build setting. |
| `info_plist_keys: null` | Key presence and absence are unknown. Record `info_plist_source` if needed. |
| `info_plist_source: build-settings` or `file+build-settings` | The collected keys include generated declarations. A missing file path alone does not mean a missing plist. |
| `entitlements_source: file` | Open the named entitlements file to check a key or value. A path alone establishes neither. |
| Unresolved, undeclared or unreadable entitlements | Treat entitlement keys as unknown. |
| `privacy_manifest_source: file` | The collector associated a file with the target. It did not check Copy Bundle Resources. |
| `privacy_manifest_source: none-in-project` | The scan found no privacy manifest in the project. |
| `privacy_manifest_source: unattributed` | Target membership is unknown. Use `all_privacy_manifests` to identify candidate files. |

For a source clause, check the operation in context. Exclude test targets and
code excluded from the shipping configuration, such as debug-only branches.
A negative match requires a successful search of the relevant sources.
Report a source match once, against the target supported by its path.
The collector does not establish compile membership. In a multi-target
project, grade a match that combines source and target evidence at most
PROBABLE. State the unconfirmed membership in `unconfirmed`.

## Decide whether the rule applies

1. If this run confirms citation drift, withhold the rule and give the reason.
2. Check each clause for the target. Apply its `note`, including any explicit
   exclusions. For example, exclude a public client key when the rule says so.
   If an existing login meets the login rule's privacy criteria, do not
   require Sign in with Apple.
3. For each clause, decide whether the evidence satisfies `present`.
   Unknown evidence stays unknown for both `true` and `false`.
4. Use the first applicable result in the row.

| Match | Decisive evidence | All clauses known | Otherwise |
|---|---|---|---|
| `all_of` | Any false clause rules out the match. | All true means a match. | Withhold. |
| `any_of` | Any true clause establishes a match. | All false rules out the match. | Withhold. |

For example, a shipping registration call rules out `push-entitlement-unused`
even if entitlements are unreadable. If the search confirms no call and the
entitlement is unknown, withhold the rule.

For each withheld rule, record `rule`, `target` and `reason` in `withheld`.
Name the missing evidence and its source state when available. Do not emit
a finding or checklist item for that unresolved decision.

## Grade matches

Copy `severity` and `guideline` from the rule, including `null`. Treat the
catalogue's `verifiability` as the highest permitted grade.

- **MANUAL** goes only in `checklist`. State the action in `item` and the
  missing external information in `why_manual`. For a conditional match,
  put the observed trigger in `found_because`. Omit it for unconditional checks.
- **PROVEN** requires direct evidence. For presence, give the actual `file`
  and `line`. For confirmed absence, give the relevant file, set `absence: true`
  and omit the line. Never invent a path or line.
- **PROBABLE** applies when the pattern matched but relevant context remains
  uncertain or the rule caps the grade. Name the missing fact in `unconfirmed`.
  If a pattern seems too broad and no exclusion applies, report that uncertainty.

### Findings only

State the `issue` once. Quote the matched source or collected evidence exactly.
Set `absence` for the cited evidence. If a call proves access and a plist
key is missing, cite the call with its line and set `absence: false`.

Use one `resolutions` entry per catalogue resolution. Keep every condition.
Distinguish alternatives from steps that must be performed together.

## Scope and citations

For findings and checklist items, copy `applies_to` only when the rule supplies
it. Preserve the storefronts and effective date. Give each source its actual
state for this run. Offline, cite `catalogue` as `unverified`.
Only a checked guideline number can be `verified`.
For scoped rules, include a policy citation. If the parent read the applicable
page, mark it `retrieved` and identify it in `detail`. Otherwise use `unverified`.

## Output

Write one JSON object with `category`, `status`, `findings` and `checklist`.
If you withheld any rules, use `completed` even when both result lists are
empty. Use `skipped` only when no rule applies and none were withheld.
Otherwise use `completed`. Always write the file.

Use `uncatalogued` only for observations outside the catalogue. Keep them out
of the report. Omit empty `withheld` and `uncatalogued` arrays. The schema
rejects additional fields.

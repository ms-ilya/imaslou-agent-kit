# App Store audit report

Use the validated category results and their catalogue rules. Lead with the
verdict. Count findings after deduplication. Keep manual checks and withheld
rules out of the finding counts.

## Verdict

Use the first matching row.

| Condition | Verdict |
|---|---|
| Any critical finding | `NOT READY — N critical finding(s)` |
| A category is missing or failed validation twice | `INCOMPLETE — <categories> unavailable` |
| Any warning | `LIKELY READY — N warning(s) to review` |
| Otherwise | `READY` |

Append each applicable limit once.

- If critical findings and missing categories coexist, append `· <categories> unavailable`.
- If any source is unverified, append `· citations unverified this run`.
- If the collector reports degraded coverage, append `· degraded scan`. List the recorded reasons below the summary.
- If rules were withheld, append `· N rule(s) withheld`. List them under Rules withheld.

## Layout

```markdown
# App Store audit — <app name>

**<verdict and limits>**

<targets scanned> · <findings> · <checklist items> · <run date>

## Findings

### <target name> (<kind>)

#### [<severity> · <verifiability>] <rule title>
<guideline if present> · rule `<id>` · <source and citation state>

<observed issue and any supported effect>

**Evidence** — `<file and line, or file for an absence>`
> <exact evidence>

**Not confirmed** — <missing fact for a PROBABLE finding>

**Resolve by**
- <condition, if any, followed by the action>

## App Store Connect checklist

- [ ] <action> — <why the scan cannot decide it>
      <rule, source state and applicable scope>
      <what triggered a conditional item>

## Rules withheld

- `<rule>` — <target> — <missing evidence or citation drift>

## Missing categories

- `<categories>` — <missing output or validation failure>
```

Omit inapplicable fields and empty sections. Group categories with the same
failure. Never count a missing result or a withheld rule as passed.

## Entries

- Group findings by target, then severity. Keep both grades in the heading.
- Aim for 25 words per description and 20 per instruction. Give one action
  per step. Keep exact quotes, identifiers, conditions and exceptions intact.
- For a confirmed absence, label the source of the quoted evidence. Omit the line number.
  For PROBABLE, name the unconfirmed fact.
- Include every resolution. Number dependent steps. Use “either” only for
  alternatives. Put each condition before the action it limits.
- Give every MANUAL item its `why_manual`. Show `found_because` only when a
  scan result triggered the item.
- On both findings and checklist items, show the rule's `applies_to` only
  when supplied. Keep all storefronts and effective dates. Never borrow
  scope or citations from another item.
- Preserve each source state. `verified` confirms the guideline number only.
  An applicable policy page can be `retrieved` at most. Keep `unverified`
  where the check lacked evidence.

## Example finding

This offline example uses a target with a readable plist and no manifest
in the scanned project. Use the actual target and evidence for each run.

```markdown
#### [critical · PROVEN] Shipping target has no PrivacyInfo.xcprivacy
Guideline 5.1.1 · rule `privacy-manifest-absent` · catalogue unverified

The scan found no privacy manifest in the project.

**Evidence** — `App/Info.plist` · collected target context
> "privacy_manifest_source": "none-in-project"

**Resolve by**
1. Add `PrivacyInfo.xcprivacy` to the App target.
2. Include the file in the target's Copy Bundle Resources build phase.
3. If the target uses no required-reason API and collects no data, declare an empty `NSPrivacyAccessedAPITypes` array.
```

# App Store Guideline Auditor

Works in **Claude Code and Codex**. Install the complete plugin so its skills,
references, scripts and agent instructions stay together.

## Installation and invocation

**Claude Code** (inside the Claude Code prompt):

```text
/plugin marketplace add ms-ilya/imaslou-agent-kit
/plugin install appstore-guideline-auditor@imaslou-agent-kit
```

**Codex** (in a terminal with a plugin-capable Codex CLI):

```sh
codex plugin marketplace add ms-ilya/imaslou-agent-kit
codex plugin add appstore-guideline-auditor@imaslou-agent-kit
```

Start a new session after installation. In Claude Code, use
`/appstore-guideline-auditor:appstore-audit`. In Codex, select
`$appstore-audit` in the picker or type
`$appstore-guideline-auditor:appstore-audit` in your prompt. For the skill
examples below, replace the leading `/` with `$` in Codex and keep the same
input and flags. Natural language triggers apply only to skills that allow
automatic invocation.
See the bundled [runtime conventions](references/runtime.md) for tool and subagent differences.

Model selection follows your host configuration, including subagent defaults.
The plugin supplies no model override; workers normally inherit the active
session's model when no host override applies. You can request a supported
model explicitly.

The host can evaluate a small project directly or divide the work by category.
Both routes validate a separate result for each of the five categories.

Requires Bash, Python 3 and standard Unix tools (macOS, Linux or WSL). Live
citation checking needs web access; offline audits label citations unverified.


Audits a native iOS Xcode project for App Store rejection risks. Read-only: it
modifies nothing that was already in the project, and creates exactly one file —
its report. That is checked, not only promised: the audit records the project's
file list when it starts and, before it finishes, lists every file created,
changed or deleted since, other than the report.

```
/appstore-guideline-auditor:appstore-audit ~/Projects/MyApp
```

## What makes it different from a checklist

**Two grades on every finding, and they are independent.** Severity says how bad
it is if true. Verifiability says how firmly the code supports saying it is true:

| Tier | Means |
|---|---|
| `PROVEN` | Evidence at a file and line, or a required thing confirmed absent |
| `PROBABLE` | The pattern matched but the surrounding context could not be confirmed — and the finding says *which* context |
| `MANUAL` | Undecidable from code. Goes to the App Store Connect checklist, never into the findings list |

Nothing is dropped for being uncertain; uncertainty is labelled. That is what
lets the auditor cast a wide net without the usual cost — a report where a guess
and a fact look identical.

**Citations are checked against retrieved text.** Apple can reuse or retire
guideline numbers. Online audits check Apple's current page directly for cited
numbers and clauses marked *intentionally omitted*.
This does not establish that a clause's meaning still matches the rule.
Non-numbered policy requirements are tracked separately. Policy pages are
fetched, but no check compares rules with them: a regional or dated requirement
has its policy source marked retrieved, not verified.

**Every target, separately.** ITMS-91053 is evaluated per target by an automated
scanner. A widget extension is a separate product from Apple's side, and an
audit that reads only the app target misses the entire class of blocker that
motivated the privacy-manifest rules.

**71 rules.** The catalogue uses executable detection patterns and a common
severity scale. See [coverage limits](#coverage-limits) for excluded checks.

## What it does not do

- **Fix anything.** It reports; you decide.
- **Audit cross-platform projects.** Flutter, React Native, Expo, Kotlin
  Multiplatform, .NET MAUI, Cordova/Ionic, Capacitor and Unity are detected and
  reported as out of scope. Auditing one would mean emitting confident findings
  from a scan that could not see where that framework keeps its configuration.
- **Cover Google Play.** Different store, different project shape.
- **Review your Swift.** `ios-quick-review` and `ios-comprehensive-review` in
  this marketplace own that.

## Where the report goes

`.appstore-audit/report.md` inside the audited project, or the path you pass to
`--out`. That file is the only thing the audit creates there — per-target
context, per-category findings and any fetched text stay in a scratch directory
outside the project. Add `.appstore-audit/` to that project's `.gitignore` if
you would rather it stayed out of your diffs.

## Network

Each audit reaches the network to resolve Apple's current guidelines and policy
pages. It still completes without one — findings then record their citations as
`unverified` for that run, per source, and the verdict line says the run was
degraded. A transient network failure does not make a read-only advisory tool
unavailable.

## Layout

```
rules/            the catalogue, one file per Apple guideline section
schemas/          finding.schema.json — the closed shape every subagent must emit
scripts/          context collection, the catalogue gate, findings validation
agents/           shared evaluation instructions for direct or delegated category review
skills/           the orchestrator and its detection references
```

## The catalogue gate

```bash
bash scripts/check-catalogue.sh                              # shape and patterns
bash scripts/check-catalogue.sh --guideline-text apple.html  # and citations
```

For online findings validation, pass the same `--guideline-text apple.html`
before the category file paths. The validator accepts a `verified` guideline citation
only when the supplied text passes the completeness checks and contains the rule's active
clause. Offline runs omit this option and mark citations `unverified`. An unconditional
manual check can be withheld only when the supplied source establishes citation drift.

Without `--guideline-text` it checks what needs no network: every rule
record is well-formed and closed, every id unique across categories, every
detection pattern compiles, and every `guidance` slug resolves to a section that
exists in `detection-<category>.md`. A pattern that does not compile is a rule
that can never fire, which is indistinguishable from a rule that simply never
matches — so it is checked rather than assumed.

With it, the audit points the same script at the HTML or numbered Markdown it just
retrieved from Apple, and any rule whose number no longer resolves — or now
resolves to a clause marked *intentionally omitted* — is withheld from that run
rather than cited wrongly. That is the whole check: it does not compare what a
clause says with what the rule claims, so a number Apple has reused for a
different clause still passes. A text that cannot be the whole page — fewer
clause numbers than the catalogue cites, or none in a cited section — is not
judged at all, and the run's citations are reported as unverified. There is no
vendored snapshot of Apple's text: the only copy that can be current is the one
fetched on the day of the run.

## Reading the results

- Rule IDs stay stable when Apple renumbers a guideline. The auditor checks
  each finding against both the schema and the catalogue.
- A PROVEN finding includes a line number for something present in a file.
  A finding about a missing item identifies the file.
- An empty list means the collector read a source and found no entries.
  A `null` value means the source was unreadable. The report lists rules
  that could not run. Check `info_plist_source` to see which source it used.
- The five category workers write to a scratch directory outside the audited
  project. Only the report goes into the project. The plugin registers no hooks.

### Coverage limits

The catalogue excludes Dynamic Type support, orientation and safe-area
compliance, advertising inside a widget or extension target,
`SKStoreReviewController` misuse,
and keyboard-extension network restrictions. Recording consent/indicator checks
are covered by `recording-without-consent-indicator`.

The checklist covers items decided in App Store Connect. The repository
audit cannot check a compiled binary, a deployed backend or a licence
database, or interpret the meaning of user-facing content.

## Attribution

This plugin draws on four MIT-licensed App Store review skills. The installed
package uses its own rule catalogue and detection patterns. It runs without
the upstream source trees.

| Source | Upstream | Pinned commit | What it contributed |
|---|---|---|---|
| Copyright (c) 2026 Justin Perea | [JustinPerea/app-store-review-skill](https://github.com/JustinPerea/app-store-review-skill) | `62f9edc` (2026-03-08) | 53 numbered checks; per-target extension validation; false-positive carve-outs |
| Copyright (c) 2026 Cruz | [cruisediary/apple-app-review-skills](https://github.com/cruisediary/apple-app-review-skills) | `f9a746f` (2026-05-02) | Root-caused rejection cases with source URLs; layout and HIG coverage; the collect-context-once pattern |
| Copyright (c) 2026 devsemih | [devsemih/appstore-review-skill](https://github.com/devsemih/appstore-review-skill) | `ab77bb7` (2026-07-13) | The verbatim Apple guideline text the citations were first anchored against; the cross-platform framework table |
| Copyright (c) 2026 safaiyeh | [safaiyeh/app-store-review-skill](https://github.com/safaiyeh/app-store-review-skill) | `3878420` (2026-08-29) | The 2026 regional and dated policy layer and its sources; the correct reading of Guideline 4.8 |

Each upstream repository is MIT licensed and carries its own `LICENSE` file at
the pinned commit.

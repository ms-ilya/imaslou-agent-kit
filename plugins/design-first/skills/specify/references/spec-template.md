# Spec template

Use only the headings below. Omit empty sections except Out of scope.
If nobody set a scope boundary, say so there. Use the record's terms
throughout the stories, requirements, criteria and scenarios.

## Contents
- Sections
- Slot rules
- A requirement states behaviour, not implementation
- A success criterion names its number
- Source tags
- Identifiers are stable
- What the spec never contains

## Sections

```skeleton
# <Feature name>

<One paragraph: whose problem, what changes for them. From ## Problem.>

## User stories

P1 · <story title>
  <One or two sentences. P1 alone must be a shippable slice.>
P2 · <story title>
P3 · <story title>

## Requirements

FR-001  <One testable statement of behaviour.>
        ← <source tag>

## Success criteria

SC-001  <One measurable outcome, with the number in it.>
        ← <source tag>

## Acceptance scenarios

FR-001  Given <state>, when <action>, then <observable result>.

## Out of scope

- <What this deliberately does not do, and why.> ← <source tag>

## Implementation constraints

- <A decision about how, made by the user before drafting.> ← <source tag>

## Chosen approach

<State the chosen strategy and why. Give each rejected option and its reason once.>

## Principle deviations

| Rule, quoted verbatim | Why this feature breaks it | What was considered instead |

## Clarifications

- Q<n> (r<n>) — <question> → <answer>

## Open questions

- [NEEDS CLARIFICATION: Q<n> — <what was deferred, and why>]
```

## Slot rules

| Section | Rule |
|---|---|
| Opening paragraph | The record's `## Problem` line, and at most a sentence or two that summarise the tagged statements below. It carries no tag, so it says nothing they do not. If the record has no problem statement, the spec says so. |
| User stories | Priorities come from the record's `[P1]`/`[P2]`/`[P3]` tags. **Never assigned at drafting time.** When the record ranks nothing, write the stories with no `P<n>` and leave the ranking as the open question the record defers. **P1 alone must be shippable**: if P1 needs P2 to be useful, the priorities are wrong and that is a finding. Like the opening paragraph, a story says nothing the tagged statements do not. |
| Requirements | One behaviour each. Numbered, tagged, testable. A long statement continues on indented lines under its identifier; every other line in the section belongs to an identifier or is a finding. |
| Success criteria | One measurable outcome each, with the number present. |
| Acceptance scenarios | Given/When/Then. **Every `FR` has at least one.** |
| Out of scope | From settled scope-boundary answers, each line tagged with the decision it came from. An empty section means nobody asked; say that rather than deleting it. |
| Implementation constraints | Only what the **user** decided about *how*: a library, where the code lives, a pattern to follow. Each line tagged. The spec does not argue for them; it records them so a plan takes them as given instead of presenting them as its own assumptions. Omit when there are none. Never a place for a design the drafter prefers. |
| Chosen approach | Chosen **and rejected**, with reasons. Omit the section entirely when the strategy phase was skipped; the final report says it was. |
| Principle deviations | Omit when there are none — silence is the pass. |
| Clarifications | One line per `## Settled` entry, **every run**, copied from the record: id, round, title and answer as written there. An `(r0)` entry was never asked, so its title stands where a question would. The rationale stays in the record; this is the index into it. |
| Open questions | Every deferred item, as a marker that opens with its question id. **Once, and here.** A requirement that depends on one says so in words and names the id; it does not repeat the marker, because every marker is counted and carried into the plan as its own question. Never quietly dropped. |

## A requirement states behaviour, not implementation

Name the observable result. If the record identifies the actor, name it.
Keep user-facing names and flags exact. Put user-mandated implementation
details under Implementation constraints with a source tag. Put strategy
choices under Chosen approach. Omit unsupported details.

| Source | Requirement |
|---|---|
| "Deduplicate incoming rows." | "The importer accepts each incoming row at most once." |
| "Return JSON when the user specifies `--json`." | "When the user specifies `--json`, the command returns JSON." |

Neither request sets a performance target or promises compatibility across versions.

## A success criterion names its number

Keep the agreed bound, unit, time window and test conditions. Use digits
in the criterion. For example, “At most 5 attempts per row over 24 hours”
limits attempts. Replacing “attempts” with “retries” can allow an extra attempt.

If the user asks for smooth scrolling without a target, leave the frame
rate open. Record the missing target once under Open questions.

## Source tags

Every requirement and success criterion carries a tag naming where in the record
it came from. So does every out-of-scope line and every implementation
constraint: each is a decision too. An acceptance scenario is keyed by the
requirement it tests and takes that requirement's sources; it carries no tag of
its own.

For example, if Q2 settles owner-only exports, pair the requirement
`FR-002  Only the report owner may export. ← Settled Q2` with
`FR-002  Given a non-owner, when exporting, then access is denied.`
Test the boundary that distinguishes this rule from the format requirement.

Valid sources, and nothing else:

`Settled Q<n>` · `Grounding fact <n>` · `Strategy (chosen)` ·
`Principle: <file>` · `ADR-<id>`

`Principle:` names a principles file the record reads. `ADR-<id>` names an ADR
file in `## Reads` by its leading number (`ADR-0004`), or by its whole file name
without the extension when the file is not numbered.

| ✗ Not a source | ✓ A source |
|---|---|
| `← industry standard` | `← Settled Q4 (r2)` |
| `← discussed in the interview` — no line to check | `← Grounding fact 2` |
| `← Deferred Q8` — a deferral is not a decision | `← Settled Q2 (r1), Grounding fact 7` |
| `← docs/briefs/retry.md` — a file is where a decision came from, not a decision | `← Settled Q1 (r0)` — the entry intake wrote from that brief |
| `← Grounding fact 5`, when fact 5 is graded `unverifiable` — not a fact | the open question that claim became |

**A tag may name several sources, comma separated**, and every one of them is
resolved — a citation in second position is a citation. The plural reads
naturally where it should: `← Grounding facts 15, 41` and `← Settled Q2, Q9` each
name two, the second borrowing its noun from the first.

Leave unsupported targets out of requirements and criteria. For a supported
outcome with missing evidence, keep its existing source and scenario. State
the dependency in words where helpful. Under Open questions link its ID to
one marker. Use the same Q number as the record. For example,

```text
- [NEEDS CLARIFICATION: Q7 — Critical: import requires stable IDs · Affects: FR-001, SC-002 · Check: Read the vendor terms for this migration. Proceed only with an explicit guarantee of stable IDs.]
```

Use the middle-dot separators as shown. Copy the decisive check verbatim.
For critical issues start the opening paragraph with **Provisional** and
identify the affected outcome. For ordinary questions use the same marker
without `Critical:` and omit the check when unnecessary. Use `Affects: none`
only for a question known to affect no planned behavior. An uncertain scope
needs investigation before any claim of readiness. Never duplicate a marker
inline or treat it as a source. Remove only resolved markers on amendment.

`check-spec.sh` checks the tags. The critic checks what the sources support.

## Identifiers are stable

`FR-NNN` and `SC-NNN` are what make the spec addressable. An identifier that
renumbers on a re-draft breaks the thing it exists for.

- Assigned in draft order. **Never reused, never renumbered.**
- A withdrawn requirement stays in place as
  `FR-007 (withdrawn — see Clarifications)`. Not deleted, number not recycled.
- A split becomes `FR-007a` / `FR-007b`. The parent number survives.
- An amendment continues the sequence. A changed compatibility promise keeps
  its requirement ID. Cite the active user decision and update each affected
  scenario, including the outcome for the previously supported client.
  Keep superseded answers in the record and unrelated promises intact.

`check-spec.sh --prev` fails a renumber on an amendment — it is silent damage
otherwise.

## What the spec never contains

Keep the user's implementation constraints and the agreed strategy.
Leave the implementation plan, task breakdown, file-by-file changes and
estimates out of the spec.

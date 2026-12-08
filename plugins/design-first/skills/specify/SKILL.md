---
name: specify
description: "Use when you want a feature specification directly from notes, an idea or a brief, or need to amend one. Checks evidence, resolves gaps and publishes sourced requirements with acceptance scenarios. Stops before planning."
argument-hint: "<idea and/or documents: a brief, notes, an analysis> [--resume] [--scope <path>]"
disable-model-invocation: true
allowed-tools:
  - Read
  - Write
  - Edit
  - Glob
  - Grep
  - Agent
  - AskUserQuestion
  - SendMessage
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/check-tree.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/check-spec.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/make-packet.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/check-critique.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/publish-spec.sh *)
hooks:
  PostToolUse:
    - matcher: "Write|Edit"
      hooks:
        - type: command
          command: 'bash "${CLAUDE_PLUGIN_ROOT}/scripts/hook-validate.sh"'
---

# ABOUTME: Turns notes or a brief into a sourced feature spec and an auditable decision record.

Read [runtime conventions](../../references/runtime.md) before starting.
Load each section once, when needed. Bare reference filenames are in
`<skill-dir>/references/`. On failure, consult the relevant guidance in
`degradation.md` and disclose any limitations.

Use `$ARGUMENTS` (notes, an idea or a brief) directly. Resolve material gaps
here without a separate interview or creating a brief. Draft from saved evidence, seek
independent critique and publish. Stop at the spec. No task breakdown,
implementation or estimates.

## Rules

| ID | Rule |
|---|---|
| **R1** | Write every decision and its rationale to `tree.md` before rendering the next round and before any other tool call: at intake for what the input already decided, then once per round. Whatever exists only in the conversation is gone after a compaction. |
| **R2** | Find facts before a round, never during one. A prompt that is open to the user cannot be held while an agent runs. |
| **R4** | Give every question a recommended answer and one line naming what the answer changes. Without them a round reads as a form. |
| **R6** | Report counted cost when the run ends: clarifying rounds and critic passes. Both can be counted from the files the run wrote. |
| **R8** | Do not ask the user what a fact-finder could look up, or what their own input already answers. One such question costs the trust every other question depends on. |
| **R9** | Ask at most 5 questions in a round and run at most 2 rounds in a session. What is still open after that ships as `[NEEDS CLARIFICATION]`: an interview that keeps growing means the input needs work, not that the run needs more rounds. |
| **R10** | Every requirement, success criterion, out-of-scope line and implementation constraint in the spec carries a source tag that resolves in `tree.md`. Leave unsupported claims out of binding statements. Record unresolved choices once under Open questions so they cannot be mistaken for decisions. |
| **R11** | State no number you cannot count. Token spend, context percentage and elapsed cost cannot be observed from inside a run, so reporting one is invention. |
| **R12** | The critic never blocks the deliverable. Two passes at most, then write, with the unresolved findings attached to the critique file. |
| **R13** | Enforce the rules the project stated, never your own taste. A rule nobody wrote down is not a finding. |
| **R14** | Write an ADR only for a decision that passes all three tests: hard to reverse, surprising without context, the result of a real trade-off. A long decision record is a worthless one. |
| **R15** | Never silently overwrite an existing spec. Offer amend, restart or read-only, and wait for the choice. |
| **R16** | Never silently skip a phase. When the clarifying phase or the strategy phase does not run, say so and say why. |
| **R17** | Write only inside the spec root (`docs/specs/` unless the project keeps one elsewhere), plus the ADR directory. Every other file in the repository is read-only to you. |

## The design record

The spec root holds all specs and the shared glossary. For a new feature,
`<specdir>` is `<spec root>/<YYYY-MM-DD>-<slug>/` using the session date.
Build `<specdir>/tree.md` from the input. Set `Next phase` in `## Protocol`
to 1 at creation and advance it after each phase for `--resume`. A draft
(`spec.draft.md`) signals work in progress, even beside a published `spec.md`.

In Claude Code, a `PostToolUse` hook checks every write to the record and draft.
In Codex run the matching check after each write, before proceeding.

- `bash "<plugin-root>/scripts/check-tree.sh" "<specdir>/tree.md" --closed-world`
- `bash "<plugin-root>/scripts/check-spec.sh" "<draft>" --tree "<specdir>/tree.md" --closed-world`

These check partial work. Run the full gates explicitly on both hosts.
Fix hook and script findings independently of the critique. For an
unparseable record, run `bash "<plugin-root>/scripts/check-tree.sh" "<specdir>/tree.md" --doctor`.

## Phase 0 — RESOLVE

Read the [argument rules](references/invocation.md#what-the-user-can-pass)
through “How much gets asked”. Leave document intake for Phase 1.
Read supplied documents now. Report missing paths and leave their contents
unknown. Use the [shared discovery procedure](../../references/discovery.md)
before any question, early exit or decision to skip a round, including on
resume. Respect `--scope` and disclose unavailable evidence. Check the
project for these conventions.

| Thing | Default | Detection wins |
|---|---|---|
| Spec root | `docs/specs/` | existing `docs/specs/`, `specs/`, `.plans/` |
| Glossary | `<spec root>/GLOSSARY.md` | never overridden. An existing root glossary or `memory-bank/` is read and linked, never written |
| ADR directory | `docs/adr/` | existing `docs/adr/`, `docs/adrs/`, `adr/` |
| Stack layer | none | within the feature's scope (`--scope`, or the directories the input names), by content: `.swift`, `Package.swift`, `*.xcodeproj`, `*.xcworkspace` → `swift` · `tsconfig.json`, `.ts`, `.tsx` → `typescript` · `pyproject.toml`, `requirements.txt`, `.py` → `python`. A layer is for an application in that stack: a shell script that embeds Python, or a build file, loads none. When unsure, none |
| Principles | none | instructions already supplied by the host, then applicable project `AGENTS.md` / `AGENTS.override.md`, `CLAUDE.md` and conditional rule files. In Claude Code include applicable user instructions under `~/.claude/`; in Codex include the host-provided global instructions (normally under `~/.codex/`, or its configured home). Follow the host’s precedence and directory scope; do not activate unrelated language rules or load another host’s personal settings as instructions |
| Version control | — | whether a `.git` directory sits at or above the spec root. An amendment replaces `spec.md`, so without history the previous version is gone: say so before amending |

An explicit decision during planning selects amend for that promise alone
(R15). Follow [the approved amendment procedure](references/planning-amendment.md#after-approval)
and return the saved revision and report to the invoking planner.

For a standalone request, an existing slug offers three choices (R15):

- **amend**: append a session, revisit affected deferrals, preserve unrelated open IDs, strike
  through superseded answers, draft again.
- **restart**: copy `tree.md` to `tree.archived-<date>.md`, then start the
  record again. The `## Sessions` line says `(restart)`.
- **read-only**: print the state, stop.

On amend or `--resume`, load `tree-format.md` now. Recheck affected evidence
before resuming at the recorded phase. If it changed, return to grounding
and update coverage first.

If the evidence still leaves the idea too vague to name, ask for the missing
outcome and wait. Continue this request when it arrives. Even a one-line change
gets checked for hidden risk. When the evidence settles it, write a concise
spec without a round.

Otherwise say in a few lines what you received and what you resolved. Nothing is
written in this phase.

## Phase 1 — INTAKE AND GROUND

Load `tree-format.md` unless already read. With input documents, also follow
[document intake](references/invocation.md#intake-reading-what-the-user-passed),
including importing decisions and grading claims. Check each goal, target
and exclusion against its source. Copy supported decisions verbatim to
`## Settled` as `(r0)`. Verify repository claims and keep assumptions and
open questions on the frontier.

Create `<specdir>` and write `## Problem`, `## Protocol` (`Round: 0 of 2`),
`## Reads`, `## Sessions` and the `(r0)` entries to `tree.md` before dispatch
(R1). List only existing drafting inputs in `## Reads` — supplied documents,
sources of applicable principles, then the glossary and relevant ADRs.
Capture source code evidence in grounding facts instead.

On a stack detection, load that stack's two `references/<stack>/` files before
dispatching; they say what to look for. Exactly one layer loads, or none. When
the scope spans two stacks, use the evidence to identify the relevant side.
Ask only if the choice remains consequential and unresolved.

A source file the input names is yours to read when it is short enough to read
whole; record what you find as `(read at intake, r0, high)`. Fact-finders are
for what lies beyond it: other files, call sites, conventions, whether something
exists. Do not send a question you have already answered.

In one message dispatch only the fact-finders needed, one for searches and
one for code analysis. Skip dispatch when there's no code to investigate.
Use `design-first:fact-finder` in Claude Code. In Codex give a fresh worker
`<plugin-root>/agents/fact-finder.md` per the runtime conventions. Include
the scope path if set and specific questions or claims to grade as confirmed,
contradicted or unverifiable. Split each kind into batches of about six.

A return that does not contain `Q:` / `FACT:` / `EVIDENCE:` / `CONFIDENCE:` /
`NOT_FOUND:`, plus `VERDICT:` for a claim, is not an answer. Continue the worker
once with the host's follow-up/resume tool, asking for the report in the schema,
and only then treat the dispatch as failed. A message that does not start a
new turn is not a retry.

Read the glossary and applicable principles yourself. Search the ADR directory
and open decisions relevant to this feature. Record `## Principles in force`
and `## Grounding facts` with repository-relative `path:line` citations.
Open cited lines yourself before reporting contradictions.

Complete the shared counterexample and integration checks before closing
coverage. Show findings, questions they settled, every contradicted claim
and decisions imported from the input, one line each. Continue without
waiting for a reply.

## Phase 2 — CHECK COVERAGE AND CLARIFY

Load `coverage-taxonomy.md` and `frontier.md`.

1. Score coverage from the record, using the taxonomy's category names verbatim,
   and write the table to `## Coverage`.
2. Build the frontier: categories that are Missing or Partial, contradicted
   claims, the input's own open questions, and, when there is more than one
   user-visible behaviour, behaviours the input did not rank. Apply the
   frontier's "earns a slot" test to each. Write `## Frontier`, `## Blocked` and
   `## Deferred`; a list with nothing in it keeps its heading and stays empty.
3. **Decide whether to ask at all.** A consequential untested assumption
   keeps its category open. If nothing answerable remains that could change the
   work, skip the round. Move what is left on the
   frontier to `## Deferred`, each with a question id and `(r0)`, and apply
   the taxonomy's deferral rules. Keep high-impact gaps Partial or Missing. Say in a line or two (R16)
   what the input already settled and what was deferred. Go to Phase 3.
4. Otherwise render a round. Load `question-format.md` the first time. Take
   the top questions by Impact × Uncertainty, five at most (R9). A term an
   answer hinges on is challenged inside the question that uses it, two per
   round at most. The Phase 1 summary is the round's grounding block; do not
   write it twice.
5. Append every answer and its rationale to `tree.md` with `Edit` (R1). Write a
   glossary entry for each term that resolved; load `glossary-format.md` on the
   first.
6. Replay affected cases and re-score coverage. Retire superseded answers
   from the active record, preserving their history and the reason for the
   change. Update dependent conclusions and examples, `Round` and `## Sessions`.
7. Validate, and fix until clean:
   `bash "<plugin-root>/scripts/check-tree.sh" "<specdir>/tree.md"`

A second round runs only if a material question is now answerable. When the
rounds end, move remaining questions to `## Deferred`. A
category still Missing then gets one deferred question of its own, so it ships
as an open question like any other.

Deferral is transitive: deferring a question defers everything blocked behind it,
in one step. A category is `Clear*` only if nothing high-impact in it was
deferred, and prints with its count everywhere.

If further conversation cannot establish critical evidence, stop asking.
Save the record and spec as provisional. Use the stable ID and decisive check
from `tree-format.md` and the scope links in `spec-template.md`. A supported
outcome can depend on an unconfirmed fact. Preserve that distinction.

Run the full `check-tree.sh` gate after deferral, including zero-round runs.

## Phase 3 — STRATEGY

Reuse a supported choice without another question and record its rationale.
If only one approach is viable, explain why the comparison was skipped (R16)
and leave `## Strategy` out of the record. Defer a choice that depends on
unavailable evidence. Compare approaches only for a remaining material choice.

For that choice, propose 2–3 approaches with their trade-offs. Use the host’s question
tool. In Claude Code, `preview` blocks of at most 12 lines can show shape, not
code. In Codex, put the same comparison in supported question text or chat; do
not send unsupported `preview` or `multiSelect` fields. Record the
chosen approach and the rejected ones, with reasons.

If the choice is contested and hard to reverse, point at `/multi-agent-debate`.
A suggestion, never a call.

## Phase 4 — PROMOTE DECISIONS

Load `adr-format.md` only if a candidate exists. Apply R14's three tests; a typical run promotes zero or one.

Write qualifying ADRs as `Status: Proposed`, with a back-link to `<specdir>` and
a name that matches the directory's own convention. Add them to `## Reads`.

## Phases 5 to 7 — DRAFT, CRITIQUE, PUBLISH

Follow [drafting, critique and publication](references/drafting.md)
for the commands and report. Use only the active record and the files in
`## Reads`. Exclude conversation and `## History`. Verify every source tag
and the meaning it supports (R10).

Run the full draft check before review. Use `<plugin-root>/scripts/make-packet.sh`
to include the rubric for the critic, `<plugin-root>/scripts/check-critique.sh`
to validate and reconcile replies, and `<plugin-root>/scripts/publish-spec.sh`
to publish the checked draft and traceability.

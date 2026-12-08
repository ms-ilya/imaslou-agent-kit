---
name: to-plan
description: "Use when a feature spec exists and you need a technical plan before implementation. Investigates current callers and contracts and produces ordered tasks with verification steps and quoted completion conditions."
argument-hint: "<slug> | --from-spec <path> [--out <dir>] [--tasks-only | --extend]"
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
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/make-packet.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/publish-spec.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/check-plan.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/check-spec.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/check-critique.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/make-progress.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/make-plan-packet.sh *)
hooks:
  PostToolUse:
    - matcher: "Write|Edit"
      hooks:
        - type: command
          command: 'bash "${CLAUDE_PLUGIN_ROOT}/scripts/hook-validate.sh"'
---

# ABOUTME: Investigates the current project and turns a saved specification into a checked technical plan and tasks.

Read [runtime conventions](../../references/runtime.md) before starting.
Load each section once, at the step that needs it. Run the bundled checks
as shown, quoting each resolved path.

Write the plan and tasks in the selected plan directory and the review packet
in `<specdir>/.work/`. Only an explicit user decision can authorize amending
the selected spec. For this skill the write scope is narrower than R17.
Leave application code, other designs, ADRs and the glossary untouched.
No implementation or estimates.

## Rules

| ID | Rule |
|---|---|
| **R11** | State no number you cannot count. Token spend, context percentage and elapsed cost cannot be observed from inside a run, so reporting one is invention. |
| **R12** | The critic never blocks the deliverable. Two passes at most, then write, with the unresolved findings attached to the critique file. |
| **R13** | Enforce the rules the project stated, never your own taste. A rule nobody wrote down is not a finding. |
| **R17** | Write only inside the spec root (`docs/specs/` unless the project keeps one elsewhere), plus the ADR directory. Every other file in the repository is read-only to you. |
| **R18** | Cover every requirement and success criterion in the spec with at least one task, or list it under `## Not planned` with the reason it was left out. A plan that silently drops a requirement reads exactly like one that covers it. |
| **R19** | Tag every task with the requirements it covers. Work no requirement asked for is legal, and goes under `## Enabling work` with what it unblocks; it is never left untagged. |
| **R20** | Do not plan around an unresolved `[NEEDS CLARIFICATION]` as though it were settled. Carry every marker into the plan and mark the tasks it blocks, or a deferral becomes an assumption nobody noticed making. |
| **R21** | Do not present an implementation decision the spec did not settle as settled. It goes in `## Plan assumptions` with what reversing it would cost: the spec is behaviour-only, so every technology choice in the plan is new. |

## Design authority and technical evidence

Stay in the invoking session on both hosts so a user decision can resume
this request. Delegate only read-only investigation and independent review.
Give each critic a fresh context and only its own packet. Never use an
investigator as the independent reviewer.

Use the saved spec and `tree.md` as design authority. Reopen sources in
`## Reads` as needed to verify relevant decisions, constraints or discrepancies.
Investigate current callers and tests beyond that list. Record observations
in the plan. Technical evidence alone cannot change a promise or priority.

## Resolve one saved specification

Plan directly from a finished spec without starting an interview. Produce
the plan and tasks in one request. With no input, list unplanned features and stop.
For a slug, find `<spec root>/*-<slug>/spec.md` under the project's spec root
(`docs/specs/` by default, also `specs/` or `.plans/`). Report missing or
ambiguous matches and stop. With `--from-spec <path>`, use that exact file,
including its filename. Resolve paths once and reuse them throughout.

- `<spec>` is the chosen file, `<specdir>` its parent. Read the adjacent
  `tree.md` and check the saved input with
  `bash "<plugin-root>/scripts/check-spec.sh" "<spec>" --tree "<specdir>/tree.md"`.
  If a required input is missing or invalid, or the spec has no requirements,
  report the gap and stop. Never substitute a draft or a remembered decision.
- `<plan-dir>` defaults to `<specdir>/plan`. Honor `--out <dir>` inside the spec
  root (R17). Use the same directory for **all** tasks, checks and review files.
  Resolve output paths before writing. Refuse linked destinations and redirected
  directories. Keep every write inside the selected design paths.
  Run project-relative checks from the repository root. For nonstandard paths
  run explicit checks on both hosts because the hook infers the default layout.

For an existing plan, read the map, prior baseline and **all** task files
before any edit. Without a request to update it, report its path, counts
and statuses and stop. An explicit replan or `--extend` refreshes the map
and adds tasks for uncovered IDs. `--tasks-only` refreshes tasks when the
map still fits. In every mode keep the existing IDs and execution records
in place. Never move a plan aside or regenerate tasks from scratch.

## Phase 8 — INVESTIGATE AND SLICE

Read `<plugin-root>/skills/specify/references/task-slicing.md` and
`<plugin-root>/skills/specify/references/plan-template.md`.

For each change, follow a concrete input from its entry point to the producer
and affected consumers. Search by symbols, route or data keys to find callers
the interview missed. Open the relevant branches, fixtures, tests and project
constraints. Recheck old citations and resolve discrepancies before relying
on them. Stop once you can explain the contract and its failure cases or
identify the specific evidence you lack.

Record this in the plan's `## Contracts and verification`. Cite opened locations
as project-relative `path:line`. Separate observed behavior, inferred effects
and unknowns. For example, a decoder that accepts only `id` can reject a response
with an extra field. Give the coding agent the fixture and how to exercise
both inputs, the predicted result for each and the result the spec requires.
Describe those checks without implementing or claiming to have run them.

If a consumer is unavailable, state what you searched, the missing contract,
the affected IDs and the check that could settle compatibility. A passing
producer test alone cannot establish that the consumer works. Keep material
gaps and conflicts open and withhold affected instructions until resolved.

### Resolve facts and ask about changes to a promise

Cite a routine fact confirmed by a caller and current test without asking.
Investigate discrepancies. For missing evidence, name the decisive check
instead of asking the user to guess. For a consequential conflict, follow the
[read-only preflight](../specify/references/planning-amendment.md#before-asking)
before asking. Cite the FR or SC, caller, test and concrete consequence. Explain
the viable choices and recommend one with a reason. Unless already decided,
ask whether the promise may change using the host's question tool or chat.

- **Preserve or decline.** Keep the spec unchanged. Plan only work consistent
  with the original promise. If no compatible path is known, keep that gap open.
- **Amend.** After explicit approval, follow the [amendment procedure](../specify/references/planning-amendment.md#after-approval)
  in this request. Only this path uses `<plugin-root>/scripts/check-tree.sh`,
  `<plugin-root>/scripts/make-packet.sh` and `<plugin-root>/scripts/publish-spec.sh`.
  Verify the published spec, record and traceability before planning affected
  work. Refresh dependencies and completion quotes from that revision.
- **Pending.** No reply, an interruption, a host that cannot resume or write,
  or a failed amendment leaves the last valid spec authoritative. Report
  the issue and the decision or repair needed. Keep a stable plan-local
  question and block the affected tasks and dependents without implementation
  instructions. Continue independent planning. On resumption verify the
  saved files and clear only the question that was resolved.

### Slice against the saved revision

Before writing, explain the proposed slices in a short paragraph. Check
coverage and exclusions (R18), quoted conditions or enabling work (R19),
and the reversal cost of each technical choice left open by the spec (R21).
Honor all implementation constraints. M1 must cover exactly P1. If the
stories have no priorities, plan one milestone and report that the spec
left the split open.

## Phase 9 — WRITE

Validate the file just written. Claude Code runs the hook for the default
layout. In Codex, and on either host for nonstandard paths, run
`bash "<plugin-root>/scripts/check-plan.sh" "<plan-dir>" --spec "<spec>" --repo-root . --closed-world --changed-file "<absolute path just written>"`.
Run the full gates on both hosts after regenerating the graph.

In this request write `<plan-dir>/plan.md` and `<plan-dir>/tasks/T01.md`
onward using both skeletons. Start with the contracts and evidence from
Phase 8. Give each observable slice its own task, or list the enabling task
and what it unblocks. Assign prerequisites before dependents. Leave a sibling
independent unless it actually needs another result. Call out shared files
and state that would make concurrent edits unsafe.

Each task owns its IDs, dependencies, milestone, status, locations and
actions. In `## Verification` name the affected contract and give a reproducible
exercise with inputs and expected observations. Under `## Done when`, copy at
least one complete scenario per FR and the criterion for every SC claimed.
No parallel editable checklist. A reader starting with the files alone should
be able to find a first change, its contract and how to demonstrate success.

For an **existing plan**, compare the prior statements and scenarios with
the saved spec before editing any task, including after an approved amendment.
Check each affected consumer against its caller and tests. When a changed
producer leaves a consumer's contract intact, record the evidence using the
template's one-use `Unchanged` line. Then run the comparison below. For a
**first plan**, run it after writing the map and all new tasks.

```
bash "<plugin-root>/scripts/make-progress.sh" "<plan-dir>" --spec "<spec>" --replan
```

Read back the changed files. Check each `Revalidate:` reason and prior
condition. Preserve every status recording work, checked action, execution
summary and earlier check. Review the current scenarios against the task's
actual scope. Update pending work and its checks against the saved revision.
Keep unrelated task files byte-for-byte unchanged. Never add a claimed
result or clear a revalidation flag. Report missing previous evidence. If
the comparison finds an unassigned scenario or criterion, assign it verbatim
to an existing task or a new task with the next free ID, then rerun the
comparison. Preserve prior results and conditions. For other comparison
errors, preserve the original files and report the unresolved mapping.

Before independent review, record the upstream verdict, confidence, paths,
unresolved criticism and limits under `## Review evidence`. Match the
`Spec SHA-256` printed by the graph tool to the upstream critic packet for
that exact draft. Verify its reply with `check-critique.sh` before relying
on it. An amendment may have its review under the staging directory. If
evidence is incomplete or from a different revision, say so. A published
spec alone establishes no verdict.

Carry every open marker verbatim. Use the template's scope rules to join
affected IDs to tasks, including direct task IDs for enabling work, then
follow each prerequisite to all its dependents.
Record every independent cause in `Blocked by:`. Withhold steps that would
assume an answer. Keep independent work available. After a resolution remove
only that reason, then recalculate waits. If scope remains unknown, report
the missing evidence and withhold a readiness claim.

Leave the `## Task graph` table empty at first — it is **generated**, never hand
written. Then:

```
bash "<plugin-root>/scripts/make-progress.sh" "<plan-dir>" --spec "<spec>"
bash "<plugin-root>/scripts/check-plan.sh" "<plan-dir>" --spec "<spec>" --repo-root .
```

Fix checker findings directly, for at most three rounds. Keep them separate
from critic findings. New tasks start `Planned`, or `Blocked` when they need
an open answer. Never write an execution summary or mark a task `Done`.

## Phase 10 — CRITIQUE

After full validation succeeds, build the packet with the script. It includes
the rubric for the critic. Compare the packet's spec digest with the gate's.
If they differ, reopen the saved input and reconcile changes before dispatch.

```
bash "<plugin-root>/scripts/make-plan-packet.sh" "<plan-dir>" --spec "<spec>" --tree "<specdir>/tree.md" --out "<plan-dir>/.work/plan-critic-packet.md"
```

Use `design-first:plan-critic` in Claude Code. In Codex give the body of
`<plugin-root>/agents/plan-critic.md` to a fresh independent worker per the runtime
conventions. Give the critic one input, the absolute path of the packet,
and permission to spot-check only the implementation locations it cites. Do not paste the packet into
the prompt, and do not send the plan files instead. `.work/` holds working state
and ignores itself in version control; leave it where it is.

Save the critic's reply verbatim as `<plan-dir>/plan-critique.md`, then validate
it:

```
bash "<plugin-root>/scripts/check-critique.sh" "<plan-dir>/plan-critique.md" --single --packet "<plan-dir>/.work/plan-critic-packet.md"
```

The script checks the reply's shape, that a clean verdict names what it checked,
and that every quote is text the packet contains. When it fails, dispatch the
critic once more with the same packet path and what the script printed, and save
that reply over the first. If it fails again, carry on: a finding whose quote is
not in the packet is not acted on, and the report says so.

Use at most two independent passes total, including any retry. Reconcile
findings against today's files. Correct grounded issues within the plan's
authority. If any inputs change, regenerate the graph, rerun the full gate
and use the remaining pass on a packet carrying the first pass:

```
bash "<plugin-root>/scripts/make-plan-packet.sh" "<plan-dir>" --spec "<spec>" --tree "<specdir>/tree.md" --pass1 "<plan-dir>/plan-critique.md" --out "<plan-dir>/.work/plan-critic-packet.pass2.md"
```

Save that reply as `<plan-dir>/plan-critique.pass2.md` and reconcile the two:

```
bash "<plugin-root>/scripts/check-critique.sh" "<plan-dir>/plan-critique.md" "<plan-dir>/plan-critique.pass2.md" --packet "<plan-dir>/.work/plan-critic-packet.pass2.md"
```

The script checks second-pass dispositions and reports the finding IDs still
open. Deliver the plan even with open findings (R12). Keep each reply with
its input packet. For the execution handoff, map each grounded, unresolved
blocking finding to the affected tasks using the finding's evidence, task
IDs or requirement IDs. Withhold affected tasks and their dependents.
If the scope is uncertain, claim readiness only for work you can show is
independent. An advisory finding alone never withholds a task. If the second
reply is missing or invalid, use the unresolved findings from the validated
first reply after checking them against the current files.

## Phase 11 — REPORT

Reopen the saved spec and task files. Confirm that the only writes were
authorized design artifacts and that new tasks have no checked actions or
execution claims. Compare previous results and unrelated task files with
their original contents. Run the final gates from the project root.

```
bash "<plugin-root>/scripts/check-spec.sh" "<spec>" --tree "<specdir>/tree.md"
bash "<plugin-root>/scripts/make-progress.sh" "<plan-dir>" --spec "<spec>"
bash "<plugin-root>/scripts/make-progress.sh" "<plan-dir>" --spec "<spec>" --check
bash "<plugin-root>/scripts/check-plan.sh" "<plan-dir>" --spec "<spec>" --repo-root . --review-packet "<latest reviewed packet for this plan>"
```

The packet check covers the entire rendered packet and the saved inputs,
including task edits outside the graph. If the packet is missing, invalid
or stale, reconcile the inputs and use a fresh packet and review if a pass
remains. Keep previously reviewed packets intact. If no review applies to
the saved revision, run the full gate without `--review-packet` and report
the gap. A matching packet alone does not establish a critic verdict.
Never describe failed validation as a checked plan or announce readiness
from a partial check.

Report once, in this same planning request.

- Identify the saved spec path and SHA-256, plan and task paths, milestone
  boundaries, what each delivers and prerequisite order. Count actual tasks.
- Start with the graph's ready IDs, then apply the review holds from Phase 10.
  Report the resulting execution-ready count and IDs, saying **zero ready
  tasks** when none qualify. Name the review finding IDs and affected tasks
  alongside question blockers, ordinary waits and revalidation. Give the
  required checks or decisions and identify any retained historical results.
- List omitted IDs with reasons, assumptions with reversal costs, any
  provisional scope and missing contract evidence. Flag when over a third of
  requirements are blocked or assumptions outnumber tasks.
- Name checks run, outcomes and failures. Give actual independent passes,
  verdict, confidence, unresolved findings, missing evidence and review
  paths for both the spec and plan. Do not count replies from other runs.
- Stop here. Hand execution to the regular coding agent. No application edits,
  task execution, new completion records, release action or follow-up command
  to generate tasks.

## Degradation

Consult the applicable row of `<plugin-root>/skills/specify/references/degradation.md`
for an unusable critic reply, unresolved criticism after two passes or an
existing directory from another tool. Leave spec or record repairs to `specify`.

- If every requirement is blocked, still write the plan. Mark each task
  `Blocked` and lead the report with the open markers to resolve.
- If the full gate still fails after three rounds, save the work and record
  each remaining finding verbatim in `plan-critique.md` under a heading that
  identifies the failed check. Never bypass it.

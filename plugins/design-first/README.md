# Design First

Choose the document you need. You can interview someone about a workshop, turn
export notes into a specification or plan a change from a finished spec. Each
skill runs independently. The plugin stops before implementation.

| Output | Claude Code | Codex prompt |
|---|---|---|
| Brief and readiness verdict | `/design-first:grill-me <idea>` | `$design-first:grill-me <idea>` |
| Specification and decision record | `/design-first:specify <idea, notes or brief>` | `$design-first:specify <idea, notes or brief>` |
| Technical plan and tasks | `/design-first:to-plan <slug>` | `$design-first:to-plan <slug>` |

## Installation and invocation

Install the whole package so each skill can find its references, scripts and
agent roles. If you already have this marketplace, skip the marketplace add
step. For a local checkout, substitute its absolute path for the GitHub name.

In **Claude Code**, run these commands and choose an installation scope.

```text
/plugin marketplace add ms-ilya/imaslou-agent-kit
/plugin install design-first@imaslou-agent-kit
```

With a plugin-capable **Codex** CLI, run these commands in a terminal.

```sh
codex plugin marketplace add ms-ilya/imaslou-agent-kit
codex plugin add design-first@imaslou-agent-kit
```

Start a fresh session. All three skills require explicit invocation. In Codex,
look for `$grill-me`, `$specify` or `$to-plan` under Design First in the picker.
Use the full names in the table for typed and saved prompts. Both hosts use
the same arguments and flags.

The specification and planning helpers require Bash and Python 3. Host settings
control model selection and tool permissions. Independent review needs a fresh
agent context. The handoff reports any missing review or unresolved criticism.
See the bundled [runtime conventions](references/runtime.md) for host differences.

### Upgrade from Grill Me or Feature Spec

Refresh the marketplace and install `design-first`. In Claude Code, run
`/plugin marketplace update imaslou-agent-kit` and
`/plugin install design-first@imaslou-agent-kit`. For a Git marketplace in
Codex, run `codex plugin marketplace upgrade imaslou-agent-kit` and
`codex plugin add design-first@imaslou-agent-kit`. For a local checkout,
update the checkout before installing. Start a fresh session and update saved
prompts to use these skill names.

| Previous skill | Claude Code | Codex |
|---|---|---|
| `grill-me:grill-me` | `/design-first:grill-me` | `$design-first:grill-me` |
| `feature-spec:feature-spec` | `/design-first:specify` | `$design-first:specify` |
| `feature-spec:feature-spec-plan` | `/design-first:to-plan` | `$design-first:to-plan` |

## Interview an idea

```text
/design-first:grill-me We picked a workshop date and have two possible venues.
/design-first:grill-me --fast docs/notes/export.md
```

The default interview explores the premise, assumptions, failure cases and how
the answers interact. `--fast` (also `--light`) allows one round of up to four
questions. At either depth, the interview and specification workflows check the
evidence before asking or skipping questions. A self-contained brief can use
the user's own words. For consequential project claims, the skills look for
disconfirming cases, including callers outside the files you named. A confirmed private rename can
take zero questions. An overlooked public client changes the compatibility
decision.

The brief separates decisions and their sources, assumptions and their risks,
open questions and the answers you gave. It ends with a verdict and reasons.
Look in `docs/briefs/<YYYY-MM-DD>-<slug>.md` in a repository or in the working
directory otherwise. You can specify another path. Pass an unfinished brief
back to the interview to resume. The interview writes only the brief.

## Specify a feature

```text
/design-first:specify Owners can export reports as CSV. Deny other members access.
/design-first:specify docs/briefs/2026-12-08-export.md --scope reports
/design-first:specify export --resume
```

Start from notes, a brief, other documents or your own description.
`--scope <path>` confines repository grounding to that directory. The skill
checks relevant project instructions, callers and tests, then records decisions
and evidence in `tree.md`. A goal, exclusion or time limit in a brief needs
support from an actual decision. With an older brief, supply the original
material when the source is unclear.

Discovery happens within the request. The design record covers ten
[coverage categories](skills/specify/references/coverage-taxonomy.md) across
up to two rounds of five questions per session, subject to host limits. Each
round surfaces changes that bear on the decision. The skill reuses supported
choices, compares viable approaches when a decision remains
and records the reasons for the chosen strategy. It can add glossary entries
and propose architecture decisions for consequential trade-offs.

Use `--resume` for an interrupted run. For a published feature, give its slug
without the date and choose amend, restart or read-only. An amendment retains
decision history and stable requirement IDs. Each requirement has a source
and at least one acceptance scenario. For owner-only exports, for example,
the spec can show the denial a non-owner receives.

If a critical unknown needs outside evidence, the requested brief or spec stays
**provisional**. It names the question, affected scope and decisive check. A
failed migration trial can disprove an assumption. A successful one cannot
establish that the vendor guarantees stable identifiers for that migration. Supply that
evidence when continuing the brief or amending the spec.

## Plan from a specification

```text
/design-first:to-plan export
/design-first:to-plan --from-spec docs/specs/2026-12-08-export/spec.md
/design-first:to-plan export --extend
```

Use a unique slug or `--from-spec <path>` for a specific file. Keep the design
record beside the spec. The default destination is the feature's `plan/`
directory. `--out <dir>` selects another directory inside the spec root.

The planner follows the current implementation into the callers and tests that
depend on it. It records the existing contract, the required outcome, failure
cases and how to verify the change. A caller and a test can settle a routine
technical question. If a strict client would reject a proposed response, the
planner shows the consequence and asks whether the compatibility promise may
change. The specification workflow records and checks any approved revision
before planning the affected work. If the exchange or amendment cannot finish,
the last valid spec remains authoritative and independent planning can continue.

The same request produces the plan, milestones and task files. Each task
names prerequisites, affected locations and concrete checks. Its completion
conditions quote the scenarios or success criteria for the IDs it covers.
The plan explains any omitted requirements, work that only enables other tasks,
and the cost of reversing technical assumptions.

**Availability follows dependencies.** A missing guarantee can block an import
and its dependent reconciliation while leaving a help-text change available.
A fully blocked plan reports zero ready tasks. The handoff identifies which
tasks can start after applying review findings to the graph's availability,
as well as the spec revision, checks and any work needing revalidation.

**Updating an existing plan.** Use `--extend` to incorporate new requirements
or `--tasks-only` to refresh tasks against an existing plan. Replanning preserves
previous completion records, flags affected results for revalidation and leaves
unrelated task files intact. Clearing a blocker does not verify earlier work.

The regular coding agent makes code changes and records execution results.
Design First has no implementation command.

## Files and validation

The default layout follows the project's existing spec and ADR conventions.

```text
docs/briefs/<YYYY-MM-DD>-<slug>.md    standalone interview only
docs/specs/<YYYY-MM-DD>-<slug>/
    tree.md                           decisions, rationale, evidence and open questions
    spec.md                           published specification
    traceability.md                   requirements joined to their sources
    critique.md                       independent spec review, when available
    plan/                             created on a planning request
        plan.md                       technical contracts, milestones and task graph
        tasks/T01.md …                prerequisites, checks and task status
        plan-critique.md              independent plan review, when available
docs/specs/GLOSSARY.md
docs/adr/                             qualifying architecture decisions
```

The spec root can also be `specs/` or `.plans/`. Review packets live in an
ignored `.work/` directory. A second review adds a `.pass2.md` file. Projects
that number ADRs should check for concurrent branches choosing the same number.

Claude Code runs validation hooks on supported writes. Codex runs the checks
explicitly. Mid-write validation checks assertions already present. The full
checks at each phase also detect omissions.

| Helper in `scripts/` | What it checks or produces |
|---|---|
| `check-tree.sh` | Decision sources and wording, coverage, question IDs, deferrals and cited locations |
| `check-spec.sh` | Source tags, stable identifiers, acceptance scenarios and open questions |
| `make-packet.sh`, `make-plan-packet.sh` | Evidence and the applicable rubric for independent review |
| `check-critique.sh` | Quotes against the review packet, verdict and disposition of findings |
| `publish-spec.sh` | Final validation and publication of the checked draft, with `spec-diff.sh` for amendments and `make-traceability.sh` for source links |
| `make-progress.sh` | Derives the graph from tasks and open questions. `--check` reads only. `--replan` compares saved requirements and preserves earlier results. |
| `check-plan.sh` | Coverage, quotes by ID, prerequisites, blockers, paths and graph agreement. `--review-packet` checks the entire review copy and its saved inputs. Rebuild and review older packets before relying on them. |

A validator can confirm that a task quotes a requirement's scenario. The
reviewer assesses whether the proposed actions could deliver it. Only execution
and verification against the project can establish that it works.

## Credits

The interview and planning techniques draw on Matt Pocock’s `grilling`,
`domain-modeling` and `to-spec`, GitHub Spec Kit, OpenAI Codex plan mode,
GSD, EveryInc, Addy Osmani, Thariq’s “Know your unknowns”, Matt Wynne’s example
mapping, Gary Klein’s pre-mortem, lean startup practice, `structured-plan-mode`
and this kit’s `multi-agent-debate`. No external code is vendored.

## Licence

MIT, as in the rest of the kit.

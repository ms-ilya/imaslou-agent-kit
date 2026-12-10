---
name: grill-me
description: "Use when you want to test an idea or task in depth, including outside a repository. Saves a brief with a readiness verdict. Use --fast for at most one short round."
argument-hint: "[--fast] <what you have: the task, notes, file paths, links>"
disable-model-invocation: true
allowed-tools: Read, Glob, Grep, Agent, AskUserQuestion, Write, Edit, Bash(git log *)
---

# ABOUTME: Interviews the user about a task and saves a brief with a readiness verdict.

Use the [runtime conventions](../../references/runtime.md) when a tool, question format or
delegated investigation needs host-specific handling.
Use `$ARGUMENTS` for the task, notes, file paths and links. `--fast` (or
`--light`) selects the short interview. Stop at the brief. Do not design
a solution, write a spec or start the task.

## Interview rules

| ID | Rule |
|---|---|
| **R8** | Do not ask the user what a fact-finder could look up, or what their own input already answers. One such question costs the trust every other question depends on. |
| **R11** | State no number you cannot count. Token spend, context percentage and elapsed cost cannot be observed from inside a run, so reporting one is invention. |
| **R13** | Enforce the rules the project stated, never your own taste. A rule nobody wrote down is not a finding. |

## Interview the consequential gaps

Read the supplied material and applicable project instructions. Investigate when the answer
depends on current behavior. For a change to an interface, look beyond the named file for
exports, callers and tests. A local search cannot establish what external clients use. Cite
the opened evidence and its limits. A self-contained, nontechnical brief can rely on the
user's own words.

Distinguish a decision the user made, an observed fact, an assumption and an open question.
Check plausible counterexamples to consequential assumptions. When two promises interact,
follow one concrete case through both. Apply the
[discovery guidance](../../references/discovery.md) for conflicting promises, uncertain
scope, unavailable evidence or resuming a brief. Reuse earlier findings while their inputs
still apply. If new information overturns a decision, update the affected conclusions and
preserve the original answer as history.

At default depth, use the relevant [interview lenses](references/lenses.md) to expose
assumptions, failure cases and readiness blockers. In `--fast`, focus on the riskiest
assumption or conflict. Briefly explain the goal, consequential assumptions and what would
change if one were false. Mention a smaller viable option when there is one. Preserve
independent outcomes when a missing fact holds up only part of the task.

Ask only when plausible answers change the work, the user can decide, and existing evidence
cannot settle the issue. If a trial or another source is needed, record the decisive check.
Explain what each question changes and recommend an option when the evidence or trade-off
supports one. Ask for the observable consequence of a vague answer. Wait for actual replies
before treating a choice as settled.

Batch independent questions within the host's limits. In `--fast`, ask at most one round
of four questions. At default depth, stop as soon as the evidence supports a verdict,
including without asking anything. If another useful question remains after three rounds,
tell the user what remains and ask whether to continue. Honor a request to stop
immediately.

## Save the brief and give the verdict

Write only the brief. At default depth, save it after round one and update it
after each later round so the answers survive a closed session. Mark it in
progress until the verdict. In `--fast`, on a zero-question run or when
the user asks to stop before round one, write it once at the end.

Use `docs/briefs/<YYYY-MM-DD>-<slug>.md` inside a repository, the working
directory otherwise, or the user's chosen path. Ask before overwriting an
existing file unless the user already asked to update that brief.

```markdown
# Brief: <task>

<date> · <in depth | fast> · Verdict: <in progress | ready | ready with named assumptions | provisional | not ready: blocked on …>
<What supports the verdict and what still has to wait.>

## Summary
<Current conclusions only.>

## Goal and done-means
- <outcome> — <source>
- <agreed completion condition> — <source>

## User input
- U1 — <verbatim excerpt from the user's request>

## What we have
<Opened facts with path:line or source, and any inputs unavailable.>

## Decided
- <decision> — <why> — <source>

## Assumed
- <tentative proposal> — <basis> — <what breaks if it is wrong>

## Out of scope
- <agreed exclusion> — <source>

## Risks and spikes
- <risk> — <decisive check> — <result that would change the decision>

## Open questions
- Q7 — Critical: <unconfirmed fact and affected outcome> · Check: <source and decisive result>
- Q8 — <ordinary unanswered question> — <who can answer it>

## Q&A
### Round 1
1. **<question>** Recommended: <option and reason>. Answered: <verbatim user answer>
```

Cite each decision, goal, completion condition and exclusion at the point of
use. Use `U1`, `U2`, … for distinct excerpts of direct input, `R1.1` for answer
1 in round 1, or the actual document path and supporting section for an
external decision. Record only the excerpts needed to establish those choices.
Leave out `Recommended:` for facts such as dates and counts. Keep unanswered
questions separate. Never manufacture a round or an approval.

Before giving the verdict, check the saved brief's consequential claims against their
sources. Move unsupported conclusions to Assumed or Open questions, with their
consequences. Reuse the evidence already gathered and revisit only changed or conflicting
facts.

Assign each unanswered issue a stable Q number. If talking cannot resolve
a critical unknown, save the brief as **provisional**. Keep the decision it
affects open, name the evidence needed and what outcome would change course.
Preserve the other decisions. On resumption resolve only the IDs for which
the evidence now answers that check. Keep their source and disposition in
Decided and leave the other IDs unchanged.

Explain what the user can do now and which assumptions or unresolved issues
limit that verdict. A tentative preference need not hold up unrelated work.

Match the brief's length to the task. Leave out a section with nothing in it,
except "Out of scope" and "Open questions", which say "none" when that is true.

End in chat with the verdict, its basis and the path of the brief.

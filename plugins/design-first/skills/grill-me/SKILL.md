---
name: grill-me
description: "Use when you want to test an idea or task in depth, including outside a repository. Saves a brief with a readiness verdict. Use --fast for at most one short round."
argument-hint: "[--fast] <what you have: the task, notes, file paths, links>"
disable-model-invocation: true
allowed-tools: Read, Glob, Grep, Agent, AskUserQuestion, Write, Edit, Bash(git log *)
---

# ABOUTME: Interviews the user about a task and saves a brief with a readiness verdict.

Read [runtime conventions](../../references/runtime.md) before starting.
Use `$ARGUMENTS` for the task, notes, file paths and links. `--fast` (or
`--light`) selects the short interview. Stop at the brief. Do not design
a solution, write a spec or start the task.

## Interview rules

| ID | Rule |
|---|---|
| **R8** | Do not ask the user what a fact-finder could look up, or what their own input already answers. One such question costs the trust every other question depends on. |
| **R11** | State no number you cannot count. Token spend, context percentage and elapsed cost cannot be observed from inside a run, so reporting one is invention. |
| **R13** | Enforce the rules the project stated, never your own taste. A rule nobody wrote down is not a finding. |

## Depth

| | Default: in depth | `--fast` |
|---|---|---|
| Reading | everything provided, plus the code and docs the task touches | supplied material and targeted checks of consequential claims |
| Assumptions | the full list | only those that would change the work |
| Questions | rounds until the stop rule | one round, at most four, largest consequences first |
| Lenses | select relevant lenses, then check integration and readiness | premise, top risk, riskiest assumption, integration and readiness |
| Brief | saved after each round, or once at a zero-question finish | written once at the end |

Ask only the questions that matter, including zero when the evidence suffices.

## 1. Take in what you were given

Read the [shared discovery procedure](../../references/discovery.md) first.
Apply it before asking, shortening, resuming or ending the interview, including
in `--fast`. Read the supplied files, notes and links. Instruction
files already in context (`CLAUDE.md`, `AGENTS.md`, project rules) count as
answers: do not ask what they state, and say so when the task conflicts with one.

When a path does not exist or a link will not open, say so at the top of your
first message and carry on without it. If it is the whole subject, request it after
checking what the other evidence establishes. For an unfinished brief, revisit
its evidence and open questions before relying on earlier conclusions.

## 2. Look things up

Check claims about how things work before asking. Where relevant, inspect
the affected code, similar work and `git log` for earlier attempts. Delegate
only wide multi-file investigations. Open every cited `path:line` yourself
in this session, including lines reported by a worker. Record what you
searched, distinguish absence from missing access and leave unchecked claims
unknown.

Apply the shared coverage and counterexample checks now. Run the risk checks
in step 5 before deciding whether a round is needed. If the input contains
several unrelated requests, propose a split only if it changes the work.
Keep independent outcomes of the same request in the brief, including
when the user stops early. Identify which can proceed without a missing
answer. Independence alone never makes an outcome out of scope.

## 3. Assumptions first

Before any questions, open with the following.

- **Goal** — what the user wants and why now, in one sentence.
- **Premise check** — mention a smaller option or a reason to stop if you see one.
- **Assumptions** — include routine task choices, highest consequences first.
  State what changes if each is false. Cite an opened `path:line`, name an
  instruction file in context, quote the user or label it “a guess”.

Uncorrected assumptions remain assumptions. Leave interview mechanics
and the save location out of this list.

When there is a useful question, include round one in the same message.
Otherwise state what the evidence settled and proceed to the brief in step 7.
Hold dependent questions until their assumptions are confirmed.

## 4. Grill

Consider more questions than you ask. Keep only those passing all three tests.

1. Plausible answers lead to materially different work or a wrong guess
   would be expensive to undo.
2. The user can answer and available evidence cannot.
3. Conversation can settle it. If a trial is needed, record a spike with
   the cheapest decisive check.

Skip routine naming and style choices or details the work itself will settle.
For each question, explain what the answer changes. Recommend an option with
a reason grounded in evidence or a specific trade-off. Label general practice
as such. If there is no basis to recommend, say so. For facts only the user
knows, like a date or who decides, explain how each likely answer would be used.

For example, “Is this for an on-call engineer mid-incident or a new joiner?
I'd write for on-call because your notes say last Tuesday's outage prompted
it. That puts the runbook first.”

Group independent questions in one tool call. Claude Code's `AskUserQuestion`
allows up to four questions with 2–4 options each. Follow the runtime limits
in Codex. Put the recommended option first and label it `(Recommended)`.
Use supported free-text fields for open questions. If the round does not fit,
the tool is unavailable or the user prefers prose, ask one numbered message.
Wait for actual answers before dependent work.

Push back when an answer does not hold up:

- A vague answer ("fast", "simple", "should be fine") gets asked for the number
  or the observable result.
- When answers conflict, replay the whole case using the shared procedure.
  Ask which consequence governs only if the choice remains open. Update the
  affected conclusions after the reply.
- Challenge an unsupported assertion when a wrong assumption would change the
  outcome. A confirmed policy choice settles intent. A factual claim still
  needs evidence.

When you disagree, say so with the reason. Do not praise answers.

## 5. What they have not thought of

At default depth, before the first round or a zero-question finish, read
the [lens guidance and selection table](references/lenses.md) and the matching
lenses plus Integration check and Readiness blockers. Report findings with
a proposed default. Ask only when the tests in step 4 pass.

In `--fast`, skip the detailed lens file. Include the premise, top failure
and riskiest assumption in step 3. Still check how the answers fit together and
whether anything blocks readiness. Revisit affected risks after each reply.

## 6. Stop

Close when no useful question remains, the user stops, or the short round ends.
Keep unanswered items visible even when the answer seems predictable. After
three in-depth rounds, if another useful question remains, say what is open and
ask whether to continue. If answers do not converge, explain where the framing
or scope gets in the way.

## 7. Write the brief and give the verdict

Write only the brief. At default depth, save it after round one and update it
after each later round so the answers survive a closed session. Mark it in
progress until the final audit. In `--fast`, on a zero-question run or when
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

At both depths repeat the shared discovery check before the verdict. Trace
each claim back to the actual answer, input or opened evidence. Check that the
source supports the meaning as well as the wording. Move an unsupported claim
to Assumed with its consequence or to Open questions, or remove it. Preserve
earlier answers in the Q&A and mark any reversal in Decided with the reason
and current source. Remove obsolete conclusions from every active section.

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

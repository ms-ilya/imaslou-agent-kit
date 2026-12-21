# Design First rules

Edit the rule here, then copy its row verbatim to each applicable skill.
Run `bash scripts/design-first/test-checks.sh` from the repository root.
It checks each copy and requires every rule to appear in at least one skill.
Keep identifiers stable across transcripts, reviews and plans. Leave gaps
in the numbering intact.

## Which rules each skill carries

| Skill | Phases | Carries |
|---|---|---|
| `grill-me` | interview | R8, R11, R13, R22 |
| `specify` | 0–7 | R1, R2, R4, R6, R8–R17, R22 |
| `to-plan` | 8–11 | R11–R13, R17–R22 |

## The table

Each row states the rule and the failure it prevents.

| ID | Rule |
|---|---|
| **R1** | Write every decision and its rationale to `tree.md` before rendering the next round and before any other tool call: at intake for what the input already decided, then once per round. Whatever exists only in the conversation is gone after a compaction. |
| **R2** | Find facts before a round, never during one. A prompt that is open to the user cannot be held while an agent runs. |
| **R4** | Ask about one decision per question. Say what the answer changes. Recommend an option with a reason, or say why the evidence supports no preference. |
| **R6** | Report counted cost when the run ends: clarifying rounds and critic passes. Both can be counted from the files the run wrote. |
| **R8** | Use the supplied answers and available evidence before asking the user. Never ask for a fact you can verify. |
| **R9** | Ask at most 5 questions in a round and run at most 2 rounds in a session. What is still open after that ships as `[NEEDS CLARIFICATION]`: an interview that keeps growing means the input needs work, not that the run needs more rounds. |
| **R10** | Every requirement, success criterion, out-of-scope line and implementation constraint in the spec carries a source tag that resolves in `tree.md`. Leave unsupported claims out of binding statements. Record unresolved choices once under Open questions so they cannot be mistaken for decisions. |
| **R11** | Use only sourced numbers and verified counts. Do not estimate token use, context percentage or elapsed cost. |
| **R12** | The critic never blocks the deliverable. Two passes at most, then write, with the unresolved findings attached to the critique file. |
| **R13** | Apply the project’s stated rules. A style preference alone is not a defect. |
| **R14** | Write an ADR only for a decision that passes all three tests: hard to reverse, surprising without context, the result of a real trade-off. A long decision record is a worthless one. |
| **R15** | Never silently overwrite an existing spec. Offer amend, restart or read-only, and wait for the choice. |
| **R16** | Never silently skip a phase. When the clarifying phase or the strategy phase does not run, say so and say why. |
| **R17** | Write only inside the spec root (`docs/specs/` unless the project keeps one elsewhere), plus the ADR directory. Every other file in the repository is read-only to you. |
| **R18** | Cover every requirement and success criterion in the spec with at least one task, or list it under `## Not planned` with the reason it was left out. A plan that silently drops a requirement reads exactly like one that covers it. |
| **R19** | Tag every task with the requirements it covers. Work no requirement asked for is legal, and goes under `## Enabling work` with what it unblocks; it is never left untagged. |
| **R20** | Do not plan around an unresolved `[NEEDS CLARIFICATION]` as though it were settled. Carry every marker into the plan and mark the tasks it blocks, or a deferral becomes an assumption nobody noticed making. |
| **R21** | Follow the spec’s implementation constraints. Record additional design choices under `## Plan assumptions` with the cost of reversing each choice. |
| **R22** | Lead with the outcome. Cut repetition. Use one term per concept. Put conditions first. In English, aim for 20 words per instruction and 25 per description. Meaning, uncertainty, exact quotes and required formats take priority. |

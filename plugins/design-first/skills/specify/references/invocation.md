# Invocation — input, arguments and intake

Resolve arguments and question limits in Phase 0. For supplied documents,
use the intake and grading sections in Phase 1. After compaction, recover
the slug, round and next phase from `## Protocol` in `tree.md`. Reopen only
the sections needed to finish the current phase.

## Contents
- What the user can pass
- How much gets asked
- Intake: reading what the user passed
- Grading a document's claims

---

## What the user can pass

`$ARGUMENTS` is free text: an idea in words, any number of paths to documents, or
both. There are two flags, `--resume` and `--scope <path>`.

In order:

1. Extract the flags. A `--token` that is neither of the two belongs to the
   idea: "add a `--json` flag" is a sentence, not an option.
2. Every path in what remains that names an existing **document** — a brief,
   notes, an analysis, something written for a reader — is an input document.
   Say which ones you found, and which paths point at nothing: a document you
   could not open contributes no decision and no fact, and its contents are not
   guessed at. A path to source code is the thing being changed: read it for
   facts, not for decisions.
3. If what remains is a single word that matches an existing slug, treat it as
   one. Directories are date-prefixed, so resolve by glob `*-<slug>`: one match
   proceeds; several are listed for the user to pick; none falls through to 4.
   Amend reuses the matched directory and never re-dates it.
4. Otherwise the words are the feature idea. The slug is two to five words
   that name the feature, without paths or flags. With documents and no words,
   take it from the main document's file name, minus any date prefix. The
   directory is `<date>-<slug>`, and that full name is what `## Protocol`
   records.
5. Nothing at all and no `--resume` → list the existing slugs, ask for an idea or
   a document, and stop.
6. `--resume` continues an unfinished run: a `<specdir>` that holds a `tree.md`
   and no `spec.md`, or a `spec.draft.md` beside an older `spec.md`. With no
   slug, take the only unfinished run; when there are several, list them and ask.
   Re-read `tree.md`, re-anchor from `## Protocol`, and re-enter at `Next phase`.
   A `spec.draft.md` already there is the draft to continue from at Phase 6 or 7;
   run `check-spec.sh` on it before trusting it. Where the run is finished there
   is nothing to resume; fall through to the amend / restart / read-only choice.
7. `--scope <path>` confines grounding to one directory.

## How much gets asked

Often nothing. Phase 2 decides from the record, not from a setting: check coverage
and challenge material assumptions first. Ask only if an answer can change the
outcome and the remaining choice belongs to the user.

When something is open, a session runs at most two rounds of at most five
questions (R9). A session that amends an existing record gets two more, numbered
on from where the record stopped, which is what `Round: n of m` records.

A long document does not raise that ceiling. It lowers the number of questions
worth asking, because most of them are now answered by the document or checkable
by a fact-finder (R8).

## Intake: reading what the user passed

Start from the available material. For export notes, check format and access
against the request and current project. If a brief confirms CSV but leaves
access open, reuse CSV. Ask who may export only when the evidence still leaves
a consequential choice. Keep this in the same specification request.

Sort every statement that a requirement could depend on into one of three:

| It is | Then |
|---|---|
| **A decision the user made** | a `## Settled` entry tagged `(r0)`. The answer is the input's own wording, not a summary of it. Its `*Why:*` ends with the document's path as `## Reads` lists it and the section (`From docs/briefs/retry.md, "R1.1".`), or with "Stated in the request.", and it carries a `[P1]`–`[P3]` tag if the input ranks it |
| **A claim about the repository** | a line for a fact-finder to grade, then a `## Grounding facts` entry with its verdict |
| **An assumption, a guess or an open question** | a `## Frontier` entry. It is not settled because someone wrote it down |

Preserve open questions from a brief, including their stable Q numbers,
affected outcomes and decisive checks. Reserve those numbers at intake as
described in `tree-format.md`. A provisional verdict requires reviewing the
outstanding evidence before treating the affected scope as settled.

### Importing decisions

Follow **each** consequential claim back to the person who chose it. This
includes the goal, completion targets, exclusions, priorities and constraints.
A summary or a heading such as Decided supplies a lead. Read the underlying
answer in context, distinguish the recommendation from the reply and check for
reversals. Copy the user's actual words, including qualifications. Never turn
silence, a trial, or a proposed default into approval.

For a settled import list the opened source in `## Reads`. End the rationale
with `From <path>, "<key>". (r0)` using the exact path and one of these keys.

- `U1` identifies the excerpt under `## User input`.
- `R1.2` identifies answer 2 under `## Q&A` → `### Round 1`. Copy the
  `Answered:` text. For “yes”, a letter or a short label, put the proposal
  it confirms in the decision title and rationale. Use the original question
  and choices to resolve it. If the mapping is unclear, keep the decision open.
- For an external decision, cite its original file and exact `##` heading,
  e.g. `From docs/export-policy.md, "Decision". (r0)`. For an authoritative
  unsectioned note use `"Document"`. Verify authorship before relying on it.
  Use “Stated in the request.” only for what the current user directly supplied.

For older briefs, locate the actual numbered answer even if the summary lacks
a key, a verbatim `## Original request` or `## User request`, or an original
decision document. Cite that evidence. If it is missing, ambiguous or does
not support the claim, name the gap and keep that item on the frontier. For
example, a confirmed self-service goal does not settle a suggested two-second
limit or an unsupported exclusion of guests. Ask only about remaining choices
that affect the work. Reuse supported decisions without another question.

The validator checks that the cited excerpt exists separately from checking
document wording. You and the critic must still judge its meaning. Grade
claims about the project as facts. Carry risks and unresolved checks that
affect requirements into discovery. A user-selected implementation decision
becomes a constraint. Apply a ranked slice's priority to its user-visible
decisions. Leave ambiguous rankings open.

Four things not to do:

- **Do not paraphrase a document into `## Problem`.** One line, in the user's
  words, with a `## Reads` entry naming the document so drafting can open it.
- **Do not promote an assumption.** A spec built on a bet nobody confirmed reads
  exactly like one built on a decision.
- **Do not reword a decision.** The `(r0)` entry is what every requirement is
  later compared with. Copy the sentence that decides; trim around it if you
  must, and add nothing. A scope item that is only a noun phrase stays one, and
  the entry's title says it is a scope boundary. `check-tree.sh` compares each
  answer with the document its `*Why:*` names and fails one that is mostly not
  that document's words.
- **Do not re-ask what the input settled** (R8). Showing the user their own
  decision as a question is the fastest way to lose the round.

## Grading a document's claims

A document is a claim about the repository, and it was true when it was written.
Every fact in it is still true, no longer true, or was never checkable, and which
of the three cannot be known without looking.

| | Question from the run | Claim from a document |
|---|---|---|
| The fact-finder answers | what the run needs to know | **what the document says is so** |
| A `## Grounding facts` entry reads | `<fact> (fact-finder, r0, high)` | `<claim> — confirmed at path:line (fact-finder, r0, high)` |

Grade every claim checked, and record which:

| Verdict | Means | What it does to the run |
|---|---|---|
| **confirmed** | the document said it and the code agrees, cited at `path:line` | the claim can be built on. Confirmation is information; record it |
| **contradicted** | the code says otherwise | the most valuable result of the phase. It becomes a question, or a correction to `## Problem` |
| **unverifiable** | about intent, history or something outside the repository | not a fact. If a requirement would depend on it, it is a question |

A claim the repository refutes by absence — the file, the helper or the pipeline
it names is not there — is **contradicted**, and the fact says what was searched.
The other two verdicts are written the same way as a confirmation:
`<claim> — contradicted: <what the code does>, path:line` and
`<claim> — unverifiable: <why>`.

A fact-finder's report is a report. Before a contradiction reaches the user,
open the line it cites and read it: telling someone their document is wrong is
the one finding of this phase that has to be right. Every `path:line` that goes
into the record is opened again by `check-tree.sh`, which fails one that points
at no file or past the end of one.

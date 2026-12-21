# Drafting, critique and publishing — phases 5 to 7

Loaded at Phase 5. The input to everything below is `tree.md` and the files its
`## Reads` names: not the conversation, not `## History`.

Commands are written with `<plugin-root>`. `SKILL.md` gives its value.
For an approved planning amendment, [use the staging paths and publication
command](planning-amendment.md) throughout these phases.

---

## Phase 5 — DRAFT

Load `<plugin-root>/skills/specify/references/spec-template.md`. It
is instructions, not content to copy.

Write the draft to `<specdir>/spec.draft.md`. `spec.md` is never written by
hand: Phase 7 renames the draft, so the spec that ships is the file that was
checked and critiqued.

Draft from the active decisions and their sources. Reopen any source whose support is
unclear or has changed. Apply each
answer to every affected requirement, exclusion and scenario. For an amendment
retain superseded decisions and reasons in the record's history. Update the
same behavior under its existing ID and leave unrelated IDs untouched.
Recheck the record after changes and before publication. When a saved source
is unavailable or no longer supports the claim, reopen that gap before using it.

- **Tag every statement that decides something.** Each requirement, criterion,
  out-of-scope line and implementation constraint names the record entry it came
  from. A statement with no entry behind it is omitted and its unanswered choice deferred (R10). A
  scenario is keyed by its requirement and takes that requirement's sources.
- **Check both directions.** Trace each claim to its source. Then check each
  settled outcome against the draft, including the scenarios. Preserve actors,
  permissions, negation, limits, units, exceptions and uncertainty. If a number,
  condition or case is missing, leave the choice open.
- **The opening paragraph and the stories summarise.** They carry no tag, so
  they say nothing the tagged statements do not.
- **One marker per deferred question.** Each `## Deferred` entry becomes one
  marker under `## Open questions`. Follow the spec template's `Affects:`
  convention. Check affected IDs against the dependency in the record. If
  any critical gap remains, label the opening **Provisional** and keep its
  scope and decisive check through review, publication and the final report.
  Publication preserves the uncertainty. It never authorizes implementation.
- **A decision about how is a constraint.** What the user fixed about a library
  or where the code lives goes under `## Implementation constraints` with its
  tag. Nothing else in the spec names a type, a library or a function.
- **Priorities come from the record's `[P1]`/`[P2]`/`[P3]` tags.** When the
  record ranks nothing, the stories carry no priority; the ranking is the open
  question the record already defers. Assigning one here would be a decision the
  user never made.
- **`## Clarifications` is copied.** One line per `## Settled` entry: its id,
  round, title and answer as the record has them, without the priority tag.
- **Identifiers never move.** They are assigned in draft order. A withdrawn
  requirement stays in place as `(withdrawn)`; a split becomes `007a`/`007b`.
- **A justified principle deviation gets a row** under `## Principle
  deviations`, quoting the rule verbatim. No row means no deviation.

Then fix until clean:

```
bash "<plugin-root>/scripts/check-spec.sh" <specdir>/spec.draft.md --tree <specdir>/tree.md
```

The script resolves every source tag against the record: `Settled Q7` has to be
a question the record settled, `Grounding fact 3` an item that exists. It also
fails a statement with no identifier, a section the template does not define, an
untagged scope line or constraint, and a deferred question the draft does not
carry.

On an amendment add `--prev <specdir>/spec.md`. Text changed under an existing
identifier fails; re-run with `--allow-reword` once you have confirmed the
rewording is deliberate. A statement that moved to another identifier fails
either way.

## Phase 6 — CRITIQUE

Use `design-first:spec-critic` in Claude Code. In Codex give the body of
`<plugin-root>/agents/spec-critic.md` to a fresh independent worker per the runtime
conventions. One critic runs all three lenses on the generated packet.

```
bash "<plugin-root>/scripts/make-packet.sh" <specdir>/spec.draft.md --tree <specdir>/tree.md --out <specdir>/.work/critic-packet.md
```

Dispatch the critic with one line: the absolute path of the packet, and that the
packet is the whole of what it judges. Do not paste the packet into the prompt
and do not assemble one by hand. The script carries every part a lens needs, and
a part lost on the way is a check the critic cannot run. `.work/` holds working
state and ignores itself in version control; leave it where it is.

Save the critic's reply verbatim as `<specdir>/critique.md`, then validate it:

```
bash "<plugin-root>/scripts/check-critique.sh" <specdir>/critique.md --single --packet <specdir>/.work/critic-packet.md
```

The script checks the reply format, the checks behind a clean verdict and
each finding's `QUOTE` against the packet. It normalizes whitespace and
checks elided fragments separately. Before editing, verify the cited passage
supports the finding, including literal text and conditions.

On failure, send the errors to the same critic once with `SendMessage`.
Save the corrected reply over the first. If it fails again, continue without
acting on unsupported findings. Report which findings you left open.

**Blocking findings:** fix them in the draft, re-run `check-spec.sh`, then run
the critic once more on a packet that carries the first pass:

```
bash "<plugin-root>/scripts/make-packet.sh" <specdir>/spec.draft.md --tree <specdir>/tree.md --pass1 <specdir>/critique.md --out <specdir>/.work/critic-packet.md
```

Save that reply as `<specdir>/critique.pass2.md` and reconcile the two:

```
bash "<plugin-root>/scripts/check-critique.sh" <specdir>/critique.md <specdir>/critique.pass2.md --packet <specdir>/.work/critic-packet.md
```

It asserts the second pass says what became of every blocking finding the first
raised, and prints the ids that are still open. Then go on, whatever the verdict
(R12). The two files are the critique: what is unresolved stays in them and goes
in the report.

Advisory findings are yours to weigh. Apply one when it corrects the draft
against the record. Leave one that asks for something the record does not hold:
that is a question for the user, not an edit. The report lists the ones left.

A critic that returns nothing, or nothing in the shape after one retry, does not
stop the run. Publish without a critique and say so.

## Phase 7 — PUBLISH AND REPORT

```
bash "<plugin-root>/scripts/publish-spec.sh" <specdir>
```

The publisher checks the draft again and prepares `traceability.md` before
replacing the saved spec. Each row links a requirement to the decision,
reasoning and round behind it. The report also lists uncited decisions.
Read back both files and verify the affected links against the active record.

- On an amendment it compares against the existing `spec.md` and prints what
  changed before replacing it. Pass `--allow-reword` on the same condition as in
  Phase 5.
- After a restart the user chose, pass `--fresh`, so the old spec is replaced
  without being compared.
- When it refuses, fix what it names in the draft and run it again. After three
  attempts stop: leave the draft where it is and report the findings as printed.

Then set every ADR this run proposed to `Status: Accepted`.

Report the publication result and paths first. Identify provisional outcomes
and the evidence needed to settle them. Omit a recap of the spec.

- Show the coverage table with deferral counts. List each deferred item once.
- Name skipped phases and reasons, ADRs written, glossary terms and uncited decisions.
- Give the critic's verdict, confidence, unresolved blocking IDs and unapplied
  advice. Disclose missing review.
- Count clarifying rounds from `Round` and critic passes from the files (R6, R11).

If the user wants a one-page summary for an issue, write it inline from the
spec.

If the project keeps a `memory-bank/`, say in one line that this spec is ready
to document once the feature ships, and name `/update-memory-bank`. A suggestion,
never a call.

Stop after the specification report. You may name the optional next command
with the actual slug, `/design-first:to-plan <slug>` in Claude Code or
`$design-first:to-plan <slug>` in Codex. Do not run it or create tasks.

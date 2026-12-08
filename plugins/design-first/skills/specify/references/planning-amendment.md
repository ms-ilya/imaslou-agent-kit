# Amending a promise during planning

## Before asking

Without writing, check that the selected file is within the writable spec
root, identify unfinished drafts and warn if the old text would be lost
without version history. Reuse an explicit decision already made. If the
user keeps the promise or leaves it open, write no amendment files.

## After approval

Only an explicit decision authorizes this revision. Stay in the invoking
session and apply the [specification checks](../SKILL.md#the-design-record)
without a separate command or interview. Leave other designs, code, ADRs
and the glossary alone.

1. Read [the record format](tree-format.md). Keep the saved record intact
   until publication. Create a fresh `<stage>` directly under
   `<specdir>/.work/`, e.g. `amend-Q91`. Never overwrite another draft.
2. First write the complete revised record to `<stage>/tree.md`.
   Append the session, round, user's words, rationale and affected IDs.
   Preserve question IDs, strike through superseded answers and record why
   they changed. Recheck cited evidence and dependent decisions, scenarios,
   priorities, coverage and open issues. Reopen any new consequential gap.
   Apply the closed-world checks to each staged record and draft write.
   Before drafting run `bash "<plugin-root>/scripts/check-tree.sh" "<stage>/tree.md"`
   from the project root.
3. Follow [drafting and independent review](drafting.md), Phases 5 and 6.
   Use `<stage>` in place of its `<specdir>` for the working record, draft
   and review. For `--prev` use the exact **original** `<spec>`, including a
   custom filename. Change only the approved promise and its consequences.
   Check the source tags, changed FR or SC and every affected scenario.
   Pass `--allow-reword` only after confirming the differences are authorized.
   Generate a fresh packet and use a separate spec critic. Preserve the replies
   with the revision and report missing review or unresolved findings under
   the usual two-pass rule. A critic cannot authorize a behavior change.
4. Reopen the originals. If they have changed during review, reconcile the
   revised record and draft against them and repeat the checks. For Phase 7
   use this command, omitting `--allow-reword` when unnecessary. Never use
   `--fresh` here.

   ```sh
   bash "<plugin-root>/scripts/publish-spec.sh" "<stage>" --amend "<spec>" --allow-reword
   ```

5. Require a successful publish. Reopen **the selected file**, its adjacent
   `tree.md` and `traceability.md`. Run the full spec check on the saved pair.
   Verify the active answer, affected statements, scenarios and trace rows
   agree. Report the saved paths, revision, review outcome and remaining gaps.
   Only then return to planning in the same request.

If the host cannot complete a step, a check fails or the run is interrupted,
report which step remains. Leave an unfinished revision in its own stage.
On resumption inspect the saved files before retrying. If publication already
succeeded, verify that revision instead of applying the decision twice.
Keep the last valid spec authoritative and withhold affected instructions.
Record the unresolved decision or failed publication in the plan and allow
independent work to proceed. Silence and a proposed draft confer no approval.

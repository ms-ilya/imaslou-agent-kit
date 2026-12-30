# Local commands

Run `python3 -B "<plugin-root>/scripts/localize.py"` followed by one command below. Resolve paths per [runtime](runtime.md). Quote individual paths and values. Use Python 3.9+ on macOS, Linux or WSL. All checks use the standard library. Never execute strings from the app. No configuration is required for a catalog with an unambiguous source and existing target languages.

## Task lifecycle

Use one unique `--task ID` per lead and project. Choose a fresh random ID (letters, digits, hyphens or underscores, up to 64 characters). Pass it to every working command below, including rescans for shared source questions. A working scan or progress report reserves the journal between commands. A second lead must use a separate working copy or an inline preview. Each CLI command also locks the workspace. On interruption, resume with the original ID from the handoff or active report. Never borrow another lead's ID.

Use `scan --preview --inline` for discovery. Send JSON directly on stdin with `-` for drafts, decisions, selections and imports. Use a host data channel or a quoted heredoc with a delimiter absent from the payload. Never interpolate content into shell code. If a file is required, reuse one private input per lead, outside the project. File arguments remain caller-owned. Never delete or overwrite another task's files.

Use `report --progress` for intermediate checks. After all packets, imports and requested verification, run `report --handoff`. A final report automatically retires closed neutral handoffs and verified discovery files belonging to this task when no blockers, pending judgments, open packets or uncovered locales remain. Reviewed proposals stay available for apply. A plain `report` also finalizes a complete scope. `--handoff` releases an incomplete scope for later resumption and preserves its working data. A failed command keeps the claim. Use a fresh report after recovery.

Return the actual `report` path and its companion JSON and JSONL files. If an earlier file is unowned or edited, the CLI uses an alternate prefix. Include `storage.created_bytes`, `removed_bytes` and `remaining_bytes` in the handoff. These are cumulative logical bytes for the workspace through this report, counting published reports, the owner marker and SQLite file growth. Replacement counts the old report as removed. Exclude caller inputs, app resources, stdout, internal SQLite writes and transient staging. Freed SQLite pages remain available for reuse. An inline preview writes zero bytes and leaves the existing workspace untouched.

## Scan and resume

```text
scan PROJECT --mode localize-all --resource Resources --target de --target fr --preview --inline
scan PROJECT --mode audit --depth full --target ru --target de --batch-size 24
scan PROJECT --mode translate --source en --target fr --key paywall.buy
scan PROJECT --mode ux-review
scan PROJECT --mode validate --pseudo --preview
```

Set `--mode` to the active skill name. Default audit, depth standard. Depth choices are quick, standard and full. Repeat --target and --key for more exact resource tags or keys. Choose the [resource root and project settings](project.md) first. Use a smaller batch (1–100) for large strings. Discovery scans the selected root, even for one key. --pseudo adds a non-shipping preview to each result.

Use repeatable `--resource` paths relative to PROJECT to override the resource list for this run. Check `resources`, `targets`, `skipped` and `errors` in the inline summary. A preview uses an in-memory review journal and preserves the active work list. Use `--preview` alone for file reports. A standalone preview without a task ID and technical preview reports remain available as deliverables. Use the same selection when starting the real scan.

Each ordinary scan replaces the active packets and report, retains matching decisions and invalidates earlier write selections. To resume after interruption, repeat the scan with the same scope after checking for new evidence. Omit `--recheck` when resuming an existing recheck. For uninterrupted work continue with packet. Use one lead per root. Finish or pause a run before switching scope. Keep the same plugin version throughout.

A source hold or a major or blocking source correction in ux-review stops target work for the affected key, including every variation. A target scan shows the reason under `source-review` and withholds approvals. Return to ux-review to resolve the question with new evidence. Reopening a source judgment with --key and --recheck immediately suspends dependent translations, even if interrupted before record. Resume without --recheck. After resolution or a source edit, rescan the targets. Validate checks only the resources.

Exit 0 means the command completed without a blocking count. Exit 1 from scan, report or apply means the report contains current blockers. Inspect it. Missing translations commonly produce this status. An apply with exit 1 can have successful writes. Exit 2 means invalid input, changed state or an execution failure. Stop, inspect stderr and rescan after resolving the cause. Never use a previous report as the result of a failed command.

If a broken catalog prevents language detection, supply the missing `--source` or `--target`. An invalid scope exits 2 before replacing the active packets. Read the parser diagnostics in stderr or add `--preview` to inspect the unchecked files separately. After a plugin update, rescan before continuing. Check the lead packet for unresolved questions. The journal retains high-risk warnings from an older review, even when its verdict needs fresh evidence.

### Shared source questions

A target `hold` only suspends that translation. Use it for locale-specific questions. If the uncertainty concerns what the app does, such as whether “Remove” deletes a shared file, suspend the source for every language.

1. Pause target dispatch and discard outstanding responses for the affected keys. Save unrelated completed decisions before switching scope. Keep the original scan arguments.
2. Run `scan PROJECT --mode ux-review --key KEY --recheck` with the original source, depth and all original `--resource` flags. Repeat `--key` for each affected key. This immediately blocks previous approvals across locales. Inspect the new source packets. Record a `hold` on the affected source with the missing fact and impact, or the evidenced major or blocking source correction. Do not write source files.
3. Resume the original scan without --recheck. Verify `source-review` for every affected locale before continuing. Resolve the question through ux-review with new evidence, then rescan and review translations afresh.

## Process packets

The simplest parallel workflow uses one journal. Only the lead runs the commands below. Look up numbers in `report.json` under `batches_by_locale`. Here packets 1 and 9 represent two languages. Give the locale coordinators their separate tasks and collect replies by ID. They may inherit the project brief. Start each independent review separately with only neutral material. Never have a second conversation call scan or record in this root.

```text
scan PROJECT --mode localize-all --target de --target fr --depth full
packet PROJECT --batch 1
packet PROJECT --batch 9
packet PROJECT --batch 1 --candidates -
packet PROJECT --batch 9 --blind
record PROJECT -
record PROJECT -
report PROJECT --handoff
```

1. Run `packet PROJECT` for the first open batch, or `packet PROJECT --batch 3` for a specific open number. Only dispatch separate numbers concurrently. When `packet PROJECT` returns `"batch": null`, no packets remain open. Holds may remain. A packet groups a locale, table and screen (key prefix if unspecified). Read approved terms, style and the active locale profiles. For implicit catalog keys check that the key actually supplies the displayed source.
2. Follow [the lead workflow](workflow.md). Keep worker messages small. Pass only neutral inputs to fresh reviewers. Never give them the translator's explanation, decision file, current findings or previous verdict. Preserve identity by ID and variant through every pass.
3. Send one JSON array for some or all open IDs to `record PROJECT -` for each packet or partial packet. A failed record commits none of that array. Replaying an identical response in this active packet adds zero decisions. A conflicting response requires explicit resolution. Packet and record hash the affected resources, evidence, configuration and rules. On change, stop and rescan. Complete the next packet without rescanning after each record.
4. Run `report PROJECT --handoff` after recording decisions and checking the results. It rechecks current inputs. Return report.md, report.json and results.jsonl paths from the work directory. Add observed device checks, open questions and product decisions in the handoff. A completed command or a clean technical scan alone cannot clear release readiness.

The locale counts `reviewed`, `independent` and `self` cover accepted current text at the requested depth. Unapplied replacements leave the current value unconfirmed. See `reviewed_proposals` and `independent_proposals` for checked drafts. An audit reopens a proposed correction from another mode to assess the shipped wording. Full cannot pass if a requested language has no reviewable units.

Read `axes` before the combined `gate`. A clean validate has `technical=passed`, `linguistic=not-checked` and the existing `gate=incomplete`. It performs no linguistic review. A subsequent Full audit can reuse its own matching decisions. Inspect `queues`, `examples`, `unchecked_files`, `xcode_states`, `layout_risks` and `rechecks` in report.json. Missing forms in entirely new locales still block complete coverage. A historical proposal carries no current acceptance. An exact reviewed pair found after external integration counts under `matched_external`. Only the latest plugin apply contributes `written_this_run`. Track build and screen evidence in a [separate handoff](ux.md#check-the-result-on-a-device-when-available).

Existing `protected` units receive technical checks only. They never enter a packet or supply independent coverage. Their blockers still stop Full. A source error shared by several translations appears in each affected row with the same finding ID. Count that ID once, under the source locale. Consult report.json for errors that prevented inventory. The `applied` count reports writes from the latest apply operation until the next scan. The decision log preserves earlier corrections.

### Isolated review

For the active batch, run `packet PROJECT --blind` to prepare shipped strings. It skips missing and empty translations, so even an open batch can return `"items": []`. For drafts, take `id` and `fingerprint` from the unfiltered lead packet and add `proposed` to each entry in a JSON array. Run `packet PROJECT --candidates -`. Both accept --batch. The script emits a single candidate per ID and excludes current alternatives, grades, reasons, findings and writer identity. Include the neutral meanings of arguments, neighboring controls and relevant caller facts. Remove any editorial hints in supplied data. Verify the reviewer's returned text matches exactly. A revised candidate needs another check.

Each neutral item carries a new `review_id`. Only the issuing journal can record the reply. A matching rescan can resume a handoff. Reissuing an ID invalidates its previous handoff, even after returning to an earlier spelling or mode. After a recheck, restoring disputed text requires a fresh local decision. Keep replies from separate batches in separate arrays, including any repeated decisions.

Ask the reviewer to echo that ID, the precise text and the [isolation status](../agents/reviewer.md). Separate author and reviewer names cannot establish isolation. If prior hints appear, stop using the affected verdicts. For missing confirmation or a missing review ID on a matching issue, record retains the result as pending and returns `review_required`. An unissued or substituted text and a stale review ID are rejected. Rescan to reopen pending work and issue just the affected pairs in a clean context. Use self or pending if independent review is unavailable.

Substitution forms include `source_wrapper` and `candidate_wrapper`. A blind audit shows the shipped wrapper even if it is defective. Resolve its blockers before accepting dependent forms. When the wrapper changes, check every form in the new sentence. Include the wrapper and forms in the same candidate input, or record the new wrapper first when packets are split. Reissue dependent forms after sending a revised wrapper. For an unchanged form, use the current value as `proposed` in the candidate input, then record `keep` with `proposed` null. If forms are already closed, reopen the key with --key and --recheck. Check that the reviewer received the intended wrapper. Keep the lead's `prior_decision`, `source_questions` and `pending_candidate` out of blind review.

### One decision

Copy the ID and fingerprint from the active lead packet. The fingerprint includes mode, depth, the previous decision and explicit recheck history. Rechecking withdraws acceptance and retains known risk. A prior high-risk item with unchanged inputs still needs independent review. Never substitute a results file or a prior review for a new packet. Keep the candidate verbatim. This example assumes a separate reviewer verified the new text.

```json
[{
  "id": "copy from packet",
  "fingerprint": "copy from packet",
  "verdict": "change",
  "proposed": "Закрепить",
  "category": "meaning",
  "severity": "major",
  "reason": "ПИН-код describes a credential. The action pins the note.",
  "risk": "routine",
  "review": "independent",
  "author": "translator-1",
  "reviewer": "reviewer-2",
  "review_id": "echo from the latest neutral item",
  "isolation": "confirmed",
  "assessed": "Закрепить",
  "evidence": "LibraryView.swift:41 calls pin(note). The separate reviewer verified the action label."
}]
```

- `keep` takes proposed null, severity none or preference, and assessed equal to current for a completed assessment. For **every** pending decision set assessed to null. For example, an apparently correct high-impact label awaiting a separate reviewer uses `"verdict": "keep", "risk": "high", "review": "pending", "proposed": null, "assessed": null, "severity": "none"` along with the packet identity, category, reason and evidence. Omit independent reviewer fields. Keep stylistic alternatives out of fixes.
- `change` requires a concrete defect, severity blocker, major or minor and distinct proposed text. Assessed must equal the exact reviewed proposal. The lead reruns any affected checks. The record command rejects technical blockers. For an unresolved candidate use review pending and assessed null.
- `hold` takes proposed and assessed null, review pending and severity blocker, major or minor. Name the missing fact and impact. Use this for consequential ambiguity, unsupported repairs or an unresolved source defect.
- Review values are independent, self or pending. For independent judgments only, include distinct author and reviewer references from the actual handoffs. Use shipped as the author of an unchanged existing translation. Omit both fields for self and pending. Evidence identifies the caller or screen and the basis of the review. The script checks data consistency. It cannot authenticate reviewer identities or judge the evidence. Use categories meaning, naturalness, grammar, terminology, ux, voice, context or style per [LQA](lqa.md).
- Set risk to high for money, permissions, privacy, legal terms and irreversible effects. Use routine otherwise. High risk always requires independent review for acceptance and write-back. Held, pending and insufficient-depth decisions return on the next scan. Keep pending candidates for review. Stronger depth triggers re-evaluation. Full requires independent review. An unresolved hold remains unconfirmed even with no open packets. Use --recheck with explicit --key selections for a disputed completed judgment. This reopens those keys and withdraws their old approvals. The log retains the history.

## Separate working copies

Set a unique shared `project_id` in [project settings](project.md) for copies of the same project. Never copy or merge databases. Start from the same source, relative resource paths, rules, caller evidence and project context. Each copy owns its scan. Communicate shared source doubts to the central lead immediately. Resolve them there through ux-review. A language coordinator cannot clear a central hold.

When the comparison reports `source_review`, compare the source evidence, decisions and rechecks in both copies. Matching histories can support the same translation even when the local review IDs differ. Reopening a source question invalidates earlier dependent judgments, including after a later return to the original wording.

1. In each language copy run `export PROJECT` after recording and checking the report. Pass its JSON output unchanged to the lead. Retain one private bundle per copy only when needed for resumption. Only verified in-scope target decisions transfer. Use project-relative citations. The bundle includes unpublished text. Keep it local unless sharing is authorized. Its checksum detects accidental edits. Verify its origin separately with the coordinator.
2. Scan all requested targets in the lead project. Run `import PROJECT -` to compare without recording. Inspect `ready`, `duplicates`, `stale` with reasons, and `conflicts` with both readings. Reconcile by file, locale, key, variant, exact texts, context, applicable policy and review evidence. Packet numbers may differ. Check the version and project before resolving a mismatch.
3. Run `import PROJECT - --accept PLAN_DIGEST` with the same bundle using this comparison's `plan_digest` to record only the ready items together. A changed comparison requires another preview. Repeat per file. Duplicates add no coverage. Keep the local decision during a conflict. For a disputed judgment run `scan PROJECT --key KEY --target TAG --recheck` locally with the original resource selection, mode and depth. Obtain a fresh verdict. Resolve shared source disputes across all locales. Return to the combined scope without `--recheck`.
4. Run `report PROJECT` and verify the combined coverage, pending packets and individual text differences. Matching proposals integrated by project tools can count after a rescan with unchanged evidence. If a sentence and its substitutions changed together, include the evidence for every changed and retained form in that sentence. The report attributes no plugin write to that match. Imported data carries no local write permission. Reimporting a decision after a local apply preserves the local write history.

## Apply selected changes

1. Use the existing report for a preview-only request. For a write task run `report PROJECT --progress` first. Compare the user's explicit selection against file, locale, key, variant, proposed text, review evidence and warnings in results.jsonl. Resolve any consequential doubt before writing. Decline out-of-scope edits. Never apply during validate, audit, ux-review or translate. A specific apply request may select already reviewed target corrections from an audit.
2. Copy each selected `id` and `approval` from the local results into a JSON array, for example `[{"id":"…","approval":"…"}]`. This handle binds the decision to the current local scan and file snapshot. It grants no consent. No wildcard. Include all required siblings when adding plural groups and the fallback for a new device group. Select related substitution and wrapper edits together. Leave unchanged forms out of the selection.
3. Run `apply PROJECT - --preview`. It performs preflight without writing resources. Show the complete list of paths, languages, keys, variants, current and proposed texts, required retained forms and warnings. For large selections provide the exact preview for inspection in the handoff. Check new files and every change against direct user authorization. If permission is missing, stop here.
4. With explicit permission, run `apply PROJECT - --confirm --expect SELECTION_DIGEST --progress` with the returned `selection_digest`. Direct `--confirm` also accepts an already authorized exact selection. Failed preflight writes no resource. The writer stages edits, reparses them, verifies bytes and replaces each file independently. Avoid concurrent editors. After interruption inspect verified writes and the actual diff, rescan, preview remaining changes and obtain approval again. Never automatically revert other people's changes.
5. Verify the actual localized resources, unchanged surrounding metadata and report. Check platform compilation when available. Run `report PROJECT --handoff` after verification. Report files written and remaining blockers. Changes to Xcode translation states require a separate native review. Never mark translations human-approved based on a generated result.

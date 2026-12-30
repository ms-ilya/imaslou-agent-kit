# Local commands

Run `python3 -B "<plugin-root>/scripts/localize.py"` followed by one command below. Resolve paths per [runtime](runtime.md). Quote individual paths and values. Use Python 3.9+ on macOS, Linux or WSL. All checks use the standard library. Never execute strings from the app. No configuration is required for a catalog with an unambiguous source and existing target languages.

## Scan and resume

```text
scan PROJECT --mode audit --depth full --target ru --target de --batch-size 24
scan PROJECT --mode translate --source en --target fr --key paywall.buy
scan PROJECT --mode ux-review
scan PROJECT --mode validate --pseudo
```

Set `--mode` to the active skill name. Default audit, depth standard. Depth choices are quick, standard and full. Repeat --target and --key for more exact resource tags or keys. Choose the [resource root and project settings](project.md) first. Use a smaller batch (1–100) for large strings. Discovery scans the selected root, even for one key. --pseudo adds a non-shipping preview to each result.

Each scan replaces the current packet list and report. It retains matching decisions. To resume, repeat the scan with the same scope after checking for new evidence. For an uninterrupted run just continue with packet. Use one lead per root. Finish a run before switching scope. Do not mix versions of the plugin during a run.

A source hold or a major or blocking source correction in ux-review stops target work for the affected key, including every variation. A target scan shows the reason under `source-review` and withholds approvals. Return to ux-review to resolve the question with new evidence. Reopening a source judgment with --key and --recheck immediately suspends dependent translations, even if interrupted before record. Resume without --recheck. After resolution or a source edit, rescan the targets. Validate checks only the resources.

Exit 0 means the command completed without a blocking count. Exit 1 from scan, report or apply means the report contains current blockers. Inspect it. Missing translations commonly produce this status. An apply with exit 1 can have successful writes. Exit 2 means invalid input, changed state or an execution failure. Stop, inspect stderr and rescan after resolving the cause. Never use a previous report as the result of a failed command.

### Shared source questions

A target `hold` only suspends that translation. Use it for locale-specific questions. If the uncertainty concerns what the app does, such as whether “Remove” deletes a shared file, suspend the source for every language.

1. Pause target dispatch and discard outstanding responses for the affected keys. Save unrelated completed decisions before switching scope. Keep the original scan arguments.
2. Run `scan PROJECT --mode ux-review --key KEY --recheck` with the same source and depth. Repeat --key for each affected key. This immediately blocks previous approvals across locales. Inspect the new source packets. Record a `hold` on the affected source with the missing fact and impact, or the evidenced major or blocking source correction. Do not write source files.
3. Resume the original scan without --recheck. Verify `source-review` for every affected locale before continuing. Resolve the question through ux-review with new evidence, then rescan and review translations afresh.

## Process packets

1. Run `packet PROJECT` for the first open batch, or `packet PROJECT --batch 3` for a specific open number. Only dispatch separate numbers concurrently. An empty items list means there are no open packets in this scan. Holds may remain. A packet groups a locale, table and screen (key prefix if unspecified). Read approved terms, style and the active locale profiles. For implicit catalog keys check that the key actually supplies the displayed source.
2. Follow [the lead workflow](workflow.md). Keep worker messages small. Pass only neutral inputs to fresh reviewers. Never give them the translator's explanation, decision file, current findings or previous verdict. Preserve identity by ID and variant through every pass.
3. Save one JSON array with results for some or all open IDs in that packet as a unique input file under PROJECT/.mobile-localization/. Only the lead writes files. Use `record PROJECT FILE` for each packet or partial packet. A failed record commits none of that array. Complete the next packet without rescanning after each record.
4. Run `report PROJECT` after recording decisions and before handoff. It rechecks current inputs. Return report.md, report.json and results.jsonl paths from the work directory. Add observed device checks, open questions and product decisions in the handoff. A completed command or a clean technical scan alone cannot clear release readiness.

The locale counts `reviewed`, `independent` and `self` cover accepted current text at the requested depth. Unapplied replacements leave the current value unconfirmed. See `reviewed_proposals` and `independent_proposals` for checked drafts. An audit reopens a proposed correction from another mode to assess the shipped wording. Full cannot pass if a requested language has no reviewable units.

Existing `protected` units receive technical checks only. They never enter a packet or supply independent coverage. Their blockers still stop Full. A source error shared by several translations appears in each affected row with the same finding ID. Count that ID once, under the source locale. Consult report.json for errors that prevented inventory. The `applied` count reports writes from the latest apply operation until the next scan. The decision log preserves earlier corrections.

### Isolated review

For the active batch, run `packet PROJECT --blind` to prepare shipped strings. It skips missing and empty translations. For drafts, save an array with id, fingerprint and proposed from that packet. Run `packet PROJECT --candidates FILE`. Both accept --batch. The script emits a single candidate per ID and excludes current alternatives, grades, reasons, findings and writer identity. Include the neutral meanings of arguments, neighboring controls and relevant caller facts. Remove any editorial hints in supplied data. Verify the reviewer's returned text matches exactly. A revised candidate needs another check.

Substitution forms include `source_wrapper` and, when available, `candidate_wrapper`. When the wrapper changes, check every form in the new sentence. Include the wrapper and forms in the same candidate input, or record the new wrapper first when packets are split. For an unchanged form, use the current value as `proposed` in the candidate input, then record `keep` with `proposed` null. If forms are already closed, reopen the key with --key and --recheck. Check that the reviewer received the intended wrapper. If the wrapper stays unchanged and is absent from the draft packet, supply the existing one separately. Keep the lead's `prior_decision`, `source_questions` and `pending_candidate` out of blind review.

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
  "assessed": "Закрепить",
  "evidence": "LibraryView.swift:41 calls pin(note). The separate reviewer verified the action label."
}]
```

- `keep` takes proposed null, severity none or preference, and assessed equal to current. Record what you verified. Keep stylistic alternatives out of fixes.
- `change` requires a concrete defect, severity blocker, major or minor and distinct proposed text. Assessed must equal the exact reviewed proposal. The lead reruns any affected checks. The record command rejects technical blockers. For an unresolved candidate use review pending and assessed null.
- `hold` takes proposed and assessed null, review pending and severity blocker, major or minor. Name the missing fact and impact. Use this for consequential ambiguity, unsupported repairs or an unresolved source defect.
- Review values are independent, self or pending. For independent judgments only, include distinct author and reviewer references from the actual handoffs. Use shipped as the author of an unchanged existing translation. Omit both fields for self and pending. Evidence identifies the caller or screen and the basis of the review. The script checks data consistency. It cannot authenticate reviewer identities or judge the evidence. Use categories meaning, naturalness, grammar, terminology, ux, voice, context or style per [LQA](lqa.md).
- Set risk to high for payments, permissions, privacy, legal terms and irreversible effects. Use routine otherwise. High risk always requires independent review for acceptance and write-back. Held, pending and insufficient-depth decisions return on the next scan. Keep pending candidates for review. Stronger depth triggers re-evaluation. Full requires independent review. An unresolved hold remains unconfirmed even with no open packets. Use --recheck with explicit --key selections for a disputed completed judgment. This reopens those keys and withdraws their old approvals. The log retains the history.

## Apply selected changes

1. Run `report PROJECT` first. Compare the user's explicit selection against file, locale, key, variant, proposed text, review evidence and warnings in results.jsonl. Resolve any consequential doubt before writing. Decline out-of-scope edits. Never apply during validate, audit, ux-review or translate. A specific apply request may select already reviewed target corrections from an audit.
2. Only for approved entries, copy each `id` and `approval` into a separate JSON array, for example `[{"id":"…","approval":"…"}]`. This digest identifies a review decision. It does not grant consent. No wildcard. Include all required siblings when adding plural groups and the fallback for a new device group. Select all related changes to a substitution and its wrapper together. Leave unchanged forms out of the selection. Check authorization for new files.
3. Run `apply PROJECT SELECTION --confirm` only with that authority. A failure during preflight writes no resource. The writer stages selected edits, parses and checks the result, verifies current bytes and replaces each file independently. Writes are atomic per file, never across files. Avoid concurrent editors. If interrupted, inspect the diff and rescan. Do not automatically revert other people's changes.
4. Verify the actual localized resources, unchanged surrounding metadata and report. Check platform compilation when available. Report files written and remaining blockers. Changes to Xcode translation states require a separate native review. Never mark translations human-approved based on a generated result.

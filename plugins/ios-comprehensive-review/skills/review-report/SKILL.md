---
name: review-report
description: Use for the final review-all stage. Verify critical and warning findings in .ios-review-temp/ and build the iOS review report.
disable-model-invocation: true
allowed-tools:
  - Read
  - Agent
  - Bash(jq *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/findings-worklist.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/build-report.sh *)
---

# Verify consequential findings and build the report

Use the [runtime conventions](../../references/runtime.md) for roles and host tools. Reuse the captured target context, or validate `.ios-review-temp/pr-context.json` on standalone invocation. A missing or unreadable context stops this stage.

Run `bash "<plugin-root>/scripts/findings-worklist.sh"`. If it fails, report the error and retain the run for recovery. Each output row is a critical or warning finding that still needs a verdict. An empty list can proceed directly to the builder. Give nonempty rows to the bundled `finding-verifier` role with the captured diff and access to source at the reviewed revision. Keep a file's findings together when practical. Assign an unused `verdicts-N.json` output per worker in the local review directory, avoiding all existing files and symlinks. Give it a fresh context independent of the author of the finding.

The builder marks both missing and `uncertain` verdicts as unverified.
An `uncertain` verdict completes verification for that row. After a
recoverable failure, rerun the worklist and retry only the rows it returns.
Without fresh independent review, leave those findings unverified.
Missing evidence cannot refute a finding.

Run `bash "<plugin-root>/scripts/build-report.sh"`.
On failure, retain the artifacts for resumption. On success, return
`.ios-review-temp/ios-review-report.md`, the builder's counts and known gaps.
Leave the generated report intact. Cleanup verifies its exact contents.
In a standalone run the optional next stage is `review-cleanup`.

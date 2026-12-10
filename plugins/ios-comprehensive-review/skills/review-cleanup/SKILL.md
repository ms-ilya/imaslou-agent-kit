---
name: review-cleanup
description: Remove the intermediate files in .ios-review-temp/ after review-report, keeping only the final report. review-all cleans up by itself.
disable-model-invocation: true
allowed-tools:
  - Read
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/cleanup-review.sh)
---

# Clean up a finished review

Use the [runtime conventions](../../references/runtime.md) to locate the helper. Run `bash "<plugin-root>/scripts/cleanup-review.sh"`. It checks that the report matches the current results, each expected source has its assigned review, and every consequential finding has a verdict. It removes recognized intermediate artifacts and preserves the report, prior-run archives and unrelated files. If it refuses cleanup, report the reason and retain the evidence.

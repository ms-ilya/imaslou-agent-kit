---
name: review-all
description: Run a resumable comprehensive review of committed Swift/iOS branch or PR changes with cross-file analysis and verification of consequential findings. Use for full or deep iOS reviews.
argument-hint: <PR number> or --base <branch> [--branch <branch>]
allowed-tools:
  - Read
  - Agent
  - Bash(jq *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/extract-pr-context.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/findings-worklist.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/build-report.sh *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/cleanup-review.sh)
---

# Comprehensive iOS review

Use the [runtime conventions](../../references/runtime.md) for installed paths and host-specific tools. The stage skills below are the canonical instructions for both full runs and standalone commands. Follow them in the current session, handing each stage its existing artifacts. Load each stage when reached.

1. Resolve the requested PR number or `--base <branch> [--branch <branch>]`. If missing, ask for the target. Run `bash "<plugin-root>/scripts/extract-pr-context.sh" --resume <parsed-and-separately-quoted-arguments>`. This reuses the captured patch only when both commit IDs and the named target match. Otherwise the helper stages a fresh extraction using the same rules as [review-extract](../review-extract/SKILL.md). Stop on extraction failure and keep prior artifacts.
2. Run [review-analyze](../review-analyze/SKILL.md) on uncovered files, then [review-cross-check](../review-cross-check/SKILL.md) for cross-file questions. Reuse the captured patch and valid outputs. Carry missing files, unresolved targets and unavailable roles into the result.
3. Run [review-report](../review-report/SKILL.md). Its worklist and builder are `<plugin-root>/scripts/findings-worklist.sh` and `<plugin-root>/scripts/build-report.sh`. Keep intermediates on a failed build or incomplete coverage so the review can resume.
4. After a successful complete report, use [review-cleanup](../review-cleanup/SKILL.md) and its `<plugin-root>/scripts/cleanup-review.sh` helper to retain the final Markdown. Return the report path, actual counts and coverage gaps. When the report is partial, include those gaps in the handoff even if there were zero findings.

---
name: review-extract
description: Stage 1 of 4 — extract a PR or branch diff (changed files, new symbols, signature changes) into .ios-review-temp/pr-context.json and archive prior review data. review-all runs every stage.
argument-hint: <PR number> or --base <branch> [--branch <branch>]
disable-model-invocation: true
allowed-tools:
  - Read
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/extract-pr-context.sh *)
---

# Extract a committed review target

Use [runtime conventions](../../references/runtime.md) for the plugin root and host tools. Accept a PR number or `--base <branch> [--branch <branch>]`. With no target, give usage and stop. This stage starts a fresh extraction. The extractor stages the new snapshot before archiving prior plugin artifacts and reports. Return the archive path when one was created. It preserves unrelated files. A symlink or unrecognized file at a reserved output path stops replacement.

Run `bash "<plugin-root>/scripts/extract-pr-context.sh" <parsed-and-separately-quoted-arguments>` and use its exit status and summary. A failed dependency, inaccessible ref or failed fetch stops the run. The extractor saves the diff and ref identity alongside `pr-context.json`. These files let later stages inspect deleted lines and tie source evidence to the same committed change. For standalone use, the next stage is `review-analyze`.

---
name: review-analyze
description: Use for standalone analysis of captured Swift changes. Produce resumable per-file findings for review-all.
disable-model-invocation: true
allowed-tools:
  - Read
  - Agent
  - Bash(jq *)
---

# Review changed Swift files

Use the [runtime conventions](../../references/runtime.md) for roles and output paths. Use a local review directory and a regular context file. Stop if either is a symlink. Load the non-deleted entries in `.ios-review-temp/pr-context.json`. On standalone invocation, check it parses with a `changed_files` array. Read an already loaded context from this run when available. Stop on missing context.

For each changed file provide its `path`, `added_lines`, `new_symbols`, the captured `target.diff` hunks for the file and the matching target source or its location. For branch or PR targets that differ from the working tree, use the captured patch and source at the recorded head commit, including for caller traces. Use read-only Git access, or the PR source at that commit if available. Pass needed revision-specific excerpts to workers that lack access. Never silently substitute the current checkout. If you cannot establish the relevant behavior, record missing coverage.

- Use the bundled `file-analyzer` role. Give a worker related files together when they share context. Specify a separate `OUTPUT_FILE` for each so partial work can resume. Retain the single-file input format for individual assignments.
- Name each output `review-[SAFEPATH].json` in the review directory. Remove the trailing `.swift`, replace `/` with `--`, spaces with `__` and remaining dots with `_DOT_`. For every non-deleted path whose mapped name collides with another non-deleted path, use `review-.N.json`, where N is its zero-based index in the original `changed_files` array. The report uses the same mapping to identify missing reviews.
- Reuse a complete file-analyzer result for this target and file. Before assigning a write, check the review directory and destination. Preserve symlinks, unrecognized files and ambiguous partial output. If a collision prevents writing, report the path and retain the run for recovery. Retry failed work only when there is a specific recoverable cause. If an analyzer result with recorded verdicts must be replaced, invalidate its old verdicts before accepting replacement findings.
- Include removed hunks in the review of a surviving file. An empty list of added lines may mean a guard, a cleanup call or a condition was removed. Use skipped status only after establishing there is no behavioral change to examine.

Tell each analyzer to put the trigger and effect in `issue`. Keep exact
excerpts in `evidence`. Use `fix` only for a supported correction.
If two failures share a line, name each failure in its own `issue`.
The builder groups findings by file, line, issue text and agent.

For standalone use, report coverage and point to `review-cross-check`.

---
name: localize-all
description: "Coordinate source UX review, translation and QA. Use when localizing a mobile app or a changed set of native iOS resources end to end."
allowed-tools:
  - Read
  - Glob
  - Grep
  - Write
  - Agent
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py scan *)
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py packet *)
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py record *)
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py report *)
---

# Localize all

Read [runtime conventions](../../references/runtime.md). Take the project path and options from the invocation, defaulting to the current project. Use `python3 -B "<plugin-root>/scripts/localize.py"` with separately quoted arguments per [commands](../../references/commands.md).

Run the full sequence in [the lead workflow](../../references/workflow.md) with mode `localize-all`. Start with missing and changed units. Check the source. When a question affects the original, [suspend the key through ux-review](../../references/commands.md#shared-source-questions) across all languages before resuming. Draft by locale, independently assess each candidate when available, resolve and report. Include unchanged translations in the requested coverage. Keep the original files intact through reporting. If the user also explicitly requests applying selected edits, hand those to [apply](../apply/SKILL.md) after review.

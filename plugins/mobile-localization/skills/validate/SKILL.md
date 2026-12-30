---
name: validate
description: "Use when checking iOS resources offline for technical issues, catalog arguments or expansion risks without a language assessment."
allowed-tools:
  - Read
  - Glob
  - Grep
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py scan *)
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py report *)
---

# Validate

Read [runtime conventions](../../references/runtime.md). Take the project path and options from the invocation, defaulting to the current project. Use `python3 -B "<plugin-root>/scripts/localize.py"` with separately quoted arguments per [commands](../../references/commands.md). Follow the [task lifecycle](../../references/commands.md#task-lifecycle) by default.

Use `scan --mode validate` with the task ID. If checks remain open at handoff, run `report PROJECT --task ID --handoff` to preserve progress and release the journal. Use `--preview --inline` during language work to preserve active packets and return the full technical results in memory. For a requested standalone file preview use `--preview` without `--task`. Include the storage totals or state that the inline check created, removed and retained zero bytes. Match [resource scope](../../references/project.md), tags and variants. Use `--pseudo` on request. Report technical status, blockers and unchecked files with a reproducible key, locale, branch and fragment. Explain [format limits](../../references/formats.md) and [diagnostics](../../references/checks.md). Separately report Xcode verification when available and authorized, otherwise mark it unverified. Language assessment is not performed. Keep resources intact.

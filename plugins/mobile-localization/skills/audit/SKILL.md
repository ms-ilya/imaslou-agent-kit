---
name: audit
description: "Use when auditing existing iOS translations for meaning, regression risk or independent Full coverage."
allowed-tools:
  - Read
  - Glob
  - Grep
  - Agent
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py scan *)
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py packet *)
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py record *)
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py report *)
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py export *)
---

# Audit

Read [runtime conventions](../../references/runtime.md). Take the project path and options from the invocation, defaulting to the current project. Use `python3 -B "<plugin-root>/scripts/localize.py"` with separately quoted arguments per [commands](../../references/commands.md). Follow the [task lifecycle](../../references/commands.md#task-lifecycle) by default.

Use the [lead workflow](../../references/workflow.md) in `audit` mode. Check shipped text first with `packet --blind`. Prioritize wrong roles, amounts, irreversible actions and lost conditions. Separate source defects, translation errors and missing forms. Preserve sound translations. Review each correction afresh with `--candidates`, including affected variants in context. Report current coverage separately from proposals. Only the combined Full gate covers technical and independent language checks. Leave resources unchanged.

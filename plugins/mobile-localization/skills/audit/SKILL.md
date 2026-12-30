---
name: audit
description: "Use when auditing the quality of existing mobile app translations, reviewing linguistic regressions or assessing iOS localization release readiness."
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

# Audit

Read [runtime conventions](../../references/runtime.md). Take the project path and options from the invocation, defaulting to the current project. Use `python3 -B "<plugin-root>/scripts/localize.py"` with separately quoted arguments per [commands](../../references/commands.md).

Follow [the lead workflow](../../references/workflow.md) in `audit` mode. Review shipped translations before suggesting replacements. Give a fresh reviewer the originals and neutral evidence. Report missing values, weak source copy and systemic defects independently. A suggested correction needs a separate assessment before it can count as checked. Full requires independent coverage. Never change app resources.

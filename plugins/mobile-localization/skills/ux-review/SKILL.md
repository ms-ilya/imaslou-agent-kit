---
name: ux-review
description: "Use when reviewing mobile source microcopy in an iOS project for clarity, accessibility, error recovery or accurate purchase and action labels."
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

# Ux review

Read [runtime conventions](../../references/runtime.md). Take the project path and options from the invocation, defaulting to the current project. Use `python3 -B "<plugin-root>/scripts/localize.py"` with separately quoted arguments per [commands](../../references/commands.md).

Use [the lead workflow](../../references/workflow.md) in `ux-review` mode and [UX criteria](../../references/ux.md). Evaluate source strings as screen flows with the copy editor. Check actual controls, reading order, variables and recovery. No translation stage. Record proposed source wording and impact as advisory only. Identify changes that would require product or engineering decisions. Never modify app files.

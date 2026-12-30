---
name: ux-review
description: "Use when checking iOS source copy across its callers for clear actions, shared labels, accessibility or error recovery."
allowed-tools:
  - Read
  - Glob
  - Grep
  - Agent
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py scan *)
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py packet *)
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py record *)
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py report *)
---

# UX review

Read [runtime conventions](../../references/runtime.md). Take the project path and options from the invocation, defaulting to the current project. Use `python3 -B "<plugin-root>/scripts/localize.py"` with separately quoted arguments per [commands](../../references/commands.md). Follow the [task lifecycle](../../references/commands.md#task-lifecycle) by default.

Follow the [lead workflow](../../references/workflow.md) in `ux-review` mode and use the [UX criteria](../../references/ux.md). Ask the copy editor to trace every use of a shared key, the states before and after each action and concrete argument values. If a balance appears after both a payment and a refund, test a precise common label or propose separate keys. Record uncertainty and suggested source changes as advice. Suspend dependent translations for consequential doubts. Never change app files.

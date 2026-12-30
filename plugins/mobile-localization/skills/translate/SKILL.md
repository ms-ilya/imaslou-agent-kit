---
name: translate
description: "Use when translating selected iOS keys, filling missing locales or checking a new draft in a target language."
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

# Translate

Read [runtime conventions](../../references/runtime.md). Take the project path and options from the invocation, defaulting to the current project. Use `python3 -B "<plugin-root>/scripts/localize.py"` with separately quoted arguments per [commands](../../references/commands.md). Follow the [task lifecycle](../../references/commands.md#task-lifecycle) by default.

Follow the [lead workflow](../../references/workflow.md) in `translate` mode. Give the translator one locale with caller facts, neighboring controls, the intended sense of each term, argument examples and constraints. Test short and long values in the complete sentence. Keep valid translations. Have a separate reviewer assess only the [neutral candidate](../../references/commands.md#isolated-review). Repeat the handoff after every revision. Report exact proposals, unresolved terms and gaps. Leave resources unchanged.

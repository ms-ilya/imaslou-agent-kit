---
name: translate
description: "Use when translating new or selected iOS keys, filling missing locales or correcting mobile copy in a named target language."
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

# Translate

Read [runtime conventions](../../references/runtime.md). Take the project path and options from the invocation, defaulting to the current project. Use `python3 -B "<plugin-root>/scripts/localize.py"` with separately quoted arguments per [commands](../../references/commands.md).

Follow [the lead workflow](../../references/workflow.md) in `translate` mode for the requested resource tags and keys. Include source context and a precise screen or action in each assignment. Keep valid current translations. Draft and check the smallest necessary changes. Report the exact proposed text, terms to decide and remaining gaps. Never write translations to app resources in this mode.

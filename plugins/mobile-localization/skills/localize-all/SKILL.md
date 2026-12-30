---
name: localize-all
description: "Use when coordinating an end-to-end iOS localization, parallel language assignments or reviewed results across conversations."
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
  - Bash(python3 -B ${CLAUDE_PLUGIN_ROOT}/scripts/localize.py import *)
---

# Localize all

Read [runtime conventions](../../references/runtime.md). Take the project path and options from the invocation, defaulting to the current project. Use `python3 -B "<plugin-root>/scripts/localize.py"` with separately quoted arguments per [commands](../../references/commands.md). Follow the [task lifecycle](../../references/commands.md#task-lifecycle) by default.

Use the [lead workflow](../../references/workflow.md) with `localize-all`. Establish one source revision, check shared copy and [hold disputed keys](../../references/commands.md#shared-source-questions) across locales. One lead scans and records. Assign distinct open packet numbers by locale. Keep language coordinators separate from isolated reviewers. Start with missing and changed units and include existing translations in scope.

For separate project copies use [comparison and import](../../references/commands.md#separate-working-copies). Resolve conflicts by evidence, repeat affected reviews and verify combined coverage in the lead project. Stop with proposals. Route an explicit request to write a specific selection to [apply](../apply/SKILL.md).

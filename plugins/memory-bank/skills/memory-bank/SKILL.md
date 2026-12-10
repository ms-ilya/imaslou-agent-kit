---
name: memory-bank
description: >-
  Memory Bank navigation and help. Use this skill ONLY when the user asks about
  the memory bank system itself — "how does the memory bank work", "what is in
  the memory bank", "show memory bank structure", "memory bank help", or gives
  an ambiguous documentation request that doesn't clearly map to a specific action.
  Do NOT use this skill when the user wants to document a feature (use update-memory-bank),
  initialize the memory bank (use init-memory-bank), refresh root docs
  (use update-memory-bank-system), or record a decision (use add-decision).
allowed-tools: Read, Glob, Grep
---

# Memory Bank

Use this read-only entry point for help or navigation. For host-specific invocation and paths, see [runtime conventions](../../references/runtime.md).

For general help, explain that the Memory Bank documents current project behavior by feature. To show what is documented in this project, read `memory-bank/WIKI.md`. Follow only the relevant feature links or list the actual folders if the index is missing or stale. Distinguish documentation from independently checked code behavior. If no bank exists, say so and identify the initialization command.

| Request | Command and scope |
|---|---|
| Initialize the project bank | `/init-memory-bank` creates WIKI.md, systemPatterns.md, techContext.md and project TROUBLESHOOTING.md. |
| Document a feature | `/update-memory-bank <feature>` maintains IMPLEMENTATION.md, ACTIVE_CONTEXT.md and feature TROUBLESHOOTING.md, plus affected shared indexes. |
| Refresh the project docs | `/update-memory-bank-system` refreshes the four root documents. |
| Record a decision | `/add-decision <feature>: <decision>` adds a user-curated entry to that feature's DECISIONS.md. |

Route an explicit request to its command. A question about contents or behavior authorizes reading. Clarify only if different write scopes remain plausible.

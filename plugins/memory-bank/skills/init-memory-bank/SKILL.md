---
name: init-memory-bank
description: >-
  Use when the user asks to initialize, create or set up a project Memory Bank.
  Create the four root documents from project evidence. For an existing
  bank, use update-memory-bank-system to refresh them.
allowed-tools: Read, Write, Edit, Glob, Grep
---

# Initialize Memory Bank

Use [runtime conventions](../../references/runtime.md) for host tools and installed paths.
Check for `memory-bank/` at the project root, even if initialization was interrupted.
If it exists, list the root files that initialization would overwrite.
Unless the user already chose, wait for their choice of overwrite or a targeted
refresh through `/update-memory-bank-system`. Preserve feature folders in either case.

Inspect the project's actual source layout, manifests and build/CI settings for languages, versions, module boundaries, architecture and dependencies. Read the [Swift reference](../memory-bank/references/swift-intelligence.md) when Swift project details apply. Use the shared [evidence guide](../memory-bank/references/verification.md) across the four documents.

Use the relevant [root templates](../memory-bank/references/templates.md) under `memory-bank/`.

- **WIKI.md** introduces the project and indexes existing feature folders.
  Start a new bank with an empty index.
- **systemPatterns.md** describes observable architecture and conventions.
- **techContext.md** records versions, dependencies and build settings.
  List prerequisites before setup steps. Preserve exact commands.
- **TROUBLESHOOTING.md** covers documented project-wide issues.
  If none are known, keep the empty template.

Check that the written documents and links reflect the supported project state. Report the files and any material gaps together. Feature documentation can then be added with `/update-memory-bank <feature>`.

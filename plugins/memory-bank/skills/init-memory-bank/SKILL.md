---
name: init-memory-bank
description: >-
  Initialize a new Memory Bank for the current project. Scans the codebase and
  creates root-level documentation files (WIKI.md, systemPatterns.md, techContext.md,
  TROUBLESHOOTING.md). Use this skill when the user says "create memory-bank",
  "initialize memory-bank", "init memory-bank", "set up memory bank", or
  "start memory bank". This is a one-time setup — after initialization, use
  /update-memory-bank to document individual features.
allowed-tools: Read, Write, Edit, Glob, Grep
---

# Initialize Memory Bank

At the project root, check for an existing `memory-bank/`, including a partially initialized bank. If it exists, explain which root files reinitialization would overwrite and wait for the user's choice of an overwrite or a targeted refresh through `/update-memory-bank-system`, unless they already chose. Preserve feature folders in either case. For host tools and installed paths, see [runtime conventions](../../references/runtime.md).

Inspect the project's actual source layout, manifests and build/CI settings for languages, versions, module boundaries, architecture and dependencies. Read the [Swift reference](../memory-bank/references/swift-intelligence.md) when Swift project details apply. Use the shared [evidence guide](../memory-bank/references/verification.md) across the four documents.

Create [the root documents](../memory-bank/references/templates.md) under `memory-bank/` using the relevant template sections. WIKI.md introduces the project and indexes its feature folders (initially empty for a new bank). systemPatterns.md describes observable architecture and conventions. techContext.md records the stack, dependencies and build setup. TROUBLESHOOTING.md covers evidenced cross-cutting issues and can start with an empty template.

Check that the written documents and links reflect the supported project state. Report the files and any material gaps together. Feature documentation can then be added with `/update-memory-bank <feature>`.

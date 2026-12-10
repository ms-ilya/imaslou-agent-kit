---
name: update-memory-bank
description: >-
  Create or refresh source-backed Memory Bank documentation for a named feature.
  Use for "document feature X", "update memory-bank for X", or a request for
  feature context. Answer a question about a feature's state without writing.
argument-hint: "<feature name>"
allowed-tools: Read, Write, Edit, Glob, Grep
---

# Update Memory Bank feature docs

Document the feature in `$ARGUMENTS`. For host tools and installed paths, see [runtime conventions](../../references/runtime.md). For a status question, answer from the relevant notes and source without saving changes. For a documentation request, if the bank is absent, direct the user to `/init-memory-bank`. If the feature is unspecified, ask which one and show existing feature names when available. Resolve its existing folder or form one kebab-case name inside `memory-bank/`. Clarify collisions or ambiguous names.

## Confirm the source scope

Use the feature's entry points, known paths, name variants and references to discover relevant project source and tests. Exclude generated/build output, dependencies, Git internals and the bank itself from discovery. Follow real call relationships when filenames alone miss the implementation. Present the proposed file set for confirmation before deep analysis. An explicit, already-approved scope can be used directly. If coverage would expand materially beyond it, identify the missing relationship and confirm the change. When no implementation can be located, ask for a path or alternative name before writing.

## Reconcile code and current notes

Read the relevant existing feature notes and the approved source. Trace the normal entry point through implementation, data flow, dependencies, error paths and tests as applicable. Read enough of the actual behavior to support the claims. Use [the evidence guide](../memory-bank/references/verification.md) for path, symbol, behavior and cross-reference checks. For Swift analysis use [the Swift guide](../memory-bank/references/swift-intelligence.md).

Create or edit these files using the [feature templates](../memory-bank/references/templates.md) for new sections. Preserve accurate existing content and make targeted changes where source or user evidence differs.

- **IMPLEMENTATION.md** describes the verified behavior, boundaries and dependencies.
- **ACTIVE_CONTEXT.md** records current state and observed TODOs. Preserve maintainer-supplied work, plans and next steps unless newer user evidence supersedes them. Use `⚠️ Ask user` for missing plans.
- **TROUBLESHOOTING.md** records supported symptoms, limitations and remedies. Distinguish potential risks from observed failures.

Reserve DECISIONS.md for `/add-decision`. Reconcile the feature's WIKI.md index entry and root TROUBLESHOOTING.md link. Change systemPatterns.md or techContext.md only for a substantiated project-wide pattern or dependency change. Check affected links in the resulting docs and report the changed files, supporting evidence and material gaps together. If the docs already capture the evidence, say so and leave them as they are.

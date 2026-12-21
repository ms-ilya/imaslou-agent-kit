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

Use [runtime conventions](../../references/runtime.md) for installed paths and host tools.
For a status question, answer from the notes and source without writing files.

## Confirm the source scope

1. If the bank is missing, direct the user to `/init-memory-bank`.
2. Resolve the feature in `$ARGUMENTS` to its existing folder or a new kebab-case name inside `memory-bank/`.
   Clarify missing names, ambiguities or collisions. Show existing choices when available.
3. Find source and tests through entry points, known paths, name variants and callers.
   Exclude generated files, build output, dependencies, Git internals and the bank itself.
   If no implementation is visible, ask for a path or alternative name before writing.
4. Confirm the proposed files before deep analysis. Accept a scope already approved.
   If coverage must expand materially, explain the missing relationship and confirm the change.

## Reconcile code and current notes

Read the relevant existing feature notes and the approved source. Trace the normal entry point through implementation, data flow, dependencies, error paths and tests as applicable. Read enough of the actual behavior to support the claims. Use [the evidence guide](../memory-bank/references/verification.md) for path, symbol, behavior and cross-reference checks. For Swift analysis use [the Swift guide](../memory-bank/references/swift-intelligence.md).

Create or edit these files using the [feature templates](../memory-bank/references/templates.md) for new sections. Preserve accurate existing content and make targeted changes where source or user evidence differs.

- **IMPLEMENTATION.md** traces the feature through actual callers and dependencies.
  Stop at the last verified connection. Name missing evidence.
- **ACTIVE_CONTEXT.md** records current state and observed TODOs. Preserve maintainer-supplied work, plans and next steps unless newer user evidence supersedes them. Use `⚠️ Ask user` for missing plans.
- **TROUBLESHOOTING.md** separates observed failures from potential risks.
  Give the trigger, symptom and ordered remedy when known. Distinguish a workaround from a confirmed fix.

Reserve DECISIONS.md for `/add-decision`. Update the feature's WIKI.md entry
and root TROUBLESHOOTING.md link. Change systemPatterns.md or techContext.md
only for a substantiated project-wide pattern or dependency change.

Check affected links. Report changed files, supporting evidence and material gaps together.
If the docs are current, report that without rewriting them.

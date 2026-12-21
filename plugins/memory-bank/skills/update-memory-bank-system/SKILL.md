---
name: update-memory-bank-system
description: >-
  Refresh Memory Bank root-level documentation (systemPatterns.md, techContext.md,
  WIKI.md index, TROUBLESHOOTING.md). Does not touch individual feature docs.
  Use when the user says "refresh system docs", "update memory-bank system",
  "update root docs", "refresh memory-bank", or "rebuild wiki index".
allowed-tools: Read, Write, Edit, Glob, Grep
---

# Refresh Memory Bank system docs

Work within the four root documents under `memory-bank/`. If the bank is absent, direct the user to `/init-memory-bank`. For installed resources and host tools, see [runtime conventions](../../references/runtime.md).

Read the current root documents and inventory the feature folders. Compare them with current manifests, build/CI settings and source that establishes architecture and cross-cutting patterns. Use the [shared evidence guide](../memory-bank/references/verification.md) for claims, links and unresolved questions. The [Swift guide](../memory-bank/references/swift-intelligence.md) applies when examining Swift project settings.

Use the [templates](../memory-bank/references/templates.md) for missing files or sections.

- **systemPatterns.md** records observed architecture and conventions.
- **techContext.md** lists current dependencies, tooling and setup steps in execution order.
- **WIKI.md** indexes existing features.
- **TROUBLESHOOTING.md** lists supported project issues, ordered remedies and feature links.

Leave accurate text and feature documents unchanged. If all four root
documents are current, report that without rewriting them.

Check the resulting affected links and report substantive changes or gaps in one summary.

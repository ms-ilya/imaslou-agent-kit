---
name: update-memory-bank-system
description: >-
  Refresh Memory Bank root-level documentation (systemPatterns.md, techContext.md,
  WIKI.md index, TROUBLESHOOTING.md). Does not touch individual feature docs.
  Use this skill when the user says "refresh system docs", "update memory-bank system",
  "update root docs", "refresh memory-bank", or "rebuild wiki index".
allowed-tools: Read, Write, Edit, Glob, Grep
---

# Refresh Memory Bank system docs

Work within the four root documents under `memory-bank/`. If the bank is absent, direct the user to `/init-memory-bank`. For installed resources and host tools, see [runtime conventions](../../references/runtime.md).

Read the current root documents and inventory the feature folders. Compare them with current manifests, build/CI settings and source that establishes architecture and cross-cutting patterns. Use the [shared evidence guide](../memory-bank/references/verification.md) for claims, links and unresolved questions. The [Swift guide](../memory-bank/references/swift-intelligence.md) applies when examining Swift project settings.

Update systemPatterns.md for architecture and conventions, techContext.md for dependencies and tooling, WIKI.md for the current feature index, and root TROUBLESHOOTING.md for evidenced project issues and feature links. Use the [templates](../memory-bank/references/templates.md) for missing files or sections. Preserve accurate text and feature documents. If the root documents already reflect the current state, leave their contents untouched.

Check the resulting affected links and report substantive changes or gaps in one summary.

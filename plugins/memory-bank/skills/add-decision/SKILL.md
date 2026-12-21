---
name: add-decision
description: >-
  Use when the user asks to record a technical decision for a Memory Bank
  feature or supplies a decision as "feature: decision description".
  Add the accepted choice to the feature's DECISIONS.md.
argument-hint: "<feature name>: <decision>"
allowed-tools: Read, Write, Edit, Glob
---

# Record a feature decision

Use [runtime conventions](../../references/runtime.md) for installed paths and host tools.
Split `$ARGUMENTS` on the first colon in `<feature name>: <decision>`.
Clarify a missing feature or decision. Find the feature folder in `memory-bank/`.
If missing, ask whether to create it with `/update-memory-bank`.

1. Read the current DECISIONS.md. If the choice is already recorded, report
   the existing entry and stop. If the file is missing, use the
   [DECISIONS.md template](../memory-bank/references/templates.md).
2. Clarify material gaps. Omit optional details the user did not supply.
3. Put the title, `Status: Accepted` and the user's decision first under Decisions.
   Keep the supplied context, rationale, rejected alternatives and consequences.
   Acceptance alone does not establish implementation or verification.
4. Preserve prior entries and user wording. Add a “Superseded by” link only
   when the new decision replaces an earlier one.
5. Reconcile concurrent edits before writing. Change only the affected entries.

---
name: add-decision
description: >-
  Add a technical decision (ADR-style) to a feature's DECISIONS.md in the
  Memory Bank. Use this skill when the user says "add decision for X",
  "record decision for X", "decision for feature X", or provides a decision
  in the format "feature: decision description".
argument-hint: "<feature name>: <decision>"
allowed-tools: Read, Write, Edit, Glob
---

# Record a feature decision

Interpret `$ARGUMENTS` as `<feature name>: <decision>`, splitting on the first colon. Use [runtime conventions](../../references/runtime.md) for host-specific paths and tools. Clarify a missing feature or decision. Resolve the matching feature folder inside `memory-bank/`. If it does not exist, ask whether the user wants it created through `/update-memory-bank`.

Read its current DECISIONS.md, or start a file with the [DECISIONS.md template](../memory-bank/references/templates.md). Give the new entry a title, an explicit `Status: Accepted` field and the decision itself. Put it at the top of the decision list. Include supplied context, rationale, rejected alternatives and consequences. Ask for material missing details and leave optional details open. User decisions can precede implementation, so describe the choice as made and only claim implementation when evidenced.

If this decision is already recorded, report that. Preserve prior entries and user wording. Add a “Superseded by” link to an earlier decision only when the replacement is established. Use a targeted edit against the current contents and reconcile any concurrent changes before writing.

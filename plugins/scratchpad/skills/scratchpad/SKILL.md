---
name: scratchpad
description: >-
  Bug-fixing scratchpad that persists investigation state, failed approaches,
  decisions and findings across sessions in .scratchpads/ files. Use only
  when the user names it: /scratchpad, "use the scratchpad", "scratchpad
  this", "open/check/update scratchpad", or "scratchpad resolve/abandon/switch".
  Do not start one on your own because a debugging session is under way.
allowed-tools: Read, Write, Edit, Glob, Grep, Bash(mkdir -p *), Bash(mv *)
---

# Scratchpad

Use a single Markdown file per debugging issue when the user asks for the scratchpad. Treat opening, checking, or switching as read-only unless the user also asks for a change. For tool and installed-path differences, see [runtime conventions](../../references/runtime.md).

## Select the issue

Use the Git repository root when available, otherwise the working directory. Find notes in the hidden `.scratchpads/` directory, including `resolved/` for archived notes. Reuse an already selected path in this chat. For an explicit name, go straight to it. Otherwise select the only active note and tell the user, or ask which issue to use when several fit. For many choices show recent candidates and the total. If the selection has disappeared or moved, locate its current file.

For creation, propose `SP-<kebab-case-issue-name>.md` and get the user's agreement on the name and issue. Check active and archived notes for an existing or closely related issue. A supplied, confirmed name suffices. Create the directory and the file using the [active template](references/template-active.md) after selection.

## Read and update

Read the selected file from disk for its current status and contents. Compare new evidence with what is already recorded, including an equivalent finding phrased differently. An existing reference to the same file or function can describe a different finding. Search a long note selectively when needed. For a check, summarize current status. For an update, leave the file alone if it already captures the evidence.

Edit only affected sections, preserving unrelated text and the user's **Plan to Fix**. Use an edit anchored to the current contents. If another session changes the file, reconcile its changes before writing. Write a finding once, where the next investigator will look for it. Keep entries compact enough to show what was tried, what happened, and what was learned. Preserve the wording of existing failed attempts during an active investigation. Append a new observation, attempt or correction alongside the original evidence. Include only substantive sections, without timestamps or code blocks.

- Record actual attempts as failed only when their failure was observed. A hypothesis can go under Evolved Understanding with its uncertainty.
- Separate a file merely mentioned from a file inspected or changed. Record a root cause only when demonstrated or explicitly identified by the user.
- Include test scenarios from the investigation. A checked box requires an observed result or explicit confirmation for that scenario.
- Capture decisions, symptoms and relevant links from the conversation. The user owns the Plan to Fix. Report the meaningful change or unresolved question briefly.

## Status and archive

| User intent | Transition and effect |
|---|---|
| Start / try a fix | Start at `investigating`. The first actual fix attempt moves it to `attempted`. |
| Resolve | From `attempted`, obtain the successful fix if missing. Confirm removal of the failed-attempt entries and the move, naming any unchecked scenarios. Move the intact journal to `.scratchpads/resolved/`, then apply the [resolved template](references/template-resolved.md) with status `resolved`. |
| Abandon the issue | From `investigating` or `attempted`, confirm with the user, set `abandoned`, retain the file and any supplied reason. Abandoning a single approach only updates that entry. |
| Resume a resolved issue | When the user reopens the investigation, return the file to the active directory with status `regressed`. Keep the prior description under Previous Resolution and restore the Failed Approaches and Plan to Fix headings. The first investigation update moves it to `attempted`. |
| Revive an abandoned issue | Set `investigating` and preserve existing entries. |

Accept confirmation already given for the specific action and outstanding checks. An ambiguous reference to “resolve” or “abandon” needs clarification before a transition. Check that the intended destination is free, then move the unchanged note with a no-overwrite operation. Before transforming it, verify that it left the source path and arrived at the intended path with the contents you read. If both copies exist or the contents changed, preserve them and report the conflict. After an interrupted move, locate the journal by name and status and resume the confirmed transition from its actual location. Apply the edit against the current contents and confirm the final path and status. Preserve other notes and the project's Git policy.

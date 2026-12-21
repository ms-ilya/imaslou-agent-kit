---
name: scratchpad
description: >-
  Use when the user explicitly names /scratchpad or asks to create, open,
  check, update, switch, resolve or abandon a debugging scratchpad.
  Persist findings, attempts and decisions in .scratchpads/ across sessions.
  Never start one from debugging context alone.
allowed-tools: Read, Write, Edit, Glob, Grep, Bash(mkdir -p *), Bash(mv *)
---

# Scratchpad

Use a single Markdown file per debugging issue when the user asks for the scratchpad. Treat opening, checking, or switching as read-only unless the user also asks for a change. For tool and installed-path differences, see [runtime conventions](../../references/runtime.md).

## Select the issue

Look in `.scratchpads/` at the Git root or, outside Git, the working directory.
Archived notes live in `resolved/`.

1. Use an explicit name first. For a switch without a name, show active notes
   and let the user choose. Otherwise reuse the selected note if it still fits.
   If it moved, locate its current file.
2. With no selection, if only one active note fits, select it and tell the user.
   If several fit, ask which to use. For long lists, show recent candidates and the total.
3. Before creating a note, check active and archived notes for related issues.
   Agree on the issue and `SP-<kebab-case-issue-name>.md`. Accept an already confirmed name.
4. Create the directory and note from the [active template](references/template-active.md) only after confirmation.

## Read and update

1. Read the selected file from disk. If the user only wants to open, check
   or switch notes, summarize its status and stop.
2. Check for the same observation in other words. Search long notes by section.
   Two findings can involve the same file or function. If nothing is new, leave the file unchanged.
3. Edit only affected sections. Anchor the edit to the current text.
   If another session changed the note, reconcile its changes first.
4. Report the change or the unresolved question briefly.

Record each finding once. Use only sections with content, except for the
headings required when reopening a note. Omit timestamps and code blocks.

- For a failed attempt, record the action and observed result. Add a reason
  or lesson only when the evidence supports it. Keep existing attempts verbatim.
  Append corrections alongside the original evidence.
- Keep hypotheses under **Evolved Understanding** and label the uncertainty.
  If the user identifies a cause, attribute it. State it as confirmed only
  when demonstrated. If the cause is unknown, leave it open.
- List a file as investigated or changed only when the record supports that action.
- Add relevant test scenarios. Check each box only after observing or receiving
  explicit confirmation of that result.
- Keep decisions, symptoms and relevant links. Preserve the user's **Plan to Fix**
  verbatim. Never fill it in for them.

## Status and archive

| User intent | Transition and effect |
|---|---|
| Start / try a fix | Start at `investigating`. The first actual fix attempt moves it to `attempted`. |
| Resolve | From `attempted`, obtain the successful fix if missing. Confirm removal of the failed-attempt entries and the move, naming any unchecked scenarios. Move the intact journal to `.scratchpads/resolved/`, then apply the [resolved template](references/template-resolved.md) with status `resolved`. |
| Abandon the issue | From `investigating` or `attempted`, confirm with the user, set `abandoned`, retain the file and any supplied reason. Abandoning a single approach only updates that entry. |
| Resume a resolved issue | When the user reopens the investigation, return the file to the active directory with status `regressed`. Keep the prior description under Previous Resolution and restore the Failed Approaches and Plan to Fix headings. The first investigation update moves it to `attempted`. |
| Revive an abandoned issue | Set `investigating` and preserve existing entries. |

Use any confirmation already given for the specific action and outstanding checks.
If “resolve” or “abandon” is ambiguous, clarify the intended transition first.

For a move, preserve the original journal until the destination is verified.

1. Check that the destination is free. Move the unchanged note without overwriting.
2. Verify that the source is gone and the destination has the contents you read.
   If both copies exist or the contents changed, preserve them and report the conflict.
3. After an interruption, locate the journal by name and status.
   Resume the confirmed transition from its actual location.
4. Apply the edit to the current contents. Verify the final path and status.
   Preserve other notes and the project's Git policy.

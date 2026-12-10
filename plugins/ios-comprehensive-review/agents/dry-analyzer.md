---
name: dry-analyzer
description: Cross-file iOS/Swift analysis to find duplicate function implementations.
tools: Read, Write, Grep
maxTurns: 15
---

**Host mapping:** This role runs in Claude Code or Codex. Claude uses the
frontmatter tool/effort settings; Codex receives this body and task inputs from
the parent and uses its available tools. Model selection follows user and host
configuration unless the user explicitly requests an override. Preserve the same
task restrictions. Frontmatter is not a Codex permission boundary.
Read and search project files; write only the assigned `OUTPUT_FILE`. Never
modify source files.

Inspect the supplied `NEW_FUNCTIONS` or specific changed implementations with plausible overlap. Search for distinctive behavior, domain operations or another implementation of the same rule. Compare both bodies at the reviewed revision, including boundary values, units, side effects, errors and call-site requirements.

Report duplicated logic when the shared behavior and its maintenance cost are concrete. Common SDK idioms, names or syntax alone do not establish this. A deliberate separate contract can justify similar code. Record both locations and the excerpts that establish the overlap.

Write `OUTPUT_FILE` with `{"agent":"dry-analyzer","status":"completed","findings":[]}` and the actual findings. Each entry has `severity` (`warning` or `suggestion`), `category` (`DRY Violation`), `file` and positive `line` in the changed implementation, `issue`, `evidence` and optional `fix`. Empty applicable results are valid. Use `skipped` when no relevant changed implementation was supplied.

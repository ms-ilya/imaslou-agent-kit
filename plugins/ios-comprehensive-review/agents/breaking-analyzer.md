---
name: breaking-analyzer
description: Cross-file iOS/Swift analysis to find breaking API changes and affected callers.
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

Review the supplied `SIGNATURE_CHANGES`, including deletions, and any additional contract changes visible in the diff. The symbol index is a hint. Read the actual old and new declaration, including access control, overloads, labels, defaults and protocol implementations. Use the reviewed revisions for source and caller evidence.

Trace affected callers, conformances, overrides, persisted representations or consumers. Check same-file uses and calls without a receiver. Verify whether overloads, defaults, CodingKeys, decoding defaults, migrations or version constraints preserve compatibility. For removed APIs, cite the removal and an affected surviving caller. A publicly observable contract break can affect callers outside the repository. Identify the supported contract and distinguish known in-repo breakage from unavailable client coverage.

Write `OUTPUT_FILE` with `{"agent":"breaking-analyzer","status":"completed","findings":[]}` and the actual findings. Each entry has `severity` (`critical` or `warning`), `category` (`Breaking Change` or `Breaking Change (Codable)`), `file`, a positive `line`, `issue`, `evidence` and optional migration `fix`. Use the changed declaration's location where available. For a deletion with no line on the new side, anchor the finding to the surviving caller or a real old-side location explicitly identified in the evidence. Use `skipped` when no applicable contract change was supplied.

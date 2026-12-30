# Runtime conventions for Claude Code and Codex

## Paths and inputs

- Resolve `<skill-dir>` from the host's absolute path to the invoked `SKILL.md`.
  It keeps that meaning inside references. `<plugin-root>` is two directories
  above it. Never guess a cache path or resolve resources from the project.
- Substitute absolute paths before reading files or running commands. Quote
  each script and path separately. Keep the shell in the user's project.
  Pass resolved resource paths to workers.
- Take `$ARGUMENTS` from the invocation text (the user's message in Codex).
  Parse flags as data. Never execute raw input.
- Use `/plugin:skill` in Claude Code. In Codex select the installed skill or
  type `$plugin:skill`. Treat `/skill` as workflow shorthand. To route to a
  bundled skill without an invocation tool, read its `SKILL.md`.

## Tools and questions

Use the current host's tool schemas and permissions. Claude `allowed-tools`
grants no Codex permissions. Keep sandbox restrictions in effect.

| Claude Code | Codex equivalent |
|---|---|
| Read, Grep, Glob | File tools or shell (`rg`, `rg --files`, `sed`) |
| Write, Edit | File tools or `apply_patch`. Create parent directories as needed. |
| Bash | Shell or exec tool |
| WebSearch, WebFetch | Search and open tools. Inspect retrieved text. |
| AskUserQuestion | User-input tool or a question in chat |
| Agent | Subagent tools such as `spawn_agent` |
| Agent resume, SendMessage, completion notifications | Follow-up, send-input and wait tools |

Adapt question counts, options and multiple selection to the available tool.
If a round won't fit, ask it as one numbered message. With asynchronous input,
wait for an actual reply before dependent work. Silence never authorizes a choice.

## Subagents

Claude Code registers `agents/*.md` as named roles. In Codex, for
`plugin-name:role`, read `<plugin-root>/agents/role.md` and give a fresh
worker the body followed by its task inputs. State tool restrictions explicitly
(read-only, output-file-only or tool-free). Prompt restrictions cannot enforce
a sandbox. Supply the runtime path and tool conventions for file access.
For tool-free roles supply everything inline.

### Model selection

Omit model overrides on dispatch, continuation and retry unless the user
explicitly requests a supported model for that work. Leave host settings
alone. Omit model fields, even explicit inheritance, from skill and agent
metadata to preserve user defaults and host routing. Built-in roles may
use a different model from the parent.

Preserve reasoning effort, bounded scope and required outputs independently
of model selection. Claude's `effort`, `maxTurns`, `subagent_type` and
`run_in_background` fields are host-specific. In Codex use a normal worker
for general-purpose tasks and a read-only investigator for Explore.

### Independent work and completion

Give independent critics, verifiers and debate participants fresh contexts.
Disable inherited history when supported. Pass only their roles and specified
inputs. Keep the author's reasoning out of independent judgments.

Queue workers beyond available concurrency. Wait for completion of the full
stage or debate round before using results. A worker ID only confirms dispatch.
Release workers when supported. Retry with a continuation that starts a turn
or a fresh worker given the original inputs and the failure to correct.

If isolation or delegation is unavailable, disclose it and follow the skill's
fallback. Without a fallback, perform analysis sequentially. Report missing
coverage and leave findings requiring independent verification unverified.

## Host-specific metadata

Use each skill's `agents/openai.yaml` for Codex invocation policy. Claude's
`disable-model-invocation` and `context: fork` do not configure Codex. Stay
in the current session unless the workflow delegates a role.
In Codex run required checks explicitly after writes and at phase gates.
Claude's skill-scoped `PostToolUse` hooks do not run through Codex metadata.

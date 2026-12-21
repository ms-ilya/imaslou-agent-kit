# iOS quick review plugin

Works in **Claude Code and Codex**. Install the complete plugin so its skills,
references, scripts and agent instructions stay together.

## Installation and invocation

**Claude Code** (inside the Claude Code prompt):

```text
/plugin marketplace add ms-ilya/imaslou-agent-kit
/plugin install ios-quick-review@imaslou-agent-kit
```

**Codex** (in a terminal with a plugin-capable Codex CLI):

```sh
codex plugin marketplace add ms-ilya/imaslou-agent-kit
codex plugin add ios-quick-review@imaslou-agent-kit
```

Start a new session after installation. In Claude Code, use
`/ios-quick-review:ios-quick-review`. In Codex, select `$ios-quick-review` in
the picker or type `$ios-quick-review:ios-quick-review` in your prompt. For
the skill examples below, replace the leading `/` with `$` in Codex and keep
the same input and flags. Natural language triggers apply only to skills that
allow automatic invocation.
See the bundled [runtime conventions](references/runtime.md) for tool and subagent differences.

Model selection follows your host configuration, including subagent defaults.
The plugin supplies no model override; workers normally inherit the active
session's model when no host override applies. You can request a supported
model explicitly.

## What it reviews

Quick Review covers uncommitted Swift changes by default, including untracked sources. You can also name a commit or PR. It reads the changed code in context and traces callers, conformances and settings where they can establish a regression. A deletion can introduce a bug even when it adds no lines.

The review covers correctness, Swift concurrency and ownership, architecture, naming, dead code, performance, side effects and applicable repository rules. Findings identify the affected file and line, the scenario that triggers the issue and a correction. Uncertain evidence and missing coverage are reported separately. An empty diff, a failed fetch and a clean review have distinct meanings.

Use `/ios-quick-review:ios-quick-review` for current changes, or append a commit SHA or PR number. PR mode requires authenticated `gh`. Comprehensive Review provides a resumable report for committed branch or PR changes.

## Reports

Findings appear once in impact order. CRITICAL and MAJOR entries include the supporting code and relevant caller evidence. MINOR and NIT entries can be brief. Reviews with 20 or more findings also save the full report to `code-review-YYYY-MM-DD.md` unless the user asked for chat output only. If that path is taken, the reviewer uses an unused numbered suffix.

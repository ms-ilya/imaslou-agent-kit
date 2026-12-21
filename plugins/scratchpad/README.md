# Scratchpad plugin

Works in **Claude Code and Codex**. Install the complete plugin so its skills,
references, scripts and agent instructions stay together.

## Installation and invocation

**Claude Code** (inside the Claude Code prompt):

```text
/plugin marketplace add ms-ilya/imaslou-agent-kit
/plugin install scratchpad@imaslou-agent-kit
```

**Codex** (in a terminal with a plugin-capable Codex CLI):

```sh
codex plugin marketplace add ms-ilya/imaslou-agent-kit
codex plugin add scratchpad@imaslou-agent-kit
```

Start a new session after installation. In Claude Code, use
`/scratchpad:scratchpad`. In Codex, select `$scratchpad` in the picker or type
`$scratchpad:scratchpad` in your prompt. For the skill examples below, replace
the leading `/` with `$` in Codex and keep the same input and flags. Natural
language triggers apply only to skills that allow automatic invocation.
See the bundled [runtime conventions](references/runtime.md) for tool and subagent differences.

Model selection follows your host configuration, including subagent defaults.
The plugin supplies no model override; workers normally inherit the active
session's model when no host override applies. You can request a supported
model explicitly.


## What it does

The skill opens the named or selected scratchpad and reads its current contents. Checking status or switching notes is read-only. On an update, the agent compares findings with the current record and edits the affected sections. An equivalent finding already recorded needs no write. The agent checks for conflicting changes before replacing or moving a file.

### What gets tracked

- Failed approaches — the action, observed result and any supported explanation or lesson
- Edge cases - living checklist that grows into the definition of "done"
- Related files - investigated, changed, root cause
- Architectural decisions — the choice and any recorded rationale, alternatives and consequences
- Error messages and symptoms - key observations, not full stack traces

### Lifecycle

```
investigating → attempted → resolved
                    ↓            ↓
                abandoned    regressed
```

- **investigating** - gathering info, no fix tried yet
- **attempted** - fix tried, failed approaches documented
- **resolved** - cleaned into a solution summary, moved to `resolved/`
- **abandoned** - dead end, kept in `.scratchpads/` as a warning (can be reopened)
- **regressed** - was resolved, broke again; auto-transitions to attempted on first update

## Usage

| Skill | What it does |
|-------|--------------|
| `/scratchpad:scratchpad` | Create, update, resolve, abandon, or switch scratchpads |

Intent is detected from natural language. No sub-commands to remember:

| You say... | What happens |
|-----------|--------------|
| `/scratchpad:scratchpad` | Create new or update existing scratchpad from conversation context |
| `/scratchpad:scratchpad resolve` | Confirm the archive, move the intact note to `resolved/` and summarize the fix |
| `/scratchpad:scratchpad abandon` | Confirm with user, mark as dead end, keep as warning |
| `/scratchpad:scratchpad switch` | List active scratchpads, let user pick a different one |

### Evidence and resolution

- Record a failed approach only after observing a failure. The cause can remain unknown.
- Attribute a cause reported by the user until the evidence confirms it.
- List a file as investigated only after inspection.
- Keep the user's Plan to Fix unchanged.
- On resolution, remove failed attempts after retaining supported lessons and corrections.
  Keep the confirmed fix and outstanding follow-ups. Leave unchecked tests open.

## Capabilities used

| Tool | Purpose |
|------|---------|
| Glob | Scan `.scratchpads/SP-*.md` for discovery (`ls` through Bash where the session has no Glob tool) |
| Read | Fetch scratchpad content from disk, read templates |
| Edit | Append findings to existing scratchpads (preferred for updates) |
| Write | Create new scratchpads, full resolve transformations |
| Grep | Check if a finding is already recorded in a long note |
| Bash | `git rev-parse --show-toplevel` (project root), `mv` (resolve/regress) |

## Output

```
<project-root>/
└── .scratchpads/
    ├── SP-auth-token-refresh-loop.md
    ├── SP-race-condition-ws-handler.md
    └── resolved/
        └── SP-null-ref-user-service.md
```

File naming: `SP-<kebab-case-issue-name>.md` - The agent proposes the name, the user confirms.

## Inspiration

- [obra/superpowers](https://github.com/obra/superpowers) - systematic-debugging: 4-phase root cause investigation
- [compound-engineering (EveryInc)](https://github.com/EveryInc/compound-engineering-plugin) - each unit of work makes future work easier
- nikiforovall’s `structured-note-taking` - CURRENT_SESSION.md, DECISIONS.md, ADR patterns
- Anthropic context engineering - scratchpad files as persistent memory across sessions

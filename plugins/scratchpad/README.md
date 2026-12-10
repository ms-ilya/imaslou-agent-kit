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


## The problem

AI agents make mistakes during debugging. They try approaches that fail, go in circles, and lose context between sessions. Without a record of what was tried and why it failed, every new session starts from zero.

## The solution

A `.md` file per bug or issue acts as a debugging notebook during investigation, then becomes a clean summary once the fix lands. One command handles everything: `/scratchpad:scratchpad`.

Failed attempts stay visible. They form a map of dead ends so the AI does not repeat them. When the issue is resolved, noise gets stripped and only the solution remains.

## What it does

The skill opens the named or selected scratchpad and reads its current contents. Checking status or switching notes is read-only. On an update, the agent compares findings with the current record and edits the affected sections. An equivalent finding already recorded needs no write. The agent checks for conflicting changes before replacing or moving a file.

### What gets tracked

- Failed approaches - what was tried, what happened, why it is wrong, actual insight
- Edge cases - living checklist that grows into the definition of "done"
- Related files - investigated, changed, root cause
- Architectural decisions - short decision records, expanded into full format when resolved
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
| `/scratchpad:scratchpad resolve` | Confirm with user, then transform into a solution record and move to `resolved/` |
| `/scratchpad:scratchpad abandon` | Confirm with user, mark as dead end, keep as warning |
| `/scratchpad:scratchpad switch` | List active scratchpads, let user pick a different one |

### Resolve transformation

Resolving a scratchpad rewrites it completely:
- All failed approaches are removed (useful insights are saved first)
- The summary retains the confirmed fix and useful lessons. Outstanding tests keep their unchecked state even when the user approves archiving.
- A solution section is populated from the successful fix
- The file moves to `.scratchpads/resolved/`

### Anti-hallucination rules

- Only findings explicitly stated or demonstrated in the conversation are recorded
- Discussed-but-untested hypotheses are NOT failed approaches
- Files mentioned but not opened are NOT "investigated"
- Plan to Fix is user-written only; The agent never auto-populates it
- Root Cause is only populated when conclusively demonstrated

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

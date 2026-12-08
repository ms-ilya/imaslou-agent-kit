# imaslou-agent-kit

Plugins and shared agent skills for **Claude Code and OpenAI Codex**, by Ilya Maslau.

Each plugin can be integrated into either environment. The same workflow files
ship with host-specific marketplace metadata, resource-path guidance and agent
handoffs. Install the complete plugin; copying a single skill folder can leave
its shared references or scripts behind.

Examples below use Claude Code’s `/<plugin>:<skill>` syntax. In Codex select the
installed skill, or type the qualified `$<plugin>:<skill>` name with the same input
and flags. For example, `/design-first:specify export.md` becomes
`$design-first:specify export.md`. Short names below identify picker entries.
Automatic triggers apply only to skills that permit them.

The kit leaves model selection to your host configuration: workers use your
configured subagent default or inherit the active session's model, subject to
the host's routing rules. Plugins do not choose a different model for a role.
You can explicitly request a supported model for a particular task. Existing
reasoning-effort settings and workflow limits are separate from this policy.

## Plugins

### iOS code review

Two plugins for reviewing iOS/Swift code. They differ in what they review and how they do it.

| Plugin | Reviews | Approach | Best for |
|--------|---------|----------|----------|
| [ios-quick-review](./plugins/ios-quick-review) | Uncommitted changes (default), commits, PRs | 8 phases, parallel batches for large diffs | Work-in-progress code, small diffs, scope mapping |
| [ios-comprehensive-review](./plugins/ios-comprehensive-review) | Committed branch/PR history only | 5 specialized agent roles across 4 stages | Large PRs, cross-file analysis, resumable reviews |

`ios-comprehensive-review` uses `git diff base...head` and only sees committed history. Uncommitted or staged changes are not included. To review uncommitted work, use `ios-quick-review` or commit first.

#### [ios-quick-review](./plugins/ios-quick-review)

Step-by-step code review that adjusts depth based on diff size.

- 8 phases: acquire changes, map scope, then review correctness, architecture, naming, dead code, performance and side effects/compliance
- Adapts to diff size: small diffs get a quick combined pass; large diffs are split across parallel agents
- Presents scope before deep analysis; asks for confirmation when the target is ambiguous or the diff is large
- Searches the entire codebase to find every call site for each changed function or variable

**Skills:**

| Skill | Trigger |
|-------|---------|
| `/ios-quick-review:ios-quick-review` | "review my code", "review this commit", "check my changes", "find bugs" |

Auto-triggers only for Swift/iOS codebases.

**Requires:** Swift/iOS codebase. AGENTS.md in project root (optional, for naming/compliance checks)

---

#### [ios-comprehensive-review](./plugins/ios-comprehensive-review)

Multi-agent code review using 5 specialized agent roles across a 4-stage pipeline, with parallel work within stages. Can resume if interrupted.

- Per-file analysis: unused code, force unwraps, memory leaks, threading, Swift Concurrency (`@Sendable`, actor isolation, continuations), naming
- Cross-file analysis: duplicate code, breaking API changes (including deleted functions), design violations with over-engineering check
- Test-aware: reports fewer warnings for test files
- Verified: an independent agent re-reads the code behind every critical and warning finding; what it can disprove is dropped with the reason, what it cannot decide is marked unverified
- Resumable: picks up where it left off if interrupted

**Commands and skills:**

| Skill | Trigger |
|-------|---------|
| `/ios-comprehensive-review:review-all <PR number>` | "Review PR <number>", "Full iOS review for branch developer against main" |
| `/ios-comprehensive-review:review-all --base <branch>` | Review current branch against base |

`/ios-comprehensive-review:review-all` runs all 4 stages in one command with progress tracking.

Individual stage commands for debugging, partial re-runs, or splitting across sessions:

| Command | Stage |
|---------|-------|
| `/ios-comprehensive-review:review-extract <PR number>` | 1. Extract diff and metadata |
| `/ios-comprehensive-review:review-analyze` | 2. Per-file analysis (parallel agents) |
| `/ios-comprehensive-review:review-cross-check` | 3. DRY, breaking changes, SOLID |
| `/ios-comprehensive-review:review-report` | 4. Generate final report |
| `/ios-comprehensive-review:review-cleanup` | Remove intermediate files, keep only report |

**Branch mode:** use `--base <branch>` in place of `<PR number>` in extract commands.

**Requires:** `jq`, `gh` CLI (PR mode), `git` (branch mode)

---

### App Store compliance

#### [appstore-guideline-auditor](./plugins/appstore-guideline-auditor)

Audits a native iOS Xcode project for App Store rejection risks against a checked rule catalogue. Read-only: it modifies nothing that was already in the project and creates exactly one file, its report, and it checks that against a file list taken when the audit starts.

Distinct from the two review plugins above. They ask whether your Swift is good; this asks whether Apple will reject it.

- Every finding carries **two independent grades** — a severity, and how firmly code evidence supports it: `PROVEN` (a file and line, or a required thing confirmed absent), `PROBABLE` (the pattern matched but the finding says *which* context it could not confirm), `MANUAL` (undecidable from code — routed to a checklist, never into the findings list)
- Nothing is dropped for being uncertain; uncertainty is labelled, so a wide net does not cost you a report where a guess and a fact look identical
- **Guideline anchors are checked against retrieved text.** Each run checks that cited numbers exist and are not marked intentionally omitted. This does not verify that a clause's meaning still matches the rule; non-numbered policy requirements are tracked separately
- Resolves Apple's guidelines and policy pages by **search, then fetch**, so a requirement announced after the plugin shipped is still reached. A run that cannot reach them still completes, recording per source whether each citation was verified
- **Every shipping target separately** — ITMS-91053 is evaluated per target by an automated scanner, so a widget extension is a separate product and gets its own privacy-manifest check
- Regional and dated requirements name their storefront/date and source status. Fetched policy pages are marked `retrieved`; the checker does not verify their meaning
- Refuses cross-platform projects by name rather than auditing them badly — Flutter, React Native, Expo, Kotlin Multiplatform, .NET MAUI, Cordova/Ionic, Capacitor, Unity
- **71 rules, derived rather than copied** — merged from 249 named rule topics across four MIT-licensed upstream sources, re-authored with executable detection patterns and re-graded against one severity vocabulary
- **Registers no plugin hooks.** The workflow invokes its audit scripts explicitly; maintainer tooling stays outside the installed package

**Commands:**

| Command | What it does |
|---------|--------------|
| `/appstore-guideline-auditor:appstore-audit [path]` | Audit an Xcode project; `--out <path>` to redirect the report |

**Produces:** `.appstore-audit/report.md` in the audited project — a readiness verdict, findings grouped by target, and an App Store Connect checklist generated from what the scan actually found.

**Reaches the network.** Declared in the skill's `compatibility` field so you learn it before running, not after.

**Works with:** native iOS/Swift Xcode projects only

---

### Planning and specification

#### [design-first](./plugins/design-first)

Install once and choose the output you need. Each skill runs only when you invoke it.
If you previously installed `grill-me` or `feature-spec`, follow the
[Design First upgrade steps](./plugins/design-first/README.md#upgrade-from-grill-me-or-feature-spec).

| Claude Code | Codex prompt | What you get |
|---|---|---|
| `/design-first:grill-me <idea>` | `$design-first:grill-me <idea>` | An in-depth interview, a brief and a readiness verdict. Works outside a repository too. |
| `/design-first:specify <notes or brief>` | `$design-first:specify <notes or brief>` | A feature spec with sources, acceptance scenarios, a decision record and traceability. |
| `/design-first:to-plan <slug>` | `$design-first:to-plan <slug>` | A technical plan and task files with prerequisites, checks and a generated dependency graph. |

Both discovery skills check the available evidence before asking anything.
A supported request can finish with zero questions. If a critical fact is
unavailable, the brief or spec stays provisional and describes how to verify it.

Planning follows the current code through its callers and tests. When a finding
would change promised behavior, you decide. An approved change goes into the
spec before the affected tasks are written. The handoff identifies what can
start, what must wait and which earlier results need revalidation. The regular
coding agent owns implementation and execution results.

Use `--fast` for a short interview, `--resume` to continue a spec or
`--from-spec <path>` to plan from an existing spec. See the
[plugin guide](./plugins/design-first/README.md) for all flags, output paths and validation steps.

---

### Knowledge and context

Plugins for saving project knowledge and debugging notes so they persist across sessions.

#### [memory-bank](./plugins/memory-bank)

Documentation system that records the current state of a project, organized by feature. Every claim is checked against actual source code.

- Creates a structured `memory-bank/` folder with per-feature documentation
- Deep code analysis: architecture, data flow, key types, dependencies, tests
- Accuracy verification: every file path, type name, and behavior description is checked against real code
- Root-level docs: WIKI index, system patterns, tech context, troubleshooting

**Skills:**

| Skill | What it does |
|-------|--------------|
| `/memory-bank:init-memory-bank` | Scan project and create `memory-bank/` with root-level docs |
| `/memory-bank:update-memory-bank <feature>` | Deep-analyze and generate verified feature docs |
| `/memory-bank:update-memory-bank-system` | Refresh root-level docs (architecture, deps, WIKI index) |
| `/memory-bank:add-decision <feature>: <desc>` | Record a technical decision (ADR-style) |
| `/memory-bank:memory-bank` | Navigate the Memory Bank, route to the right sub-skill |

**Works with:** Any language (detects project type automatically; optimized for Swift/iOS)

---

#### [scratchpad](./plugins/scratchpad)

Debugging notebook that saves investigation notes across sessions.

- Creates `.scratchpads/` directory with one markdown file per issue (`SP-<issue-name>.md`)
- Tracks failed attempts, edge cases, related files, and design decisions
- On resolution, cleans up into a solution summary (moved to `resolved/`)
- Re-reads from disk on every call, so multiple concurrent sessions are safe
- Auto-shrinks at 150+ lines to keep AI context usage low

**Skills:**

| Skill | What it does |
|-------|--------------|
| `/scratchpad:scratchpad` | Create new, update existing, resolve, abandon, or switch scratchpads |

Intent is detected from natural language: "resolve", "abandon", "switch." No sub-commands to remember.

**Works with:** Any project

---

### Analysis and decision making

Plugins for in-depth analysis, challenging ideas from multiple angles, and finding root causes.

#### [multi-agent-debate](./plugins/multi-agent-debate)

Multi-agent debate that analyzes topics from genuinely different perspectives.

- Launches independent participants instructed to produce text without tools; host enforcement differs (see the plugin README)
- 10 built-in thinking styles give agents distinct personalities and reasoning patterns
- 3-round debate: Opening Positions, Cross-Examination, Rebuttals (or 2-round quick mode)
- If agents agree too early after Round 1, the panel is reshuffled to force real disagreement
- A neutral Judge delivers a verdict with direct quotes, confidence level, minority opinions, and conditions that would change the answer
- Post-debate options: go deeper, challenge the verdict, add a new agent, or export to markdown

**Skills and agents:**

| Component | Name | Trigger |
|-----------|------|---------|
| Skill | `/multi-agent-debate:multi-agent-debate` | "debate this", "red team", "devil's advocate", "steelman", "argue both sides" |
| Agent | `debate-agent` | Spawned automatically by the skill for each participant |

**Works with:** Any topic; technical decisions, strategies, proposals, tradeoffs

---

#### [root-cause-analysis](./plugins/root-cause-analysis)

Finds the real cause of bugs and incidents using the 5 Whys method and structured reports.

- Guides investigation from observed symptom to actual root cause using the 5 Whys technique
- Groups contributing factors into categories: Code, Data, Infrastructure, Process, People
- 4 phases: understand the symptom, gather evidence, build the 5 Whys chain, then report causes and proposed solutions
- Structured report with timeline, impact, solutions, prevention plan

**Skills:**

| Skill | What it does |
|-------|--------------|
| `/root-cause-analysis:root-cause-analysis` | Guided analysis with 5 Whys, fishbone diagram, and RCA report |

**Works with:** Any project; production incidents, repeated bugs, performance issues, post-incident reviews

---

### Writing and editing

#### [humanizer](./plugins/humanizer)

Rewrites prose for natural phrasing, clear structure and a consistent voice while preserving meaning. Supports full rewrites, light edits, scoped file changes and read-only style audits.

- 23 contextual review prompts: 8 Tier 1 and 15 Tier 2 patterns; ordinary words, punctuation and sentence lengths are not defects on their own
- Full rewrites retain the complete source, a compact reader/genre/register brief and selective exact anchors, then recompose connected facts; light and scoped requests retain their boundaries
- Explicit English/Russian guidance and conditional supplied-sample matching; no fabricated persona, imported sample facts or forced casualness
- Independent-judge attempts for sources over 2,000 words, structural or semantic risk, mixed languages, explicit requests or unresolved meaning; unavailable review is disclosed
- Acceptance follows fidelity, quality and finding severity; optional scores are descriptive. Unresolved meaning blocks delivery
- Hard checks cover attribution, uncertainty, numbers, relationships, protected content and scope; at most two self-revisions, one correction after an independent REVISE and two judge attempts
- A bundled Python standard-library keeper retains every new candidate and actual report, blocks known hard-failure judging and freezes reservations after PASS; read-only inspection checks source/export identity without model or detector calls

**Skills and agents:**

| Component | Name | Trigger |
|-----------|------|---------|
| Skill | `/humanizer:humanizer` | "humanize this", "de-slop", "sounds like AI", "too robotic", "reads like ChatGPT", "make it sound natural" |
| Agent | `judge` | Independent editorial and source-fidelity review when required by length, risk, uncertainty or explicit request |

**Works with:** English and Russian prose, including newsletters, documentation, emails and mixed-language files. Other languages receive conservative editing with disclosed limits. Detector passage and human authorship are not guaranteed.

Human writing quality and reviewer consistency still require evaluation.
See the [validation guide](docs/humanizer-validation/README.md) for coverage and limits.

---

## Installation

### Codex

With a plugin-capable Codex CLI, run in your terminal:

```sh
codex plugin marketplace add ms-ilya/imaslou-agent-kit
codex plugin add <plugin-name>@imaslou-agent-kit
```

For a local checkout, use its absolute path instead of the GitHub identifier:

```sh
codex plugin marketplace add /absolute/path/to/imaslou-agent-kit
```

Use `codex plugin list --marketplace imaslou-agent-kit` to inspect the catalog,
or `/plugins` inside the Codex CLI to browse it. Start a new session after
installing. Desktop marketplace controls vary by version; the repository also
ships `.agents/plugins/marketplace.json` for hosts that discover repo catalogs.
This repository is a custom marketplace, not a listing in OpenAI’s public directory.

Install any of the nine plugins listed above and select the skill in the picker.
For Design First, look for `$grill-me`, `$specify` or `$to-plan`. In typed CLI
prompts, include the package name, for example `$design-first:specify <idea>`.
Explicit-only skills keep that policy in Codex through `agents/openai.yaml`.

The scripts need a Unix shell (macOS, Linux or WSL). `design-first` and the App
Store auditor need Python 3; Humanizer's local retention helper needs Python 3.9+.
Comprehensive reviews need `jq` and Git, plus
an authenticated `gh` for PRs. Independent critics and debate participants need
subagent support. Without it, skills disclose reduced coverage or self-review.
Model selection follows your host configuration in both environments. Claude's
automatic skill hooks do not carry over: Codex runs the Design First validators
explicitly.

See [runtime conventions](docs/runtime.md) for the host mapping and
[compatibility and validation](docs/compatibility.md) for maintainer checks.
The packaging follows [OpenAI’s plugin documentation](https://developers.openai.com/plugins/build/plugins).

### Claude Code

Use the [Claude Code CLI](https://code.claude.com/docs/en/overview) or the
[VS Code extension](https://code.claude.com/docs/en/vs-code).
Sign in before installing.

#### In a Claude Code session

Add the marketplace once, then open the plugin you want and choose an
installation scope. For a local checkout, replace the GitHub identifier with
the absolute path to the repository.

```text
/plugin marketplace add ms-ilya/imaslou-agent-kit
/plugin install design-first@imaslou-agent-kit
```

In VS Code, type `/plugins` in the Claude Code panel. Add
`ms-ilya/imaslou-agent-kit` under **Marketplaces**, then find the plugin
under **Plugins** and select **Install**.

#### From a terminal

```sh
claude plugin marketplace add ms-ilya/imaslou-agent-kit
claude plugin install design-first@imaslou-agent-kit --scope user
```

For a team install, use `--scope project` and commit the project settings.
Each collaborator still needs to install the plugin locally.
Run `/reload-plugins` in an open session or start a new one.
See [Claude Code’s installation guide](https://code.claude.com/docs/en/plugins/install)
for other environments.

#### Commands inside Claude Code

| Plugin name | Install command |
|-------------|----------------|
| `ios-quick-review` | `/plugin install ios-quick-review@imaslou-agent-kit` |
| `ios-comprehensive-review` | `/plugin install ios-comprehensive-review@imaslou-agent-kit` |
| `memory-bank` | `/plugin install memory-bank@imaslou-agent-kit` |
| `scratchpad` | `/plugin install scratchpad@imaslou-agent-kit` |
| `multi-agent-debate` | `/plugin install multi-agent-debate@imaslou-agent-kit` |
| `root-cause-analysis` | `/plugin install root-cause-analysis@imaslou-agent-kit` |
| `humanizer` | `/plugin install humanizer@imaslou-agent-kit` |
| `design-first` | `/plugin install design-first@imaslou-agent-kit` |
| `appstore-guideline-auditor` | `/plugin install appstore-guideline-auditor@imaslou-agent-kit` |

#### Managing plugins inside Claude Code

```text
# Open the interactive plugin manager
/plugin

# List marketplaces
/plugin marketplace list

# Disable a plugin without uninstalling
/plugin disable <plugin-name>@imaslou-agent-kit

# Re-enable a disabled plugin
/plugin enable <plugin-name>@imaslou-agent-kit

# Uninstall a plugin
/plugin uninstall <plugin-name>@imaslou-agent-kit

# Update marketplace listings
/plugin marketplace update imaslou-agent-kit

# Reload after changes
/reload-plugins
```

#### Scopes

| Scope | File | Use case |
|-------|------|----------|
| `user` (default) | `~/.claude/settings.json` | Personal — all projects |
| `project` | `.claude/settings.json` | Team — shared via git |
| `local` | `.claude/settings.local.json` | Personal — this project only (gitignored) |

## License

[MIT](./LICENSE)

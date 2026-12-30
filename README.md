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
| [ios-quick-review](./plugins/ios-quick-review) | Uncommitted changes (default), commits, PRs | Review the diff and trace affected behavior into callers | Work in progress and focused reviews |
| [ios-comprehensive-review](./plugins/ios-comprehensive-review) | Committed branch/PR history only | Four resumable stages with specialist and independent checks | Large PRs and cross-file analysis |

`ios-comprehensive-review` uses `git diff base...head` and only sees committed history. Uncommitted or staged changes are not included. To review uncommitted work, use `ios-quick-review` or commit first.

#### [ios-quick-review](./plugins/ios-quick-review)

Reviews the requested diff for actionable issues. It traces changed contracts to the callers they affect, checks Swift-specific behavior against the target's settings, and reports each finding once. Ambiguous targets are clarified before analysis.

**Skills:**

| Skill | Trigger |
|-------|---------|
| `/ios-quick-review:ios-quick-review` | "review my code", "review this commit", "check my changes", "find bugs" |

Auto-triggers only for Swift/iOS codebases.

**Requires:** Swift/iOS codebase. AGENTS.md in project root (optional, for naming/compliance checks)

---

#### [ios-comprehensive-review](./plugins/ios-comprehensive-review)

Four resumable stages extract the committed diff, review files, trace cross-file effects and verify findings. The full command uses the same stage instructions as the standalone commands.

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

`/ios-comprehensive-review:review-all` runs all four stages and resumes matching captured results after an interruption.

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

### Mobile localization

#### [mobile-localization](./plugins/mobile-localization)

Review iOS copy, translate new strings and audit existing translations in Russian, US English, German, French, Spanish (Spain) and Brazilian Portuguese. The plugin checks Xcode string catalogs (`.xcstrings`) and legacy `.strings` and `.stringsdict` tables, including named arguments and plural forms.

| Task | Claude Code | Codex |
|---|---|---|
| Preview Russian text expansion without interrupting a review | `/mobile-localization:validate ./App --source en --target ru --pseudo --preview` | `$mobile-localization:validate ./App --source en --target ru --pseudo --preview` |
| Audit existing translations with independent reviewers | `/mobile-localization:audit ./App --depth full` | `$mobile-localization:audit ./App --depth full` |
| Review the source and propose French translations for one folder | `/mobile-localization:localize-all ./App --resource Resources --target fr` | `$mobile-localization:localize-all ./App --resource Resources --target fr` |

Open `./App/.mobile-localization/validate-report.md` for the preview or `report.md` in the same folder for the active review. Only `apply` writes explicitly approved translations. See the [six skills and examples](./plugins/mobile-localization/README.md#choose-a-task) and [how to resume or combine reviews](./plugins/mobile-localization/README.md#resume-or-combine-reviews).

---

### App Store compliance

#### [appstore-guideline-auditor](./plugins/appstore-guideline-auditor)

Audits a native iOS Xcode project for App Store rejection risks against a checked rule catalogue. Read-only: it modifies nothing that was already in the project and creates exactly one file, its report, and it checks that against a file list taken when the audit starts.

Distinct from the two review plugins above. They ask whether your Swift is good; this asks whether Apple will reject it.

- Every finding carries **two independent grades** — a severity, and how firmly code evidence supports it: `PROVEN` (a file and line, or a required thing confirmed absent), `PROBABLE` (the pattern matched but the finding says *which* context it could not confirm), `MANUAL` (undecidable from code — routed to a checklist, never into the findings list)
- Nothing is dropped for being uncertain; uncertainty is labelled, so a wide net does not cost you a report where a guess and a fact look identical
- **Guideline anchors are checked against retrieved text.** Each run checks that cited numbers exist and are not marked intentionally omitted. This does not verify that a clause's meaning still matches the rule; non-numbered policy requirements are tracked separately
- Reads Apple’s current guidelines directly and searches for relevant policy updates. The checker accepts Apple's HTML and numbered Markdown. Offline reports label citations unverified.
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

Records the observed state of a project by feature and keeps maintainer plans and decisions identifiable.

- Creates a structured `memory-bank/` folder with per-feature documentation
- Deep code analysis: architecture, data flow, key types, dependencies, tests
- Verify paths, types and behavior against current code. Reuse an observation across documents while the evidence still applies.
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
- Updates the selected journal against its current disk contents and preserves existing investigation history.
- Records outstanding checks as pending, including when the user explicitly agrees to archive them.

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

Compare independent opinions on a decision and see which evidence supports the recommendation.

- Two or more participants assess the same question independently. Each gets a different lens and can reach the same conclusion.
- When a disagreement could change the decision, Quick allows up to one targeted exchange and Full allows up to two. Either can finish after the openings.
- The Judge explains the recommendation, confidence, any material dissent, and what would change the answer.
- Ask to explore an open question, challenge the verdict, add a perspective, or export the actual debate to Markdown.

**Skills and agents**

| Component | Name | Trigger |
|-----------|------|---------|
| Skill | `/multi-agent-debate:multi-agent-debate` | "debate this", "red team", "devil's advocate", "steelman", "argue both sides" |
| Agent | `debate-agent` | Spawned automatically by the skill for each participant |

**Works with** technical decisions, strategies, proposals and tradeoffs.

---

#### [root-cause-analysis](./plugins/root-cause-analysis)

Investigates why bugs and incidents happened and shows which observations support each conclusion.

- Tests plausible causes against the affected code path, incident evidence and relevant changes
- Distinguishes established causes from open hypotheses and names the check that could resolve an uncertainty
- Recommends mitigation for the observed impact and remediation for the supported cause

**Skills:**

| Skill | What it does |
|-------|--------------|
| `/root-cause-analysis:root-cause-analysis` | Quick investigations return inline findings. Standard and Full investigations write a report, including a partial report when a material cause remains unresolved. |

**Works with** production incidents, recurring bugs, performance regressions and post-incident reviews in any project.

---

### Writing and editing

#### [humanizer](./plugins/humanizer)

Rewrites prose for natural phrasing, clear structure and a consistent voice while preserving meaning. Supports full rewrites, light edits, scoped file changes and read-only style audits.

- Routine inline edits go directly from source to draft. A full rewrite can reshape connected prose, and a light pass stays local. Both compare the final text with the original for meaning, voice and exact protected text.
- English and Russian retain their own idiom and register. Supplied samples guide expression. The pattern catalog and language references are available for concrete editorial questions.
- Independent review applies on request, for an anchored material question about interpretation, or when equivalence remains uncertain after comparison. Unresolved fidelity blocks delivery of the affected text.
- File writes and edits needing recorded coverage retain source and candidate bytes, scope maps and reviews. Write-back checks the destination for concurrent changes and verifies the exact selected bytes.

**Skills and agents:**

| Component | Name | Trigger |
|-----------|------|---------|
| Skill | `/humanizer:humanizer` | "humanize this", "de-slop", "sounds like AI", "too robotic", "reads like ChatGPT", "make it sound natural" |
| Agent | `judge` | Independent comparison for a consequential meaning or voice question, or on explicit request |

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

To update an installed plugin from GitHub, refresh the marketplace snapshot and install the new version.

```sh
codex plugin marketplace upgrade imaslou-agent-kit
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

Install any of the ten plugins listed above and select the skill in the picker.
For Design First, look for `$grill-me`, `$specify` or `$to-plan`. In typed CLI
prompts, include the package name, for example `$design-first:specify <idea>`.
Explicit-only skills keep that policy in Codex through `agents/openai.yaml`.

The scripts need a Unix shell (macOS, Linux or WSL). `design-first` and the App
Store auditor need Python 3. Humanizer and Mobile Localization need Python 3.9+.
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
| `mobile-localization` | `/plugin install mobile-localization@imaslou-agent-kit` |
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

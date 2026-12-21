# iOS comprehensive review plugin

Works in **Claude Code and Codex**. Install the complete plugin so its skills,
references, scripts and agent instructions stay together.

## Installation and invocation

**Claude Code** (inside the Claude Code prompt):

```text
/plugin marketplace add ms-ilya/imaslou-agent-kit
/plugin install ios-comprehensive-review@imaslou-agent-kit
```

**Codex** (in a terminal with a plugin-capable Codex CLI):

```sh
codex plugin marketplace add ms-ilya/imaslou-agent-kit
codex plugin add ios-comprehensive-review@imaslou-agent-kit
```

Start a new session after installation. In Claude Code, use
`/ios-comprehensive-review:review-all`. In Codex, select `$review-all` in the
picker or type `$ios-comprehensive-review:review-all` in your prompt. For the
skill examples below, replace the leading `/` with `$` in Codex and keep the
same input and flags. Natural language triggers apply only to skills that
allow automatic invocation.
See the bundled [runtime conventions](references/runtime.md) for tool and subagent differences.

Model selection follows your host configuration, including subagent defaults.
The plugin supplies no model override; workers normally inherit the active
session's model when no host override applies. You can request a supported
model explicitly.

Independent agent stages require host subagent support. Runs with limited
delegation report that limitation.

Requires Bash, `jq` and Git; PR mode also needs an authenticated `gh` CLI. Use
macOS, Linux or WSL. The individual stage skills require explicit invocation.


Multi-agent code review for iOS/Swift projects. Four resumable stages extract the committed change, review affected files and cross-file behavior, and verify consequential findings. Related files can share a reviewer. Specialist roles investigate concrete questions about duplication, compatibility or coupling.

What it checks:
- Per-file: force unwraps, memory leaks, threading, Swift Concurrency (`@Sendable`, actor isolation, continuations), unused code, naming
- Cross-file: duplicate code, breaking API changes (including deleted functions), design violations, over-engineering
- Test-aware: fewer warnings for test files (force unwraps, naming)
- Verification covers critical and warning findings. An independent reviewer can confirm, refute or leave a finding uncertain. The report lists refuted findings with reasons under "Dropped by verification". Uncertain findings and those still awaiting a verdict remain visible as unverified.
- Resumable: picks up where it left off if interrupted

**When to use this vs `ios-quick-review`:** This plugin targets large PRs and branch reviews requiring parallel analysis, cross-file checks (duplicates, breaking changes, design issues), and resumability. `ios-quick-review` fits smaller changes where detailed per-file checks (performance, side effects, compliance) and scope confirmation matter more.


## Commands and skills

### Full review (recommended; single command)

```
/ios-comprehensive-review:review-all <PR number>
/ios-comprehensive-review:review-all --base main
/ios-comprehensive-review:review-all --base main --branch feature
```

Runs all 4 stages automatically: extract, analyze, cross-check, report.

| Command | What it does |
|---------|--------------|
| `/ios-comprehensive-review:review-all <PR number>` | Review a specific PR |
| `/ios-comprehensive-review:review-all --base <branch>` | Review current branch against base |
| `/ios-comprehensive-review:review-all --base <branch> --branch <branch>` | Review a specific branch against base |

### Stage-by-stage commands (for debugging, partial re-runs, or splitting across sessions)

Run individual stages to split work across sessions or re-run one stage:

```
/ios-comprehensive-review:review-extract <PR number>       # Stage 1: fetch diff and metadata
/ios-comprehensive-review:review-analyze                   # Stage 2: per-file analysis (parallel agents)
/ios-comprehensive-review:review-cross-check               # Stage 3: DRY, breaking changes, SOLID
/ios-comprehensive-review:review-report                    # Stage 4: verify findings, build final report
/ios-comprehensive-review:review-cleanup                   # Remove intermediate files, keep only report
```

| Command | Stage | Description |
|---------|-------|-------------|
| `/ios-comprehensive-review:review-extract <PR number>` | 1. Extract | Fetch diff, parse changed files, symbols, signature changes |
| `/ios-comprehensive-review:review-extract --base <branch>` | 1. Extract | Same, but from branch diff instead of PR |
| `/ios-comprehensive-review:review-analyze` | 2. Analyze | Per-file review: style, unused code, threading, memory, safety |
| `/ios-comprehensive-review:review-cross-check` | 3. Cross-check | Cross-file: DRY violations, breaking API changes, SOLID issues |
| `/ios-comprehensive-review:review-report` | 4. Report | Verify critical and warning findings, then build the final markdown report |
| `/ios-comprehensive-review:review-cleanup` | Cleanup | Remove intermediate files, keep only the final report |

Stages 2-4 depend on stage 1 (they read from `.ios-review-temp/pr-context.json`). Re-running a stage can reuse completed results for the same captured revisions. Run `/ios-comprehensive-review:review-cleanup` after the report to remove temporary JSON files.

## Architecture

Five agent roles, with work parallelized within the relevant stages:

| Agent | Focus |
|-------|-------|
| `file-analyzer` | Per-file: style, unused code, safety, threading, Swift Concurrency |
| `dry-analyzer` | Cross-file: duplicate function detection |
| `breaking-analyzer` | Cross-file: breaking API changes + deleted functions + affected callers |
| `solid-analyzer` | Cross-file: design principle violations, over-engineering |
| `finding-verifier` | Re-read the code behind every critical and warning finding and record a verdict |

All five roles leave model selection to the host. The verifier's independence
comes from a fresh context and its own code inspection.

## Output

- Final report: `.ios-review-temp/ios-review-report.md`
- A complete full run removes its intermediate artifacts. A partial run keeps them for resumption. Manual cleanup preserves the final report, prior-run archives and unrelated files.

## Resumption

If interrupted, re-run the same full command. It reuses completed results when the requested target and both commit IDs match and the captured patch and context pass their checksums. If either revision changed, or an older run has no revision record, extraction starts fresh. The extractor saves the previous report and intermediate artifacts together under `.ios-review-temp/previous-review.*` and prints the archive path. A failed fetch keeps the earlier snapshot intact. If a partial write or unrelated file occupies a reserved output path, the review identifies the collision so you can move that file before retrying. Each checkout has one review directory. Use separate checkouts for simultaneous reviews of different targets. To start fresh explicitly, run `review-extract` with the target.

## Git state and prerequisites

This plugin only reviews **committed** changes. Each mode interacts with git state differently.

### PR mode (`/ios-comprehensive-review:review-all <PR number>`)

Fetches the diff from GitHub via `gh pr diff` and records its base and head commit IDs. Reviewers use the captured hunks and source at the reviewed commit. When that source cannot be read from the local checkout or the PR, the report identifies the missing coverage.

**Requires:** `gh` CLI authenticated and the PR must exist in the current repo's remote.

### Branch mode (`/ios-comprehensive-review:review-all --base <branch>`)

Uses `git diff <base>...<head>` (three-dot diff) to compare commits between two branches.

| Scenario | What happens |
|----------|-------------|
| Feature branch with commits ahead of `--base` | Works - reviews all committed changes |
| `--base main --branch feature` from any branch | Works - explicitly targets the right branches |
| On `main`, run `--base main` | **Empty diff** - comparing main to itself, 0 findings |
| Feature branch with only uncommitted/staged changes | **Empty diff** - uncommitted changes are not included |
| `--base` branch doesn't exist locally | **git error** - the base branch must be reachable |

Branch mode compares **committed code only**, not unsaved changes. To review uncommitted work, commit first or use `ios-quick-review` instead.

### When to use which plugin

| Your situation | Use |
|----------------|-----|
| Uncommitted/staged changes you want reviewed | `ios-quick-review` (reviews working tree by default) |
| Feature branch with commits ready for PR | `ios-comprehensive-review --base main` |
| Open PR on GitHub | `ios-comprehensive-review <PR number>` |
| Specific commit to review | `ios-quick-review <commit SHA>` |

### Requirements

- `jq` for JSON processing (`brew install jq`)
- GitHub CLI (`gh`) authenticated - PR mode only
- `git` - branch mode only
- Swift files in diff

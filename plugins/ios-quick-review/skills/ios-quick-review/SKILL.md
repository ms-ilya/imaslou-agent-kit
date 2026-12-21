---
name: ios-quick-review
description: >-
  Review Swift/iOS working-tree changes, a commit, or a pull request. Use for
  code review, diff checks and finding regressions in Swift projects. For a
  resumable comprehensive branch or PR audit, use ios-comprehensive-review.
allowed-tools: Read, Write, Grep, Glob, Agent, AskUserQuestion, Bash(gh pr diff *), Bash(gh pr view *)
---

# iOS Quick Review

Review the requested change and report each distinct issue it introduces. Leave source files and Git state untouched. Follow [runtime conventions](../../references/runtime.md) when resolving tools or delegating.

## Establish the target

- **Working tree** (default). Use `git status --short --untracked-files=all` and `git diff HEAD` for staged and unstaged changes. Read untracked source files as additions. For an initial repository without a HEAD commit, inspect the index, working tree and untracked files.
- **Commit.** Inspect the named commit against its first parent, or the empty tree for a root commit. Use that revision for source and caller evidence.
- **PR.** Review the requested PR at a specific base and head revision. Use their three-dot Git diff when available, or check that the PR refs stayed the same across `gh pr diff`. If they moved, obtain a matching diff before citing code. When the local tree differs, inspect source at the reviewed commit through Git or the PR. Disclose inaccessible context.
- An empty diff and untracked set can establish a clean tree. A missing ref, failed fetch or unreadable file means missing coverage. Clarify a materially ambiguous target or a scope unexpectedly wider than requested. An explicit whole-PR request covers its files.
- Apply the repository instructions that govern the changed files, including its CLAUDE.md conventions where applicable. Use instructions already in context.

## Review the change in context

Read changed hunks, including removals and enough surrounding code to establish the behavior before and after. Cover every changed Swift file. Check related plist, storyboard, strings and other resources where the change depends on them. Trace the relevant callers, conformances, overrides, persisted data and tests when the change affects a contract or depends on an assumption. Follow unchanged callers that can demonstrate a regression. Local wording or a private implementation detail usually needs little tracing.

Follow the risks in the diff. Consider correctness and failure handling, architecture and duplication, naming and project rules, dead code, performance, and side effects together. Report a style or design issue when you can identify its cost or the applicable convention. For Swift/iOS changes consider:

- Reachable nil or empty input, unchecked indices, changed defaults, hidden mutations and swallowed failures. Check the guard or caller that might make a suspicious operation safe.
- Actor reentrancy across suspension, cancellation, and where UI work actually runs. Check the target's compiler, default isolation and relevant build settings before making a version-dependent claim.
- Ownership of stored closures, subscriptions, timers and long-lived tasks, and their actual cancellation or release path. Follow both sides of a suspected cycle.
- SwiftUI identity across reorderings, view construction side effects and observable reads during body evaluation, including synchronous helpers. Confirm the affected view actually depends on the state.
- Repeated I/O or work in a hot path, protocol/API compatibility and effects on an unchanged caller. Link the concern to a concrete execution path.

Reuse diff, source and caller evidence from the reviewed snapshot. Reopen a location when context, line, revision or claim is in doubt. If independent files or traces justify parallel work, give each worker a distinct scope and collect the supporting source locations. Resolve conflicts against the actual code.

## Report

Lead with findings in impact order. Report each distinct failure once.
Use the narrowest file and line range, then name the symbol.
State the trigger, observed or reachable effect and practical correction.
Keep affected callers with the finding. Keep separate failures distinct.

| Severity | Use for | Include |
|---|---|---|
| CRITICAL | Reachable crash, data loss or serious security impact | Relevant source excerpt and caller evidence |
| MAJOR | User-visible incorrect behavior or a consequential race or leak | Relevant source excerpt and caller evidence |
| MINOR | Concrete maintainability cost | A brief explanation of the cost |
| NIT | Small style issue | The applicable convention or cost |

If a guard excludes the trigger, drop that suspicion. If evidence is missing,
state the question or coverage gap separately. If no actionable issue remains,
name the target reviewed and any material limitation.

Present the findings once. For 20 or more, also save the full report as
`code-review-YYYY-MM-DD.md` in the project root unless the user requested chat only.
If the path is occupied, use an unused numbered suffix. Return the actual path.
Leave the code unchanged. Do not post to the PR.

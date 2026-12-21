---
name: review-cross-check
description: Use for standalone cross-file checks of captured Swift changes in review-all. Trace duplication, contract breaks and design problems.
disable-model-invocation: true
allowed-tools:
  - Read
  - Agent
  - Bash(jq *)
---

# Check cross-file consequences

Use the [runtime conventions](../../references/runtime.md) for roles. Load `pr-context.json`, the matching `target.diff` and available per-file evidence from this run. A standalone call requires valid context in a local review directory. Stop if the directory or context is a symlink. Inspect the diff as well as extracted symbols, since multiline declarations and deletion-only changes can escape the index.

Choose work by the change it can establish. Cover these questions where applicable, reusing valid outputs from the same target:

| Role and output | Evidence to investigate |
|---|---|
| `breaking-analyzer` → `breaking-analysis.json` | Changed or deleted APIs, protocol requirements, persisted models or decoding contracts. Trace the old contract into callers or stored data. |
| `dry-analyzer` → `dry-analysis.json` | An introduced implementation may duplicate existing nontrivial behavior. Use a scoped search for the underlying operation, then compare semantics in both bodies. |
| `solid-analyzer` → `solid-analysis.json` | A changed responsibility or dependency may force unrelated consumers to change, introduce coupling, or hide failed work. Identify the affected consumer or behavior. |

Pass the relevant functions, types, signatures, diff and source at the reviewed revision. A routine declaration or name alone does not require three new agents. When a check has a concrete lead, delegate the independent investigations that add coverage, or perform the applicable role directly if delegation is unavailable and disclose that. If an earlier result already establishes the issue, carry it forward once. Keep the existing output filenames and `agent/status/findings` format for investigations performed. Report the reason for an inapplicable check or any missing coverage.

For direct and delegated checks, name the affected caller, contract or
duplicated behavior and its consequence in `issue`. Cite both sides of the
relationship in `evidence`.
If a correction is supported, give it once in `fix`.
Keep distinct effects identifiable even at the same file and line.

Use an absent output path or reuse the matching role's completed result. If a reserved path is occupied by a symlink, an unrecognized file or ambiguous partial output, preserve it and report that check as incomplete. For standalone use, give the status of each cross-file check and point to `review-report`.

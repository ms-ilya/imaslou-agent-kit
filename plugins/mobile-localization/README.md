# Mobile Localization

Use Claude Code or Codex to review iOS copy, translate strings and check existing translations. Start with `validate --preview` for an offline technical check or `audit` for a language review. **Only `apply` writes approved translations to app resources.**

## Install

Install the whole plugin so all six skills can share the language profiles, worker roles and scripts. To install from a local checkout, replace `ms-ilya/imaslou-agent-kit` in the marketplace command with the absolute path to the repository root.

**Codex CLI**

```sh
codex plugin marketplace add ms-ilya/imaslou-agent-kit
codex plugin add mobile-localization@imaslou-agent-kit
```

**Claude Code session**

```text
/plugin marketplace add ms-ilya/imaslou-agent-kit
/plugin install mobile-localization@imaslou-agent-kit
```

Start a new session. Workers follow your [host settings](references/runtime.md).

Local checks use Python 3.9+ on macOS, Linux or WSL and require no third-party packages, network access or MCP server. Your host handles language work. Full audits and high-impact decisions such as prices, consent and data loss require independent reviewers. A single agent can report self-review and leave those decisions open.

## Choose a task

Enter these requests in Codex. For Claude Code, use the same arguments with a leading slash, for example `/mobile-localization:audit ./App --depth full`.

| Codex request | What you get |
|---|---|
| `$mobile-localization:validate ./App --resource Resources --target ru --pseudo --preview` | Check Russian resources and preview text expansion without replacing open review packets. |
| `$mobile-localization:ux-review ./App --key signup.error` | Trace the source copy across its callers and suggest improvements to the action or recovery message. |
| `$mobile-localization:audit ./App --depth full --target ru --target de` | Independently assess current Russian and German translations and list proposed corrections separately. |
| `$mobile-localization:translate ./App --source en --target es --key library.title` | Propose a Spanish translation for one English label, using its screen and caller context. |
| `$mobile-localization:localize-all ./App --resource Resources --target fr --target pt-BR` | Review the source, coordinate two languages and reconcile the results. Stop with proposals. |
| `$mobile-localization:apply ./App` followed by a [specific selection](#review-and-apply) | Preview the selected edits and write them only with explicit approval. |

Standard is the default depth. Use `--depth quick` for a few low-risk strings. For a release audit, use `--depth full`, omit `--key` and verify the included files and languages.

## Set up the project

- **Scope.** Choose a root that includes both resources and their callers. Use `--resource Resources` to scan only `./App/Resources` while keeping the rest of `./App` available for context. Repeat the flag for additional files or directories. These paths replace the configured `resources` list for this run. Without a selection the scan can include backup catalogs, even in hidden folders.
- **Languages.** A catalog normally supplies its own source. For legacy tables, pass the development language with `--source`. Use `--target` for each requested language, including new ones. Without that flag the plugin uses configured targets, then falls back to discovered languages. Match resource tags exactly. For example, `de` selects `de.lproj` and `de-DE` selects `de-DE.lproj`.
- **Project knowledge.** For a shared glossary, style or caller evidence, adapt the [example](references/project.example.json) into `mobile-localization.json` in the project root. Replace the sample paths and identity. Use [project settings](references/project.md) to declare inflected terms, number roles, layout risks and short and long sample values.

Use the [UX criteria](references/ux.md) and [linguistic rubric](references/lqa.md) when reviewing copy. Editorial profiles cover [Russian](references/locales/ru-RU.md), [US English](references/locales/en-US.md), [German](references/locales/de-DE.md), [French](references/locales/fr-FR.md), [Spanish (Spain)](references/locales/es-ES.md) and [Brazilian Portuguese](references/locales/pt-BR.md).

## Workspace and cleanup

The six skills use in-memory discovery and stream packet data to the CLI. One lead owns the active journal. Keep the task ID from the handoff to resume an interrupted run. Use an inline preview or a separate working copy for independent conversations.

The final report automatically removes verified temporary discovery files for its task and retires completed neutral review handoffs. Open packets, holds, pending proposals, decisions and the write history survive. User inputs, edited files and files from earlier versions without ownership records are preserved. See [task lifecycle](references/commands.md#task-lifecycle) for CLI usage and recovery.

## Read the results

Keep the private `.mobile-localization/` directory out of version control and app bundles. It holds one SQLite journal and the latest reports. Use the paths returned by the CLI if a name is occupied. The report includes cumulative created, removed and remaining workspace bytes.

| Run | Summary | Scope, counts and open batches | Individual strings and evidence |
|---|---|---|---|
| Active review | `report.md` | `report.json` | `results.jsonl` |
| Technical check with `--preview` | `validate-report.md` | `validate-report.json` | `validate-results.jsonl` |
| Explicit discovery with `--preview` | `preview-report.md` | `preview-report.json` | `preview-results.jsonl` |

Read `axes.technical` and `axes.linguistic` separately. A clean validation reports `passed` and `not-checked`, with the combined `gate` still `incomplete`. Only Full `audit` or `localize-all` can return `technical-and-linguistic-checks-passed`. A reviewed proposal leaves the current translation unconfirmed until the matching text is in the resources.

Check `unchecked_files` before interpreting coverage. The queues separate missing translations in new locales from defects in existing text. With `--pseudo`, the per-string file includes a `pseudo` preview. Verify [layout risks on a device](references/ux.md#check-the-result-on-a-device-when-available) using realistic values.

## Resume or combine reviews

Repeat the same request with the original scope and task ID to resume. Omit `--recheck` unless you intend to reopen specific keys. For longer strings, reduce the batch size with `--batch-size 12`.

An ordinary scan replaces open packets and invalidates previous write selections. It retains matching language decisions when only the Xcode translation state changes. Changes to source text, evidence, glossary or applicable rules can reopen work. Check `recheck_reasons` on reopened rows.

- **One working copy.** One [lead](references/workflow.md) assigns distinct [packet numbers](references/commands.md#process-packets) by locale and records the results. A [shared source question](references/commands.md#shared-source-questions) suspends affected translations across languages.
- **Separate working copies.** Set the same unique `project_id` and preserve relative resource paths. [Compare exported decisions](references/commands.md#separate-working-copies) in the lead project before accepting matches. Resolve conflicts locally. Keep each SQLite journal in its own copy.
- **After an update.** Rescan before continuing. Inspect open questions and high-risk items. A [fresh independent review](references/commands.md#isolated-review) must cover the exact candidate and its review ID, with confirmed isolation. Repeat exposed or uncertain assessments in a clean session.

## Review and apply

First ask for a preview of a reviewed proposal. Identify the file, locale, key, variant and proposed text.

```text
$mobile-localization:apply ./App
Preview only the French (fr) translation of library.title in
Resources/Localizable.xcstrings. It has no variants. Show the change to
“Bibliothèque” and any warnings. Do not write yet.
```

Check the preview, then explicitly approve the exact edits you want. Approve a sentence and any dependent plural edits together. If inputs changed, rescan and review the new selection. Writes are atomic per file. After an interruption inspect the diff before approving the remainder. See [selection and verification](references/commands.md#apply-selected-changes).

## Technical scope

The [Apple adapters](references/formats.md) support `.xcstrings` version 1.0 and legacy tables in `.lproj` folders (quoted or XML `.strings` and plural XML `.stringsdict`). They preserve existing translation states. New catalog units use `machine_translated`. Stale and excluded catalog entries with translations receive technical checks only. Use Xcode for new plural dictionaries, new variable definitions and complex mappings between legacy formats.

[Technical checks](references/checks.md) cover key parity, named arguments such as `%(count)lld`, positional arguments, plural and device variants, inline markup, protected values and expansion risk. ICU MessageFormat, Android, Flutter ARB, React Native and arbitrary JSON are unsupported. Verify build membership, generated Swift symbols, layout and accessibility in the product.

For an offline check from the plugin directory, replace `/path/to/App` and the relative resource path with your own.

```sh
python3 -B scripts/localize.py scan /path/to/App --mode validate --preview --resource Resources --source en --target ru --pseudo
```

Exit 0 means the command completed without reporting blockers. Exit 1 means blockers remain, even if selected writes succeeded. Exit 2 indicates invalid input, changed state or an execution error. See the [CLI reference](references/commands.md) for all operations and the [verification guide](https://github.com/ms-ilya/imaslou-agent-kit/tree/main/docs/mobile-localization) for sources, licenses and tests.

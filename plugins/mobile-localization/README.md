# Mobile Localization

Use Claude Code or Codex to review iOS copy, translate strings and check existing translations. Start with `audit` for language and technical findings or `validate` for an offline resource check. **Only `apply` changes the app’s localization files.**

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

Start a new session. Select the skill in Codex or type its qualified name. In Claude Code replace the leading `$` with `/`. Workers follow your [host settings](references/runtime.md).

Local checks use Python 3.9+ on macOS, Linux or WSL and require no third-party packages, network access or MCP server. Your host handles language work. Full audits and high-impact decisions such as prices, consent and data loss require independent reviewers. A single agent can report self-review and leave those decisions open.

## Choose a task

| Invocation | Result |
|---|---|
| `$mobile-localization:audit ./App --depth full --target ru --target de` | Inspect current translations, preserve good copy, surface uncertainty and produce a release assessment for this scope. |
| `$mobile-localization:localize-all ./App --target fr --target pt-BR` | Review source UX, translate and check the requested locales. Stop with proposals. |
| `$mobile-localization:translate ./App --source en --target es --key library.title --depth quick` | Focus on a specific key. Use Quick only for low-risk copy. |
| `$mobile-localization:ux-review ./App --key signup.error` | Check source language and recovery against the actual flow. Suggest wording without writing the source. |
| `$mobile-localization:validate ./App --source en --target ru --pseudo` | Run technical checks and preview expansion. No language grade. |
| `$mobile-localization:apply ./App` followed by the exact approved selection | Verify and write the selected translations, then rescan. See the [approval example](#review-and-apply). |

For a complete Claude Code audit with languages inferred from existing catalogs, use `/mobile-localization:audit ./App --depth full`. Standard is the default for regular work. Full covers the selected scope, so omit `--key` and check the target list when assessing a release.

## Set up the project

1. Choose a root containing the resources and the code that uses them. For legacy tables, pass the development language with `--source`. For a new translation, supply `--target`. Match resource tags exactly. For example, `--target de` selects `de.lproj` and `--target de-DE` selects `de-DE.lproj`.
2. Confirm the editorial profiles for [ru-RU](references/locales/ru-RU.md), [en-US](references/locales/en-US.md), [de-DE](references/locales/de-DE.md), [fr-FR](references/locales/fr-FR.md), [es-ES](references/locales/es-ES.md) and [pt-BR](references/locales/pt-BR.md). To share a glossary, style or caller evidence, adapt the [example](references/project.example.json) into `mobile-localization.json` in the selected root. Replace the sample evidence paths with real files. See [project settings](references/project.md).
3. Use the [UX criteria](references/ux.md) and [linguistic rubric](references/lqa.md) to review decisions. The [lead](references/workflow.md) coordinates workers. A [shared question about the original](references/commands.md#shared-source-questions) suspends affected translations across languages until resolved.

## Review and apply

The selected root contains a private `.mobile-localization/` directory. Keep it out of Git and app bundles. Start with `report.md` for the summary. Use `report.json` for the scope, counts and open batches, and `results.jsonl` for each key, variant, proposed text and review evidence.

Repeat the same request to resume. A new scan replaces the report and reuses matching decisions. Changes to source text, tracked evidence, glossary or applicable rules can reopen work. Use `--batch-size 12` for longer strings.

After checking a proposal, name the exact file, locale, key, variant and text to write. For example, if the report contains this reviewed French translation, send the following request in Codex.

```text
$mobile-localization:apply ./App
In Localizable.xcstrings, apply only the French (fr) translation of library.title
with no variants. Use “Bibliothèque”. Leave all other entries unchanged.
```

Approve related changes to a sentence and its plural forms together. If the resources have changed since review, rescan and check the new report. Writes are atomic per file. After an interruption inspect the diff before approving the remaining changes. See [selection and verification](references/commands.md#apply-selected-changes).

## Technical scope

The [adapters](references/formats.md) read `.xcstrings` version 1.0, quoted or XML `.strings` and plural XML `.stringsdict` tables in `.lproj`. Existing translation states are preserved. Stale and excluded catalog entries with translations receive technical checks only. New `.stringsdict` tables, new variable definitions and complex mappings between legacy formats need Xcode.

[Technical checks](references/checks.md) cover key parity, typed arguments, Apple plural branches, simple named variables, a documented subset of inline markup, protected values and expansion risk. ICU MessageFormat, Android, Flutter ARB, React Native and arbitrary JSON are unsupported. No script certifies idiom, build membership, layout or accessibility. Confirm those against the actual product.

For an offline check from the plugin directory, run the following command with a real resource root.

```sh
python3 -B scripts/localize.py scan /path/to/App --mode validate --source en --target ru --pseudo
```

Exit 0 means the command found no blockers. Exit 1 means blockers remain, even if selected writes succeeded. Exit 2 indicates invalid input, changed state or an execution error. Inspect the command output before continuing. See the [verification guide](https://github.com/ms-ilya/imaslou-agent-kit/tree/main/docs/mobile-localization) for sources, licenses and test procedures.

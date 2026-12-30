# Project settings and evidence

Choose a project root containing the resources and the code that uses them. To share settings, adapt the optional [example](project.example.json) as `mobile-localization.json` in that root. Replace the sample identity, paths, facts and terms with verified project data. Only save settings on request. Leave them untouched during an audit.

## Resource scope

By default the scanner searches the project for `.xcstrings` and `.lproj` tables. To avoid scanning backup copies, list owned files or directories under `resources`. The project root stays available for caller evidence. One or more `--resource` flags replace the whole configured list for that scan. Use existing project-relative paths without symlinks or `..`. Match the spelling and case of every path component on disk, including on case-insensitive volumes. File-specific context and source holds depend on that exact identity. Include both sides of each legacy table and all same-name `.strings` and `.stringsdict` companions. To create a missing target table, select its owning resource directory.

From the project directory, preview the exact file list and technical coverage before opening packets. Resolve the plugin path using the [runtime conventions](runtime.md).

```sh
python3 -B "<plugin-root>/scripts/localize.py" scan . --mode audit --preview --inline --resource Resources/Localizable.xcstrings
```

Check `resources`, requested locales, counts and unchecked files against target membership in Xcode. Use the same selection for the working scan. The inline preview leaves active packets and reports intact and returns the scope in memory. Repeat flags for multiple paths. A key filter still parses the selected files.

Discovery skips `.git`, `.build`, `build`, `DerivedData`, `Pods`, `Carthage`, `node_modules`, packaged apps, frameworks, bundles and the plugin's work directory. Other hidden directories and Git-ignored files can still appear. Check generated resources and unsupported formats separately.

For [separate working copies](commands.md#separate-working-copies), set the same unique `project_id` before scanning and preserve relative resource paths. Use letters, digits, underscores, dots or hyphens. Give unrelated projects distinct IDs even if they share keys. One lead using a single work directory can omit this field.

## Languages and terms

- `source` and `targets` are exact resource tags. The source must agree with the catalog and any `--source` flag. For legacy tables verify the development region and original table, then configure the source or pass `--source`. Separate incompatible sources. Repeated `--target` flags override configured targets. With neither, the scanner uses discovered non-source tags. Name new languages explicitly.
- `regions` maps tags to editorial profiles. The defaults are ru→ru-RU, en→en-US, de→de-DE, fr→fr-FR, es→es-ES and pt→pt-BR. Verify each mapping. A `Base.lproj` source needs `"source": "Base"` and a verified mapping such as `"regions": {"Base": "en-US"}`. Keep en and en-US files distinct. Unsupported regional variants stop the scan. A new profile needs a locale guide, registration in `inventory.py`, cardinal and numeric policies in `checks.py` and boundary tests.
- `style` records tone, address, audience and platform constraints. Give each glossary concept a stable `id`, a `source` term, its `meaning` and `context`. Add inflections and compounds explicitly in `source_forms`. Set `approved` per regional profile to one spelling or a list of acceptable alternatives. A missing whole form prompts review. For example, “Bankrupt” does not satisfy “Bank”. Free-text `inflection` notes guide reviewers.
- `forbidden` lists blocked forms by profile. `locked` preserves exact spelling, case and occurrence counts. Use `brand` to identify a product name. A glossary entry's `exceptions` skips that concept for the listed keys. Record agreed terminology decisions, dates and IDs in `history`.
- Top-level `exceptions` can waive only `missing`, `extra` or `identical` for one destination file, locale and key, across its variants. Give a specific reason. A waiver grants no review credit.

## Context and evidence

Use `context` entries by key or by `source/path#key`. File-specific facts override general ones. Both evidence lists apply, variable maps merge by argument and either `"risk": "high"` requires independent review.

- List every caller in `uses`, with the action and states before and after. Include `screen`, `component`, `scenario`, `variables`, `neighbors` and `constraints` where known. Keep editorial hints out of these facts.
- Bind `concepts` by glossary ID for short labels, indirect references and homonyms. An explicit sense selects among entries with the same source spelling. Other words and locked terms remain checked. Key exceptions take precedence.
- Use `count_domain` for confirmed inclusive integer bounds `min` and `max`. Specify `format` as `integer`, `compact` or `unknown`. Only a single plain integer count with a verified range excluding nonzero multiples of a million can dismiss the [million warning](checks.md#plural-review). See [values and line breaks](checks.md#values-and-line-breaks) for `number_roles` and `line_breaks`. For each declared role, provide labels for the source and every selected target profile. Unknown profiles and missing labels stop the scan.
- Give short and long substitution sets in `samples`. Describe a specific `layout_risk` to include a screen in `report.json` even without an overflow warning. Record measurements and [device observations](checks.md#layout-risk) separately from predictions.
- `evidence` lists existing project-relative files such as callers and screenshots. Their bytes affect reuse. Keep these separate from resources selected for editing. For changes outside tracked evidence, update the facts or reopen the affected keys with `--key` and `--recheck`.

## State

Keep the private `.mobile-localization/` directory out of version control and build products. It holds reports and a local SQLite journal, including earlier decisions and per-file write events. The script runs offline. Your host processes text shared with workers.

Stable IDs distinguish file, key, locale and variant. Review fingerprints bind text, wrapper, caller evidence, rules, profiles and plugin versions. Changing the glossary can reopen the whole scope. Editing a wrapper reopens its forms. An unresolved source hold suspends dependent translations across languages.

Each working scan replaces the active packets and invalidates earlier write selections. It retains matching language decisions when only Xcode translation state changes. Stale and excluded entries stay protected. Check `rechecks` in the JSON report and each row's `recheck_reasons`. Before writing, the plugin verifies the full selected snapshot. Only an explicitly approved local selection may be written.

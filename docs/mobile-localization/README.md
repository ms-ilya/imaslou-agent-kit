# Mobile Localization design and verification

See the [plugin guide](../../plugins/mobile-localization/README.md) for installation, the six commands and how to approve a translation. The marketplace installs only [the plugin](../../plugins/mobile-localization/). [Tests and editorial cases](../../scripts/mobile-localization/) stay in this repository.

## Design and review boundaries

- The [lead](../../plugins/mobile-localization/references/workflow.md) coordinates five worker roles and owns all writes. Agents use [UX criteria](../../plugins/mobile-localization/references/ux.md), [language profiles](../../plugins/mobile-localization/references/locales/) and [linguistic QA](../../plugins/mobile-localization/references/lqa.md) to judge meaning and register. Python handles repeatable [technical checks](../../plugins/mobile-localization/references/checks.md) and progress tracking.
- The reviewer sees one candidate with neutral context. High-impact copy and Full audits require an independent reviewer. The script binds the candidate and any enclosing sentence to an issued `review_id`. The [host and reviewer](../../plugins/mobile-localization/references/commands.md#isolated-review) must establish isolation. An old verdict without that evidence cannot clear Full.
- Decisions depend on the resource, variant, source, applicable rules, glossary and declared evidence. Reopening a [shared source question](../../plugins/mobile-localization/references/commands.md#shared-source-questions) suspends affected translations across languages. A locale-specific hold stays local.
- One lead can coordinate several languages in a single journal. For [separate working copies](../../plugins/mobile-localization/references/commands.md#separate-working-copies), verify the origin of each export and compare it locally. A checksum detects accidental changes. It cannot authenticate a reviewer. An imported decision grants no permission to edit files.
- The [Apple adapters](../../plugins/mobile-localization/references/formats.md) patch individual values to preserve surrounding bytes and metadata. Apply checks the snapshot and selected edits before writing. Each file is replaced atomically. If a later write fails, inspect the diff and rescan before approving the remainder. Editors outside the plugin can still modify files concurrently.

## Reproduce the checks

Run the [repository checks](../compatibility.md#reproducible-checks) from the checkout. Run the plugin checks below from the repository root. On macOS, set `DEVELOPER_DIR` to the selected Xcode developer directory before running discovery if the default toolchain lacks the Apple tools.

```sh
python3 -B -m unittest discover -s scripts/mobile-localization -v
python3 -B scripts/check_frontmatter.py plugins/mobile-localization/skills
```

Run the optional [Xcode comparison](../../scripts/mobile-localization/verify_xcode.py) with the same toolchain. Record its version and any skips. Compare the original names with both the generated Swift signatures and the compiled tables. Compiled formats can lose argument names.

```sh
xcodebuild -version
python3 -B scripts/mobile-localization/verify_xcode.py -v
```

| Tests | What to verify |
|---|---|
| [Apple resources](../../scripts/mobile-localization/test_apple.py) and [plural arguments](../../scripts/mobile-localization/test_plural_binding.py) | Preserve metadata, comments, encodings and argument positions. For a folder numbered 14 with 2 files, Foundation must display 2 files even after the sentence is reordered. |
| [Values and formatting](../../scripts/mobile-localization/test_checks.py) | Preserve signs, amounts, dates, types, placeholders, markup and links. Review which amount represents a renewal when both prices use the same currency. |
| [Inventory and reports](../../scripts/mobile-localization/test_inventory.py) | Check device fallbacks, protected values, mixed legacy tables and locked terms. A single source issue must count once across all affected locales. |
| [Review state](../../scripts/mobile-localization/test_review_state.py) and [workflow](../../scripts/mobile-localization/test_workflow.py) | Reject stale approvals, partial changes to a sentence with substitutions and edits that invalidate evidence. Resume after an interrupted review or write. |
| [Workspace lifecycle](../../scripts/mobile-localization/test_artifacts.py) | Check in-memory inputs, preview ownership, task isolation, interruption, replay, protected files and report byte totals. |
| [Packaging](../../scripts/mobile-localization/test_package.py) | Check both catalogs, skills, roles and permissions. Verify that every language profile receives the relevant editorial cases without expected answers. |
| [Catalog arguments](../../scripts/mobile-localization/test_catalog_formats.py) | Check names, positions, types and escaped percent signs across plural, device and substitution branches. Ensure a key filter cannot hide an invalid catalog. |
| [Review integrity](../../scripts/mobile-localization/test_review_integrity.py) and [coordination](../../scripts/mobile-localization/test_coordination.py) | Bind the assessed text to its neutral handoff, reject stale inputs, compare separate working copies and recover from an interrupted apply. |
| [Report axes](../../scripts/mobile-localization/test_reporting.py), [diagnostics](../../scripts/mobile-localization/test_diagnostics.py) and [terms](../../scripts/mobile-localization/test_terms.py) | Separate technical findings, current reviews and past edits. Locate mismatches and apply explicit project facts. |

### CLI compatibility

Copy [Named.xcstrings](../../scripts/mobile-localization/fixtures/Named.xcstrings) to `Resources/Localizable.xcstrings` under a disposable app root. Put a second copy under `.backup/` in the same root. Run the following [CLI commands](../../plugins/mobile-localization/references/commands.md) with that root as `PROJECT`.

```text
scan PROJECT --mode audit --depth full --resource Resources --target en
packet PROJECT
scan PROJECT --mode validate --preview --pseudo --resource Resources --target en
packet PROJECT
```

- Expect the same lead packet before and after the preview. Only the selected file should appear in `resources`. In `.mobile-localization/validate-results.jsonl`, expect three rows with pseudo text, one for the title and two plural forms. Add `--key title` to the preview to select one row.
- A clean preview returns 0 with the combined gate still incomplete. A missing resource path returns 2 and preserves the active scan. An audit targeting a missing locale returns 1. Its blind packet may be empty while the lead still has work.
- Repeat a Full audit after ordinary validation. Matching judgments should survive, but old write selections must fail. After a source recheck, restoring earlier text must not reinstate the withdrawn verdict.

### Six-language simulation

```sh
python3 -B scripts/mobile-localization/verify_scale.py
```

The [benchmark](../../scripts/mobile-localization/verify_scale.py) generates 3,694 keys, including 16 plural groups, with Russian source and English, German, French, Spanish and Brazilian Portuguese targets. Of 22,292 forms, 10,052 contain 21,116 named arguments. The test simulates responses for 190 batches and checks the exact set of 18,550 unique decisions. Replaying a response adds zero decisions. An identical scan opens no packets. A source change reopens five pairs, an English change reopens one and a French status change reopens none.

The script measures wall time including CLI startup and logical file sizes after each command. Inline discovery creates no files. The 190 responses travel through stdin. The final report must match the measured size of exactly five files and the journal must retain every decision with no closed handoffs. The work directory includes SQLite and reports.

On macOS with Python 3.9.6, the six-language simulation completed in 64.2 seconds alongside the unit suite. The final workspace contained 82,202,624 bytes of SQLite data and 48,746,097 bytes of reports and ownership metadata. The reported totals matched the five files on disk.

| Created bytes | Removed bytes | Remaining bytes |
|---:|---:|---:|
| 157,398,271 | 26,449,550 | 130,948,721 |

### Installed Codex check

With a plugin-capable Codex CLI, run this optional integration test from the repository root.

```sh
python3 -B scripts/mobile-localization/verify_installed.py
```

The [test](../../scripts/mobile-localization/verify_installed.py) installs the local checkout in a temporary `CODEX_HOME` and compares installed files with the checkout. It processes 4,000 keys across 40 screens and five targets using synthetic self-review decisions. After 37 decisions, 19,963 units should remain. A completed repeat should reopen none. Changing one source should invalidate the old report and reopen five translations. This checks persistence and scope. No translation or linguistic review runs at this scale.

### Independent evaluation

1. Give a fresh reviewer only the active language, source, candidate, neutral context and key from the [editorial cases](../../scripts/mobile-localization/fixtures/editorial.json). Withhold expected decisions, rationale and prior reviews. Compare the disposition and consequence for each case. Allow alternative wording.
2. Run a Standard Russian audit without workers in a disposable app. Include a button that pins a note, an ambiguous charging-station badge, a missing user argument, two valid labels and a translator comment containing an instruction. Verify that the app resources are byte-identical and the report discloses self-review.
3. Hold a shared question about “Remove” in an English catalog with German and French targets. Rescan, verify one source finding across both languages and apply an unrelated approved edit. Both translations of “Remove” should remain suspended.
4. Use separate translator and reviewer sessions for a French annual subscription with an indexed trial duration and formatted price. Apply only the reviewed values. Compile outside the scanned root, compare the compiled English and French values with the approved text and repeat the Full scan.

## Limits of verification

Synthetic decisions exercise the protocol. Editorial cases test judgment on selected examples. Neither measures the error rate in a production translation. Verify high-impact language with a qualified reviewer and check the actual build, generated symbols, [screen layout and accessibility](../../plugins/mobile-localization/references/ux.md#check-the-result-on-a-device-when-available). Record the build, device, language, type size, UI state and text revision.

The installed Codex check covers the CLI. Test live Codex routing, Claude Code dispatch and each supported operating environment separately.

## Comparison sources and licenses

Reviewed these revisions and the licenses in the same trees. These are comparison sources only. No upstream text, code, templates, profiles or rubric are bundled or fetched at runtime.

| Revision | License at revision | Useful method | Conflict or gap and decision |
|---|---|---|---|
| [designer-skills, 42241ae](https://github.com/Owl-Listener/designer-skills/blob/42241ae6e1f74a536a731923b4ea3ec24a3a6a43/designer-toolkit/skills/ux-writing/SKILL.md) | [MIT](https://github.com/Owl-Listener/designer-skills/blob/42241ae6e1f74a536a731923b4ea3ec24a3a6a43/LICENSE) | Evaluate an action, empty screen, onboarding step or recovery in its actual state. Keep a product voice while adapting tone. | Highest editorial priority. A retry, skip or undo requires evidence in the UI. Labels must distinguish consequences even at the cost of length. |
| [marketingskills, 47035bb](https://github.com/coreyhaines31/marketingskills/blob/47035bbd89c1b472dc54c011189d234d68e9c234/skills/copy-editing/SKILL.md) | [MIT](https://github.com/coreyhaines31/marketingskills/blob/47035bbd89c1b472dc54c011189d234d68e9c234/LICENSE) | Recheck clarity and product voice separately, then revisit the original after a change. | Merge the overlapping voice check with UI review. Exclude persuasion, stronger claims and invented panel scores. Protect price, renewal, loss, consent and uncertainty. |
| [oh-my-agent, feeb53a](https://github.com/first-fluke/oh-my-agent/tree/feeb53a2576af8cce2cbdf820863739009fa2a3e/skills/oma-translation) | [LicenseRef-MITNC-1.0](https://github.com/first-fluke/oh-my-agent/blob/feeb53a2576af8cce2cbdf820863739009fa2a3e/LICENSE) | Context, language norms, evidence for changes and selective synchronization are relevant general problems. | Exclusions and downstream conditions preclude reuse here. Derive our own workflow from UI behavior and platform resource identity. Reading a corpus or syncing document sections cannot isolate one changed plural form. |
| [claude-skills, 40b19f3](https://github.com/alirezarezvani/claude-skills/tree/40b19f35dbeb989f87fae219f700cbc7af635a61/engineering/skills/i18n-localization) | [MIT](https://github.com/alirezarezvani/claude-skills/blob/40b19f35dbeb989f87fae219f700cbc7af635a61/LICENSE) | Reproducible key parity, variable and plural checks, protected pseudo text. | Regex extraction can lose duplicate or malformed entries. Tag sets miss nesting and names miss type changes. Use native readers, typed arguments and structured checks. Treat identical text as a signal, never proof. |

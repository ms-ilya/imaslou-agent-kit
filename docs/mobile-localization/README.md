# Mobile Localization design and verification

See the [plugin guide](../../plugins/mobile-localization/README.md) for installation, the six commands and how to approve a translation. The marketplace installs only [the plugin](../../plugins/mobile-localization/). [Tests and editorial cases](../../scripts/mobile-localization/) stay in this repository.

## Comparison sources and licenses

Reviewed these revisions and the licenses in the same trees. These are comparison sources only. No upstream text, code, templates, profiles or rubric are bundled or fetched at runtime.

| Revision | License at revision | Useful method | Conflict or gap and decision |
|---|---|---|---|
| [designer-skills, 42241ae](https://github.com/Owl-Listener/designer-skills/blob/42241ae6e1f74a536a731923b4ea3ec24a3a6a43/designer-toolkit/skills/ux-writing/SKILL.md) | [MIT](https://github.com/Owl-Listener/designer-skills/blob/42241ae6e1f74a536a731923b4ea3ec24a3a6a43/LICENSE) | Evaluate an action, empty screen, onboarding step or recovery in its actual state. Keep a product voice while adapting tone. | Highest editorial priority. A retry, skip or undo requires evidence in the UI. Labels must distinguish consequences even at the cost of length. |
| [marketingskills, 47035bb](https://github.com/coreyhaines31/marketingskills/blob/47035bbd89c1b472dc54c011189d234d68e9c234/skills/copy-editing/SKILL.md) | [MIT](https://github.com/coreyhaines31/marketingskills/blob/47035bbd89c1b472dc54c011189d234d68e9c234/LICENSE) | Recheck clarity and product voice separately, then revisit the original after a change. | Merge the overlapping voice check with UI review. Exclude persuasion, stronger claims and invented panel scores. Protect price, renewal, loss, consent and uncertainty. |
| [oh-my-agent, feeb53a](https://github.com/first-fluke/oh-my-agent/tree/feeb53a2576af8cce2cbdf820863739009fa2a3e/skills/oma-translation) | [LicenseRef-MITNC-1.0](https://github.com/first-fluke/oh-my-agent/blob/feeb53a2576af8cce2cbdf820863739009fa2a3e/LICENSE) | Context, language norms, evidence for changes and selective synchronization are relevant general problems. | Exclusions and downstream conditions preclude reuse here. Derive our own workflow from UI behavior and platform resource identity. Reading a corpus or syncing document sections cannot isolate one changed plural form. |
| [claude-skills, 40b19f3](https://github.com/alirezarezvani/claude-skills/tree/40b19f35dbeb989f87fae219f700cbc7af635a61/engineering/skills/i18n-localization) | [MIT](https://github.com/alirezarezvani/claude-skills/blob/40b19f35dbeb989f87fae219f700cbc7af635a61/LICENSE) | Reproducible key parity, variable and plural checks, protected pseudo text. | Regex extraction can lose duplicate or malformed entries. Tag sets miss nesting and names miss type changes. Use native readers, typed arguments and structured checks. Treat identical text as a signal, never proof. |

## Design and review boundaries

- The [lead](../../plugins/mobile-localization/references/workflow.md) coordinates five worker roles and owns all writes. Agents use [UX criteria](../../plugins/mobile-localization/references/ux.md), [language profiles](../../plugins/mobile-localization/references/locales/) and [linguistic QA](../../plugins/mobile-localization/references/lqa.md) to judge meaning and register. Python handles repeatable [technical checks](../../plugins/mobile-localization/references/checks.md) and progress tracking.
- The reviewer sees one candidate with neutral context. High-impact copy and Full audits require an independent reviewer. The script checks the declared author, reviewer and exact candidate. The host must provide independent workers.
- Decisions depend on the resource, variant, source, applicable rules, glossary and declared evidence. Reopening a [shared source question](../../plugins/mobile-localization/references/commands.md#shared-source-questions) suspends affected translations across languages. A locale-specific hold stays local.
- The [Apple adapters](../../plugins/mobile-localization/references/formats.md) patch individual values to preserve surrounding bytes and metadata. Apply checks the snapshot and selected edits before writing. Each file is replaced atomically. If a later write fails, inspect the diff and rescan before approving the remainder. Editors outside the plugin can still modify files concurrently.

## Reproduce the checks

Run the [repository checks](../compatibility.md#reproducible-checks) from the checkout. The following commands focus on this plugin. The Xcode override applies only to the first command. Without Apple tools, omit the override and record any skipped native tests.

```sh
DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer python3 -B -m unittest discover -s scripts/mobile-localization -v
python3 -B scripts/check_frontmatter.py plugins/mobile-localization/skills
```

| Tests | What to verify |
|---|---|
| [Apple resources](../../scripts/mobile-localization/test_apple.py) and [plural arguments](../../scripts/mobile-localization/test_plural_binding.py) | Preserve metadata, comments, encodings and argument positions. For a folder numbered 14 with 2 files, Foundation must display 2 files even after the sentence is reordered. |
| [Values and formatting](../../scripts/mobile-localization/test_checks.py) | Preserve signs, amounts, dates, types, placeholders, markup and links. Review which amount represents a renewal when both prices use the same currency. |
| [Inventory and reports](../../scripts/mobile-localization/test_inventory.py) | Check device fallbacks, protected values, mixed legacy tables and locked terms. A single source issue must count once across all affected locales. |
| [Review state](../../scripts/mobile-localization/test_review_state.py) and [workflow](../../scripts/mobile-localization/test_workflow.py) | Reject stale approvals, partial changes to a sentence with substitutions and edits that invalidate evidence. Resume after an interrupted review or write. |
| [Packaging](../../scripts/mobile-localization/test_package.py) | Check both catalogs, skills, roles and permissions. Verify that every language profile receives the relevant editorial cases without expected answers. |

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

## Verification scope for 1.0.0

The macOS run used Python 3.9.6 and Xcode 27.3 (27C47). All 111 tests passed, including Foundation rendering, `xcstringstool` compilation and `plutil` decoding. The installed Codex check passed with 20,000 units. The independent language exercise matched all 36 expected decisions across six profiles, with 21 changes, 11 accepted translations and 4 holds. These curated cases do not establish a real-world linguistic error rate.

Claude Code manifests and paths were checked statically. Native Claude Code dispatch, live Codex UI routing, Linux/WSL, device layout, VoiceOver and human regional sign-off remain unverified. Check the actual app build and obtain qualified review of high-impact language before release.

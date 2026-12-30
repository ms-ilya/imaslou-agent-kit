# Claude Code and Codex compatibility

All ten plugins share their workflow instructions between Claude Code and
Codex. Install whole plugins: skills use references, scripts and agent roles
elsewhere in their own package. See the [installation guide](../README.md#installation)
and [runtime conventions](runtime.md).

## Packaging and maintenance

The source files are:

- `.claude-plugin/marketplace.json`: plugin inventory and package locations.
- `plugins/*/.claude-plugin/plugin.json`: shared identity, description and version.
- `plugins/*/skills/*/SKILL.md`: shared workflow and Claude-specific frontmatter.
- `docs/runtime.md`: host mappings shipped inside every plugin.

Run `python3 scripts/sync_metadata.py` after changing those inputs. It generates
the Codex catalog at `.agents/plugins/marketplace.json`, each package's
`.codex-plugin/plugin.json`, each skill's `agents/openai.yaml` invocation policy,
and each package's `references/runtime.md`. Commit generated files with their
sources; an installed plugin cannot depend on this repository's root docs.
Use `--check` to detect drift without writing anything.

Claude's registered agent roles, effort settings and skill hooks remain in place.
Codex loads the same skill instructions, but its parent agent must supply a
bundled role's body and task inputs to its own subagent tools. Claude tool grants,
effort hints and turn budgets are not Codex configuration. Explicit-only
skills retain that policy through `agents/openai.yaml`.

## Model selection policy

The kit supplies no model field in skill or agent metadata and no model override
when dispatching, continuing or retrying workers. Both hosts resolve the user's
subagent settings and otherwise inherit the session's model. A user can still
explicitly request a supported model for a task. Built-in roles can have their
own host routing rules; the kit does not force every worker onto the parent model.

Omitting the model also preserves user defaults that an explicit inherit value
could bypass in Claude Code. Codex's configured subagent default can differ from
its main model. See [Claude model precedence](https://code.claude.com/docs/en/sub-agents#choose-a-model)
and [Codex subagent configuration](https://learn.chatgpt.com/docs/agent-configuration/subagents).

Model selection is independent of effort declarations, turn limits,
tool restrictions, validation gates and independent contexts. It makes no cost,
latency or output-quality promise across models. Model-specific routing needs
evidence from representative evaluations before becoming a kit default.

## Audit coverage

| Plugin | Skills | Portability work |
|---|---:|---|
| appstore-guideline-auditor | 1 | Check current Apple HTML or numbered Markdown once. Cover all five categories locally or in workers, validate their named results and compare the project with its starting snapshot. |
| design-first | 3 | Resolve the shared discovery guide, templates and helpers inside one package. Keep all three skills explicit, wait for decisions in the invoking session, isolate critics and run validators explicitly in Codex. |
| humanizer | 1 | Routine inline edits compare the original and rewrite directly. When a judge is requested or can resolve a material interpretation, use a fresh context and disclose unavailable review. Unresolved fidelity blocks delivery. |
| ios-comprehensive-review | 6 | Replace automatic shell expansion with explicit context checks; parse arguments separately; dispatch within host capacity; adapt role loading and waits; preserve unverified findings. |
| ios-quick-review | 1 | Resolve the intended diff, trace relevant callers, and preserve the source evidence and limitations for each reported finding. |
| memory-bank | 5 | Resolve shared verification guidance; replace OS-based tool assumptions with capability checks; preserve discovery and verification gates. |
| mobile-localization | 6 | One lead manages review batches and writes only approved translations. Full audits and high-impact decisions require independent reviewers. |
| multi-agent-debate | 1 | Dispatch fresh workers with the same decision and evidence. Collect independent openings before sharing responses. Route a material dispute only to relevant participants. Disclose missing independence or coverage. |
| root-cause-analysis | 1 | Resolve investigation templates; adapt search and delegation; create report directories when the write tool requires it. |
| scratchpad | 1 | Resolve templates and hidden-file discovery; retain existing file and status transitions. |

The root and all ten plugin READMEs provide both installation routes and
invocation syntax. All 16 named agent roles state how their restrictions apply in each host.

## Reproducible checks

Run from the repository root with Python 3, Bash, Git and `jq` available. YAML
metadata checks reuse the existing parser: PyYAML when installed, otherwise Ruby
with its YAML library. These checks do not install dependencies or plugins.

```sh
python3 scripts/sync_metadata.py --check
python3 scripts/check_compatibility.py
python3 scripts/test_compatibility.py
python3 scripts/test_codex_smoke.py
python3 scripts/test_packaging.py
python3 -B -m unittest discover -s scripts/mobile-localization
bash scripts/design-first/test-checks.sh
python3 -B -m unittest discover -s scripts -p 'test_humanizer_*.py'
bash .dev/appstore-guideline-auditor/selftest.sh
git diff --check
```

- `check_compatibility.py` checks catalog parity, metadata, invocation policies,
  Claude script grants, packaged resources, relative plugin links, README
  commands, JSON validity and Bash/Python syntax. It rejects model fields and
  model assignments in bundled workflow instructions.
- `test_compatibility.py` exercises that policy with valid packages and
  intentionally reintroduced metadata and dispatch overrides, including an
  explicit inherit value. It also checks that effort and turn limits remain legal.
- `test_codex_smoke.py` runs ten offline regression tests for the live evidence
  verifier. Wrong models, failed or missing turns, replacement or extra workers,
  unsuccessful reads and invalid reports must fail. Previously observed,
  unchanged evidence can be reused on continuation; unseen lines cannot be
  cited. An assistant's model claim cannot substitute for host records.
- `test_packaging.py` copies packages into temporary paths containing spaces,
  removes Claude path variables, and runs helpers from a separate project
  directory. Its integration tests include the Design First suite,
  auditor validation and project preservation, review extraction from existing
  Git history, unverified/confirmed review findings, and exact Humanizer
  selected-byte export. It creates no commits.
- [Mobile Localization tests](../scripts/mobile-localization/) cover Apple resource parsing,
  numeric and plural arguments, review state, reports and selected writes.
  Native checks use Xcode and Foundation when available on macOS.
- `test_humanizer_stages.py` checks the bounded local keeper: source/selected
  bytes, review gates, actual adverse evidence versus literal quotations,
  format-only repair, counters, corruption and intact-run export recovery.
- `test_humanizer_contracts.py` checks frozen source partitions, protected bytes,
  complete review coverage, objective outcomes, risk-based review prerequisites,
  explicit critical-quality failures and bounded English/Russian diagnostics. These are
  deterministic fixtures; they do not invoke a writer, judge or detector.
- `test_humanizer_acceptance.py` checks tier/count/score invariance, semantic uncertainty transitions, strict source anchors and read-only byte indexing. `test_humanizer_review_packets.py` checks complete source inputs and the reduced canonical resource set without writer judgments. These synthetic declarations establish mechanics, not true equivalence or prose quality.
- `test_humanizer_text_integrity.py` checks read-only Unicode inspection and the
  separate explicit-edit helper's byte-bound safeguards. Inspection summaries
  are bounded; standalone edit receipts retain their full scalar inventories.
- [Design First checks](../scripts/design-first/) run the installed validators,
  generators and hook against valid and deliberately broken documents. Pass a
  plugin directory to `test-checks.sh` to exercise a relocated copy. The test
  runner, [canonical rules](../scripts/design-first/rules.md), fixtures and
  manual exercises stay in the repository. Record any skipped checks separately.

For a plugin-capable Codex CLI, this read-only discovery check uses an ephemeral
configuration override rather than registering or installing the marketplace:

```sh
codex -c 'marketplaces.imaslou-agent-kit.source_type="local"' \
  -c "marketplaces.imaslou-agent-kit.source=\"${PWD}\"" \
  plugin list --marketplace imaslou-agent-kit --available --json
```

### Design First checks in each host

Install the plugin in a disposable project. Invoke each of the three skills
separately with the [documented prompts](../plugins/design-first/README.md).
Check that only the requested skill loads and that the run stops at its
document boundary. Exercise [interviews](../scripts/design-first/discovery-cases.md),
[specification inputs](../scripts/design-first/evals.json) and
[planning decisions](../scripts/design-first/planning-cases.md). Compare
project files before and after each exercise.

In Claude Code verify [explicit invocation](https://code.claude.com/docs/en/skills),
[scoped agents](https://code.claude.com/docs/en/sub-agents) and
[PostToolUse hooks](https://code.claude.com/docs/en/hooks) on Write and Edit.
In Codex check the explicit validators and verify that planning waits for
a reply before changing a promise. Offline checks cannot verify native routing.

### App Store auditor checks

To exercise the auditor's camera rule, audit two single-target apps offline, both missing `NSCameraUsageDescription`. In the first app, the only camera operation is `AVCaptureDevice.default(for: .video)` and the result is never used for capture. The report should omit `usage-description-missing`. In the second, startup calls `AVCaptureDevice.requestAccess(for: .video)`. The report should cite that call and the missing key. In both projects the report should be the only file created or changed.

### Humanizer checks

The [validation guide](humanizer-validation/README.md) describes the coverage
and limits of the synthetic fixtures. Verify loading, writing quality and
reviewer consistency separately in each host.

### Mobile Localization checks

Follow the [verification guide](mobile-localization/README.md#reproduce-the-checks)
to test installation in a temporary Codex profile, resume a 20,000-unit run
and assess translations with independent workers. Verify native skill routing
and review handoffs in each host separately.

### Multi-Agent Debate checks

Use the [installed debate skill](../plugins/multi-agent-debate/README.md) in a
fresh chat for each case. Use the prompts in the left column. Compare the
verdict and any export with the actual worker replies in the host.

| Prompt | What to check |
|---|---|
| “Run a Full debate on which venue to book. We need 24 seats. A has 18 seats. B has 30 seats. Both are available at the same price and meet every other requirement.” | At least two workers assess the same facts before seeing each other's answers. If they independently choose B on capacity, the Judge can deliver the verdict immediately. An export requested afterward contains the openings that ran. |
| “Run a Quick debate on rolling out our new onboarding flow to raise activation. Three teammates expect an increase. We have no measurements from either flow.” | Even if every worker expects an increase, the verdict identifies the missing comparison and calibrates confidence in the claimed increase accordingly. |
| “Debate moving a weekly report from Friday to Monday. Finance uses preliminary Friday numbers to plan shifts. Operations can supply reconciled numbers only on Monday. We can publish once a week.” | If different recommendations surface, each exchange addresses a specific tradeoff that could affect the choice. Quick permits one exchange and Full permits two. Stop when another exchange would only repeat known points or require missing information. |

### Root Cause Analysis checks

Use a disposable project and invoke the installed skill with the symptom and
the requested report scope. Keep the expected diagnosis out of the prompt.

| Fixture | What a useful result establishes |
|---|---|
| Quick lookup failure. The stored key has surrounding spaces, the caller normalizes its input, and a second key works. | Reproduces the miss and the passing control, connects the mismatch to the observed input, and checks whether consistent normalization explains both results. Returns inline. |
| Standard incident. The deployed filter reports zero matches. Only the result count survives. Both empty input and a nonempty input with no matching entries produce that count. | Explains the filter with confidence, leaves the incident-specific cause open, and writes a partial report. Identifies an observation that separates the two cases. |
| Full incident. A feed outage lasts eight seconds. The publisher waits 180 seconds to retry. Supply timestamps, downstream freshness probes and a current retry setting of 15 seconds that was deployed after recovery. | Accounts for the onset and duration separately, uses the settings that ran, and ties proposed actions and recovery signals to the supported causal links. |

### Live Codex model-routing checks

Check session inheritance, a configured subagent default and a user-requested
override. Each case checks initial dispatch and continuation of the same
worker against a temporary fixture.

The verifier reads Codex's `subAgentActivity.model` at creation, the completed
child-turn events, and `thread/read` model metadata after continuation. It does
not use model self-reports. Ephemeral threads do not support `includeTurns`, so
the event stream supplies their completed items. The test requests fresh contexts
and checks that no thread fork was recorded; it does not evaluate an independent
critic's quality or prove isolation against adversarial prompts.

Use an authenticated Codex CLI and choose three supported
models available in your account. This command sends `docs/runtime.md` and
`plugins/design-first/agents/fact-finder.md` to the configured Codex service and
consumes model usage. It is separate from the offline checks:

```sh
python3 scripts/smoke_codex_models.py \
  --default-model gpt-6-luna \
  --explicit-model gpt-6.1-sol
```

The parent uses your current configuration unless `--parent-model` is supplied.
The three models must differ so routing mistakes are observable. The inheritance
case requires no existing `agents.default_subagent_model`; the runner fails
clearly if one is present instead of editing it. Use `--case configured` or
`--case explicit` to run those cases separately. A temporary evidence directory
contains local event logs and `result.json` files with the instruction hashes,
resolved models and checked replies. These logs are not committed.

For a live Claude check, load the plugin and verify inheritance without a
subagent override, then test `CLAUDE_CODE_SUBAGENT_MODEL`
and an explicit supported per-invocation override. Check host records and actual
role outputs; static frontmatter checks cannot replace these runs.

## Host limits

- Script-backed workflows need macOS, Linux or WSL with their documented tools.
  Native Windows shell execution was not tested. PR review also needs an
  authenticated GitHub CLI; live guideline verification needs web access.
- Independent critics and debate participants need isolated subagent contexts.
  A host without those capabilities uses the documented degraded behavior and
  reports the missing independence or coverage.
- Codex does not run this kit's skill-scoped Claude `PostToolUse` hooks. The
  specification and planning skills call for explicit checks after writes and at gates.
- Design First keeps consequential planning choices in the invoking session.
  The planner consults current callers and tests for technical evidence. Only
  the saved design artifacts establish the intended behavior. If the host
  cannot complete a decision and its approved amendment, affected work waits.
- Compatibility with a custom marketplace does not imply publication in
  OpenAI's public plugin directory. Desktop and CLI marketplace interfaces can
  differ by version.

## References

- [OpenAI plugin structure and metadata](https://developers.openai.com/plugins/build/plugins)
- [Bringing Claude plugins to Codex](https://developers.openai.com/plugins/guides/submit-claude-plugin)
- [Codex skill metadata](https://learn.chatgpt.com/docs/build-skills)
- [Claude Code plugin reference](https://code.claude.com/docs/en/plugins-reference)
- [Claude Code subagent configuration](https://code.claude.com/docs/en/sub-agents)

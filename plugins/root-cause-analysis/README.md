# Root cause analysis plugin

Investigate why a crash, regression, flaky test or incident happened in Claude Code or Codex. The skill traces the failure through the available evidence and explains how much confidence that evidence supports.

## Installation and invocation

**Claude Code** (inside the Claude Code prompt):

```text
/plugin marketplace add ms-ilya/imaslou-agent-kit
/plugin install root-cause-analysis@imaslou-agent-kit
```

**Codex** (in a terminal with a plugin-capable Codex CLI):

```sh
codex plugin marketplace add ms-ilya/imaslou-agent-kit
codex plugin add root-cause-analysis@imaslou-agent-kit
```

Start a new session after installation. In Claude Code, use
`/root-cause-analysis:root-cause-analysis`. In Codex, select
`$root-cause-analysis` in the picker or type
`$root-cause-analysis:root-cause-analysis` in your prompt. Include the symptom
and any clues you have, such as a failing test or the first affected release.

```text
/root-cause-analysis:root-cause-analysis Why did checkout start timing out after yesterday’s release?
```

You can also ask for an RCA or postmortem in plain language. For ordinary repair requests such as “fix this bug”, use the host's normal debugging workflow.

## Investigation and output

| Scope | Typical case | Result |
|-------|--------------|--------|
| Quick | A failure localized to one code path | Inline explanation with evidence, confidence and a proposed fix or next check |
| Standard | A regression with several possible causes | Markdown report in `rca-reports/` |
| Full | A production incident with several interacting failures | Markdown report in `rca-reports/` covering the incident and its contributing factors |

The skill starts from an observation, such as a failing assertion or a trace from an affected request. It follows the relevant code, data and configuration, and uses history or a focused check to distinguish plausible explanations. A 5 Whys chain can explain successive causal links. A fishbone diagram can help organize independent factors when several are involved. The skill can delegate independent questions using the host's available workers and model settings. [Runtime conventions](references/runtime.md)

The result identifies which symptoms each finding explains, cites its evidence and gives a confidence rating. **High** means the evidence establishes how the failure happened in the affected case. **Medium** means one explanation leads but a material link is missing. **Low** means the evidence is too weak to choose a cause. A controlled reproduction that distinguishes two candidates can settle a question that several correlated log entries leave open.

Standard and Full reports use `rca-reports/RCA-<kebab-case-issue-name>.md`. When a material cause remains unresolved, the report uses `rca-reports/RCA-<name>-PARTIAL.md` and names the check that could resolve the uncertainty. A Quick investigation reports an inconclusive result inline.

For example, suppose a trace shows checkout retries an empty response indefinitely.

| Action | Expected result |
|---|---|
| Roll back the affected release to restore service. | Checkout latency returns to the previous operating range. |
| Stop the retry loop on an empty response. | A test with that response completes without a further retry. |

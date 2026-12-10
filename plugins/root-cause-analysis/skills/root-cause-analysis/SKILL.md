---
name: root-cause-analysis
description: >-
  Investigate why a bug, regression, flaky test or incident occurred. Use for
  root cause analysis, postmortems, and requests to explain a recurring or
  unexplained failure. Ordinary requests to fix a bug use normal debugging.
allowed-tools: Read, Write, Glob, Grep, Agent, AskUserQuestion
---

# Root Cause Analysis

Explain how the observed failure happened, how confident you are, and what would prevent it from recurring. An RCA request authorizes investigation and reporting. Keep application code, the working tree outside the report, and running services unchanged. Use the [runtime conventions](../../references/runtime.md) when you need the host's tool or delegation equivalents.

## Investigate the failure

Start with the expected and observed behavior. Identify the affected input, version, environment or time window as far as the evidence allows. A nearby successful request or last known good run often narrows the search more than the latest commit. Ask for missing information when it would change what you can establish.

Follow the affected path to the point where behavior first diverges. Use the code and configuration that actually ran when attributing a historical incident. Record the observation and where it came from together, such as a trace and timestamp, a source location and revision, or the input and result of a local test. Reuse that evidence in the report. Reopen a source when it changed, the original observation lacks necessary detail, or another finding contradicts it.

Choose the next check for what it can distinguish. If competing explanations fit, identify what each predicts differently and look for that difference. Run a focused check in an isolated local environment when feasible, or use an existing trace or controlled comparison that already settles the question. A reproduction shows a mechanism is possible. To attribute an incident to it, connect its preconditions and signature to the affected run. A later successful retry or rollback can establish recovery while leaving the cause open.

For a complex incident, trace how the trigger propagated and what amplified the impact or delayed recovery. Use **5 Whys** to follow supported causal links, or the [investigation techniques](references/techniques.md) to explore branching explanations. A specific defect can be the cause. Record a missing safeguard as a contributing factor when evidence explains its role. Delegate when independent questions can make progress in parallel. Give workers the question and relevant evidence already gathered.

## Decide what the evidence supports

- **High confidence** means the mechanism is established for the affected case and fits the material observations. A decisive trace, controlled comparison or deterministic code path with the actual input can suffice.
- **Medium confidence** means a leading hypothesis explains the observations, but a material link or credible alternative remains unresolved. Name it.
- **Low confidence** means the evidence cannot distinguish the candidates or establish a mechanism. State what is known, what remains unexplained and what would discriminate.

Continue while a feasible check could materially change the diagnosis. If the evidence runs out, label the conclusion **inconclusive** and give the next discriminating check and its expected outcomes. Keep established links even when another branch is unresolved. A deployment timestamp, a source count or agreement with the user cannot establish causation on its own.

## Report and recommend

Honor the requested output. By default, use **Quick** for a localized issue and give the finding inline with its evidence, confidence and next action. Use **Standard** for a regression or investigation that needs a written causal account. Use **Full** for a complex incident where impact, chronology and contributing factors matter.

For Standard or Full, use the [report template](references/templates.md) and write `rca-reports/RCA-<kebab-case-issue-name>.md`. When the material cause is unresolved, use `rca-reports/RCA-<kebab-case-issue-name>-PARTIAL.md`. If a report already occupies the destination, give the new investigation a distinct filename unless the user requested an update to the existing report. A Quick result can also be inconclusive. Give the user a report that stands on the evidence without requiring them to endorse the diagnosis.

Tie proposed actions to the causal link they address. Distinguish immediate mitigation from a corrective change or a detection improvement when the difference matters. Specify the failing case or recovery signal that would show whether the action worked. Identify which results were observed and which checks remain proposed.

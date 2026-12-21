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

When several explanations fit, identify a result that distinguishes them.
Use an existing trace or controlled observation if it settles the question.
Otherwise, run a focused check in an isolated local environment when feasible.

A reproduction establishes that a mechanism is possible. To attribute the
incident to it, match the preconditions and signature to the affected run.
A successful retry or rollback can show recovery while leaving the cause open.

For a complex incident, trace how the trigger propagated and what amplified the impact or delayed recovery. Use **5 Whys** to follow supported causal links, or the [investigation techniques](references/techniques.md) to explore branching explanations. A specific defect can be the cause. Record a missing safeguard as a contributing factor when evidence explains its role. Delegate when independent questions can make progress in parallel. Give workers the question and relevant evidence already gathered.

## Decide what the evidence supports

- **High confidence** means the mechanism is established for the affected case and fits the material observations. A decisive trace, controlled comparison or deterministic code path with the actual input can suffice.
- **Medium confidence** means a leading hypothesis explains the observations, but a material link or credible alternative remains unresolved. Name it.
- **Low confidence** means the evidence cannot distinguish the candidates or establish a mechanism. State what is known, what remains unexplained and what would discriminate.

Continue while a feasible check could materially change the diagnosis.
If the evidence runs out, label the conclusion **inconclusive**.
Keep established links and identify the first unresolved one.
A deployment time, count or agreement with the user cannot establish causation alone.

## Report and recommend

Honor the requested output. Otherwise select the scope that fits the investigation.

| Scope | When to use it | Output |
|---|---|---|
| Quick | Localized issue | Inline finding, evidence, confidence and next action. An inconclusive result is valid. |
| Standard | Regression or investigation needing a written account | Report the causal links and evidence. |
| Full | Complex incident | Also cover impact, chronology and contributing factors. |

For Standard and Full, use the [report template](references/templates.md).
Write `rca-reports/RCA-<kebab-case-issue-name>.md`. If a material cause remains
unresolved, use `rca-reports/RCA-<kebab-case-issue-name>-PARTIAL.md` instead.
If the path exists, choose a distinct name unless the user requested an update.

State each proposed action once. Name the link it addresses and the observable
result that would show success. Separate mitigation, correction and detection
when they serve different purposes. Keep proposed checks distinct from observed results.

If the cause is unresolved, give the next check and explain what each outcome
would establish. Make any proposed fix conditional on that evidence.

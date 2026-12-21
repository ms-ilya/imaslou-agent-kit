# RCA report template

Lead with the conclusion and its limits. Use only relevant sections.
Record each observation once. Refer to its source or evidence ID when explaining a link.
Under Evidence, include the result that distinguished competing explanations.
If none did, say which alternatives still fit.

```markdown
# RCA — [issue]

## Summary
[Observed failure, who or what was affected, and the diagnosis or leading uncertainty.]
Confidence: [High / Medium / Low] — [why the evidence supports this assessment].

## Impact and timeline
[Scope and duration where known. Use the project's severity scale when available.
Otherwise P1 denotes critical impact, P2 major impairment and P3 limited impact.
Leave severity unassessed when impact is unknown.]
[For incidents, list the observed trigger, onset and recovery times where known.]

## Root Cause
[Explain the trigger, mechanism and resulting symptom. Cite the evidence for each
material link. Include a contributing factor when it explains impact or recovery.]

## Evidence
| Source or ID | Observation | What it establishes |
|---|---|---|
| [Trace, revision or test] | [Actual input and result, if known] | [Supported link or limit] |

## Recommended actions

| Proposed action | Causal link addressed | How to verify |
|---|---|---|
| [Condition, then action] | [Mechanism or contributing factor] | [Check and observable success criterion] |
```

## Partial reports

1. Use **Root Cause (Inconclusive)**. State what the evidence establishes.
   Identify the missing link and explain why the available observations cannot settle it.
2. Use **Recommended Next Steps**. Name the next check and the input or
   measurement it requires. Give the implication of each possible result.
3. If you propose a remedy, state the condition that would justify it.
   Include the check and expected result. Never report a proposed test as passed.

For example, a timeout does not identify which step was slow. Check the
request trace. If the delay preceded dispatch, inspect the queue.
If it followed dispatch, trace the downstream call. If no trace survives,
capture timings on recurrence and leave the original cause open.

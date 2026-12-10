# RCA report template

Use the sections that help explain this incident. Cite the same observation by its source or evidence ID wherever the report relies on it. Put the conclusion and its limits at the top.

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
[Source or ID | observation | what it establishes. Include the result of a
discriminating check, or the existing evidence that settles the question.]

## Recommended actions
[Proposed action | causal link addressed | how to verify the result.]
```

For a partial report, use **Root Cause (Inconclusive)** as the diagnosis heading. Give the established portion of the chain, the competing explanations or missing link, and why existing evidence leaves the question open. Under **Recommended Next Steps**, name the most useful observation or experiment and what each outcome would tell us. Keep any recommendations conditional on the evidence they require.

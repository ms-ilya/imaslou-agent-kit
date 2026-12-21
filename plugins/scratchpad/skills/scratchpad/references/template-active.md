# Active Scratchpad Template

Include only sections with content. Keep the user's plan verbatim.
Omit optional fields that lack evidence.

```markdown
# SP: [Issue Name]

## Status
investigating

## Issue Description
[Describe the failure and the conditions that trigger it.]

## Error / Symptom
[Optional. Key error message or observable symptom. 1-2 lines, not full stack trace.]

## Edge Cases / Test Scenarios
- [ ] [Scenario 1]
- [ ] [Scenario 2]

## Related Files

### Investigated
- `path/to/file.ts` — `functionName()` — what it does

### Changed
- `path/to/file.ts` — what was modified

### Root Cause
- [Demonstrated cause and supporting evidence, or a cause attributed to the user. Include a path only if known.]

## Failed Approaches — DO NOT RETRY

### Approach: [Short name]
- **What was tried**: [Action taken]
- **What happened**: [Observed result]
- **Why it's wrong**: [Optional. Supported explanation of the failure]
- **Actual insight**: [Optional. What the evidence established]

## Plan to Fix

## Architectural Decisions (ADRs)

### Decision: [Short title]
[Record the decision. Include the rationale and alternatives only if known.]

## Related Scratchpads
- `SP-other-issue.md` — how it relates
```

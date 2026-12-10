# Resolved Scratchpad Template

When a scratchpad is resolved, it **transforms** from an investigation journal into a clean knowledge artifact. This is the target structure.

## Transformation Rules

Before removing failed-attempt entries, account for each recorded “Actual insight.” Carry its supported lesson into the description or solution. If later evidence supersedes the lesson, record the correction and why. Use past tense and the confirmed fix. Preserve user-written plans and outstanding follow-ups under their existing heading or a Maintainer Notes section, with their original status and ownership. Only an actual architectural decision belongs under ADRs. Include its rationale, consequences and alternatives when grounded in the record. Keep the checked state of each test scenario. Consent to archive with an outstanding case leaves that case unchecked. Drop the Investigated list and retain Changed and Root Cause paths when supported.

## Template

```markdown
# SP: [Issue Name]

## Status
resolved

## Description
[What happened, why, and how it was resolved. Include relevant lessons.]

## Solution
[What was done to fix it. Direct, no false starts.]

## Edge Cases / Test Scenarios
- [x] [Scenario 1: confirmed working]
- [ ] [An outstanding scenario, if any]

## Related Files

### Changed
- `path/to/file.ts` — what was modified

### Root Cause
- `path/to/file.ts` — `functionName()` — root cause explanation

## Architectural Decisions (ADRs)

### ADR: [Title]
**Status**: Accepted
**Context**: [Why this decision was needed]
**Decision**: [What was decided]
**Consequences**:
- Positive: [...]
- Negative: [...]
**Alternatives Considered**: [What was rejected and why]

## Related Scratchpads
- `SP-other-issue.md` — connection
```


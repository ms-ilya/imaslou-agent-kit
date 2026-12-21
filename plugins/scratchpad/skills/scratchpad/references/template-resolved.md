# Resolved Scratchpad Template

After the confirmed move, summarize the fix in the past tense.

1. Review each recorded “Actual insight” before removing failed attempts.
   Keep supported lessons. If later evidence supersedes a lesson, record the correction and why.
2. Describe the observed problem and confirmed fix. A successful fix alone
   does not establish a cause. Keep user-reported causes attributed.
3. Preserve the user's plan and follow-ups verbatim under their original
   heading or Maintainer Notes. Retain ownership and status.
4. Keep each test's checked state. Approval to archive leaves outstanding checks open.
5. Drop Investigated. Keep supported Changed and Root Cause paths.
6. Include only recorded architectural decisions. Use their actual status.
   Omit unsupported fields and empty sections.

## Template

```markdown
# SP: [Issue Name]

## Status
resolved

## Description
[Symptom, known cause if any, and supported lessons]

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
**Status**: [Recorded status]
**Context**: [Why this decision was needed]
**Decision**: [What was decided]
**Consequences**: [Known benefits or costs]
**Alternatives Considered**: [Recorded options and reasons]

## Related Scratchpads
- `SP-other-issue.md` — connection
```


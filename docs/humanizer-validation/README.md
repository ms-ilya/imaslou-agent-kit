# Humanizer validation

The [plugin guide](../../plugins/humanizer/README.md#local-files-and-verification)
describes the local file formats and safeguards for active runs.

## Verification

Run the [repository checks](../compatibility.md#reproducible-checks). The
Humanizer fixtures exercise source and candidate retention, protected bytes,
review parsing, attempt limits, export identity and package relocation. They
use synthetic reports and require no model or detector calls.

## Limits

- Identical Russian passages can receive different semantic judgments. A false
  failure can force needless revision or retention of the original text.
- Assess naturalness, voice and fidelity with blinded human reviewers across
  the full rewrite workflow. Detector scores cannot establish these qualities.
- Verify host loading separately. See [host verification limits](../compatibility.md#humanizer-checks).

# Humanizer validation

The [plugin guide](../../plugins/humanizer/README.md#local-files-and-verification)
describes the local file formats and safeguards for active runs.

## Verification

Run the [repository checks](../compatibility.md#reproducible-checks). The
Humanizer fixtures exercise source and candidate retention, protected bytes,
review parsing, attempt limits, export identity and package relocation. They
use synthetic reports and require no model or detector calls.

## Editorial comparisons

For a workflow change, give the installed versions the same input and request in fresh chats. Compare the original with both rewrites before revealing the versions. A useful judgment names the phrase that improved or drifted. Allow a tie and a preference for the original. Record delegation and tool calls separately from editorial quality.

| Case | What to listen for or check |
|---|---|
| An informal English email with a tentative ask and an inline command | Keep the relationship between speaker and reader, the hedge, and every byte of the command. Removing an empty introduction should make the ask easier to find. |
| A Russian message with «ты», past-tense gender, a joke and a quoted identifier | Preserve the form of address, speaker, joke and literal text. Read the resulting sentence aloud for idiom and agreement. |
| A full rewrite with repeated paragraph openings and an inclusive deadline | The rewritten note should flow while keeping the deadline inclusive and the responsible person clear. A full rewrite alone can use direct comparison. |
| A bilingual file with conflicting accounts, code and a URL | Retain each account and its attribution, compare fixed spans byte for byte and verify the written file. A judge can assess how the rewrite presents the conflict. Only the source owner can settle a missing fact. |
| A sound passage or a read-only audit | Accept an unchanged passage when warranted. An audit can return zero findings and must leave the file untouched. |

## Limits

- Identical Russian passages can receive different semantic judgments. A false
  failure can force needless revision or retention of the original text.
- Assess naturalness, voice and fidelity with blinded human reviewers across
  the full rewrite workflow. Detector scores cannot establish these qualities.
- Verify host loading separately. See [host verification limits](../compatibility.md#humanizer-checks).

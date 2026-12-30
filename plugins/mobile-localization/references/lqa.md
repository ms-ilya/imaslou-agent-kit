# Linguistic quality review

## Review the candidate independently

1. Reconstruct the intended action and constraints from source, approved
   terms, regional profile and evidence about the screen. Read each variant
   with actual argument meanings. Start without the translator’s reasoning,
   earlier grades or preferred outcome. Label a same-agent check as self-review.
2. Read the candidate on its own. What would someone do, pay, grant or
   lose? Check this reading against the source in both directions. Include
   negation, who acts, optionality, timing, quantities, units and exceptions.
3. Compare neighboring labels, formality and repeated concepts. Account for
   inflected and compound forms, approved names and exceptions. A literal
   term match alone cannot establish the intended sense. Use [the component
   checks](ux.md) for the actual screen. Distinguish a missing fact in the
   source from a translation error.
4. Anchor each objection to a quoted fragment or identifiable omission,
   the applicable rule or observed behavior and its consequence. Give the
   smallest defensible correction when evidence permits it. Repeat affected
   checks on the final wording. A reviewer who proposes a correction becomes
   its author. Give that exact wording to a fresh reviewer for an independent
   verdict.

For consequential copy, give one concrete example of what the person
would expect and what the app does. For instance, “Only the owner can
delete” and “The owner can only delete” restrict different things. Test
a second user and a second action. If evidence cannot distinguish the two
readings, hold and name the decisive missing fact. For a good translation,
cite the verified behavior or wording that supports keeping it.

## Compare plural forms

Read the source forms in `plural_siblings` together. For each reachable
boundary value, select the form in each locale separately. Check explicit
zero handling, decimals and the whole rendered phrase, even with no warning.
English `other` at 21 can become Russian `one`. Russian `few` at 2 and
`many` at 5 both feed English `other`.

For a named substitution, insert each branch into its localized wrapper.
With two counts, also test one item of the first kind and several of the
second, then reverse them. Check the surrounding verb and referents.

A fixed word like “one” must hold for every value reaching that form.
Restore a numeric argument only with the [required evidence](checks.md#plural-review).
If two source forms make different promises that one target form cannot
preserve, hold the item and identify the conflicting values.

## Judge each dimension

Use “Limited defect” for an observable local problem and “Fails” when the
dimension fails its purpose. A valid regional alternative counts as sound.
Leave an unknown dimension unassessed.

| Dimension and weight | Sound | Limited defect | Fails |
|---|---|---|---|
| `meaning` 30% | Both versions support the same decisions and conditions | A secondary nuance shifts without changing a decision | An action, actor, scope, limit or consequence changes or disappears |
| `naturalness` 25% | A local user would recognize the phrasing in this component | A literal idiom or awkward word order slows reading | Calques or a regional mismatch make the message hard to understand |
| `grammar` 15% | Syntax, spelling, case and agreement work with actual values | A typo or inflection error leaves the referent clear | Wrong agreement or structure obscures who or how many |
| `terminology` 15% | Approved concepts, brands and exceptions survive inflection | One unexplained synonym for a known concept | A forbidden name or conflation makes two features indistinguishable |
| `ux` 10% | The component correctly sets expectations and supports the task | The action is understandable only after rereading the adjacent text | The wording sends someone to a wrong or nonexistent step |
| `voice` 5% | Address and vocabulary fit the product and situation | One unmotivated change of register | Blame, pressure or levity undermines an important interaction |

Fidelity carries the most weight because a fluent promise can still be false.
Naturalness comes next because literal translations can slow every interaction.
Grammar and shared terms support comprehension across screens. UX has its own
consequence check regardless of weight. Voice has less weight where equally
sound regional choices exist. Use the weights to prioritize editorial review.
If a numerical diagnostic is requested, multiply each weight by 1, 0.5 or 0
for sound, limited or failed respectively. Sum only for fully assessed rows.
Report the assessed population and exclusions. Scores are reviewer estimates,
never evidence of native proficiency, a release threshold or a way to average
away an error.

## Assign impact separately

| Severity | Decision |
|---|---|
| `blocker` | Stop acceptance of the affected text. Examples include an unsafe instruction, a reversed destructive action, changed price or legal condition, or a broken runtime argument. Technical failures must be resolved separately. |
| `major` | Require correction or resolution before accepting the affected text. Examples include material loss of meaning, conflicting product terms, a misleading action or consequential ambiguity. |
| `minor` | Record a specific local defect with an evidenced correction. Examples include an isolated typo, a clear calque or established punctuation violation. |
| `preference` | Both options work. Keep the existing translation and omit stylistic churn. |
| `none` | No defect found in the checks actually performed. |

Use `context` for evidence gaps and `style` for presentation conventions
outside the six dimensions. Name the missing caller, value, screenshot or
owner decision. Keep unresolved material ambiguity unconfirmed. Escalate
disputed idiom, regulated wording, unverified regional norms and consequential
inferences to a qualified human. Count one root cause once per affected row.
Group repeated issues by locale and concept with sample keys and counts.

**Calibration.** A yearly purchase shows “$48 per year, billed annually”.
“4 $ par mois” drops the billing schedule and changes the displayed amount.
This is a meaning blocker even if the arithmetic is correct. Keep the annual
price and billing interval. A confirmed French help tab reading “Aide”
already names the destination. Preferring “Assistance” without a terminology
rule gives no reason to edit. For “Charge” with no caller,
request the screen or action before choosing between billing and battery use.

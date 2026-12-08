# Discovery before the first question

Use this check for a short request, a full interview and a resumed session.
Repeat the affected parts after an answer or a change in evidence and before
closing discovery. Keep the results in the requested brief or design record.

## Check coverage

Start with the intended outcome and how to verify it. For a brief, check
applicable gaps in scope, flows, data, interfaces, failure cases, quality
constraints, dependencies and terminology. A workshop may need a booking
confirmation and a payer. Inspect a repository only when the outcome depends
on it. Only a spec needs the [full coverage table](../skills/specify/references/coverage-taxonomy.md#the-categories),
scored after grounding.

Distinguish consequential claims by their source.

- **Decision.** Identify who chose the outcome and the words or document that
  establish it. Reuse supported choices, including exclusions.
- **Observed fact.** Name the source opened and what it establishes. Current
  behavior alone cannot authorize a change.
- **Assumption.** State what would fail if it were false, who would notice and
  what evidence could disprove it.
- **Conflict.** Show the incompatible consequences together. Preserve the
  supported parts of each answer while resolving the difference.
- **Outside evidence needed.** Name the missing source, what to check there
  and which result would change the decision. Keep the affected scope open.

## Look for a counterexample

Before asking, test consequential assumptions against the input and relevant
sources. Trace interface changes beyond the named file through exports,
callers, fixtures and tests within scope. For a rename, look for a client
that would break. Open the lines you rely on. Record searches and limits.
An empty local search cannot rule out external consumers.

On resume check whether the prior evidence still applies, especially contracts
or inputs that may have changed. Reopen only affected conclusions. When a file
is missing, inaccessible or outside an explicit scope, state what remains
unverified. Do not treat it as confirmation.

## Test the rules together

Before closing coverage, follow a case where interacting promises and event
order could change the result. At each step identify what each actor knows,
does and sees. Include delayed information and recovery when relevant.

If two promises demand incompatible outcomes, show the sequence and both
consequences in the user's terms. Ask which outcome governs and explain what
the choice changes. For example, an offline buyer may see a sale as final
while the seller sees an earlier revocation as effective. If an existing
decision already resolves the case, apply it without reopening it.

Replay the case with the answer. Replace superseded conclusions in the active
summary, rules and examples. Keep the original answer as history and explain
why the current one governs. Revisit only conclusions that depended on the
changed choice. While a conflict remains, keep it under Open questions in the
brief or on the specification frontier, deferring it with its dependents when
the interview ends. Neither branch is a settled requirement.

## Decide whether to ask

Show the evidence that resolved a concern or exposed a risk. Ask only when
the user can settle a choice that changes the outcome, scope, verification or
cost of reversal. For a hidden caller, show its location and the break, then
ask how to handle compatibility.

Batch independent questions within the skill's limits. Hold dependent questions
until their prerequisites settle. Wait for actual replies. Silence, a likely
answer and a recommendation provide no authority to make a requirement binding.
When a question needs evidence or a different decision maker, record the
specific gap instead of asking the same person again. Offer background when
the user lacks context, without assuming that uncertainty means inexperience.

If evidence settles all material choices, explain why and finish with
**zero questions**. When no useful question remains but a critical fact
is unknown, save the document as provisional. Name the decisive check and
preserve unrelated decisions. For instance, a sample migration can disprove
identifier stability. Only a vendor guarantee covering that migration can
establish it. Hold the dependent import until resolved.

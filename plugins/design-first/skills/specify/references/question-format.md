# Clarification rounds

Ask about one decision per question. Say what the answer changes (R4).
For example, “Billing imports `rate` at `client/billing.py:1`. Removing
`rate` would break that import. Must the old name keep working?”

Base a recommendation on evidence, a constraint or a specific trade-off.
Identify general practice as such. If there is no basis for a preference,
say so. Never invent a benefit, cost or user decision.

## Assemble the round

Resolve facts before the round (R2). Defer new research to the next round.
Ask at most five questions across chat and the picker (R9). Use fewer
when possible. Send one message with the applicable items in this order.

1. In round one, give the findings, paths and questions they settled in
   fewer than ten lines. Skip findings already shown. In round two, refer
   to settled answers by ID.
2. Mention only coverage changes needed for the decision. Keep the table in the record.
3. Number open questions by record ID. Include assumptions only if they affect the choice.
4. In round one, explain that `skip` defers a question and `stop` ends
   the interview and drafts from the available answers.
5. If the picker fits the round, call it once, last. Include the consequence
   in each question so the user can answer from the picker alone.

If the tool is unavailable or the round does not fit, use one numbered
message for the entire round. List options by letter. Put a supported
recommendation first and label it. Accept answers in the user's own words.

Wait for actual replies to all questions, including those in chat. An
asynchronous acknowledgement supplies no answer. Add new questions to
the next round's frontier.

Keep the user's reply verbatim. If they answer with a letter, a short label
or “yes”, put the exact choice it refers to in the `## Settled` title.
For example, `- **Q2 Attempt ceiling (B — at most 5 attempts per row over 24 hours)** → B`
keeps the limit available to the critic. Record the rationale and round
as usual. Preserve qualifications. If the choice is ambiguous, keep it open.

## Host fields

In Codex, follow the available tool's schema and limits. Use a free-text
field for open questions when supported. Omit unsupported fields.

In Claude Code, use `AskUserQuestion` for up to four closed questions
with two to four options each. Keep `header` within 12 characters and
labels within five words. The picker adds Other. Use `multiSelect: true`
only for independent scope or priority selections. Reserve `preview` for
single-choice strategy comparisons of at most 12 lines, without full code.

For example, assume the project already uses a timer to scan checkpoints.

```skeleton
header: "Retry"
question: "What starts a retry? This determines whether the importer needs a queue."
multiSelect: false
options:
  - label: "Periodic scan (Recommended)"
    description: "Reuse the existing checkpoint timer."
  - label: "External queue"
    description: "Add a queue to deliver retry requests."
```

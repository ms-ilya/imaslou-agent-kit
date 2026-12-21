---
name: multi-agent-debate
description: >-
  Convene independent opinions on a decision and synthesize a verdict. Use for
  requested debates, multi-perspective analysis, red teams, steelmanning or
  arguing both sides. Answer ordinary feedback and pros-and-cons requests directly.
argument-hint: "[issue or decision to debate]"
allowed-tools: Read, Write, Agent
---

# Multi-Agent Debate

Help the user make a decision. Participants form their opening recommendations independently. The parent compares them, directs any useful exchange and delivers the verdict.

## Independent openings

Frame the choice, options, constraints and evidence available to everyone. Ask for clarification if different framings would change the decision. For an established factual question, answer from evidence. For a personal decision, give advice in light of the user's priorities.

Use the smallest panel that covers the decision, with at least two independent opinions. Honor requested perspectives and panel size within the supported two-to-six range. Briefly identify the lenses. Choose them for what they might notice. An [optional lens](references/archetypes.md) can supply a good question without assigning an answer. For an explicit steelman or red team, distinguish the argument a participant was asked to develop from the recommendation they actually endorse.

Give each participant the **same decision brief and material evidence**, their own lens, and the bundled participant role. Ask for their recommendation, the strongest evidence for it, and any assumption that would change the action. Withhold the judge's preferred answer and all peer opinions. Dispatch in parallel within host capacity, or queue isolated openings. Count an opening only when the host returns that worker's actual reply. Keep every original response, including agreement and abstentions. Wait for the opening panel to complete or account for a failed participant before sharing any response.

In Claude Code use `Agent` with `subagent_type="multi-agent-debate:debate-agent"`. In Codex, read [the participant role](../../agents/debate-agent.md) and pass its body inline to each fresh worker with inherited history disabled (`fork_turns="none"` when supported). Give workers their source material inline and request a single tool-free reply. Follow the [runtime conventions](../../references/runtime.md) for host differences and model selection. For unavailable isolation or missing replies, use the [failure guidance](references/edge-cases.md).

## Decide whether another round earns its cost

Compare what the participants would actually do under the user's constraints, including timing or a binding condition. Different evidence for the same action, differences in phrasing, and a shared unknown are all reasons to synthesize now. Accept genuine agreement as the result, including when a participant was asked to look for weaknesses.

Run a follow-up **only** when participants made conflicting claims or recommendations, choosing between them could change the verdict, and an exchange can still help resolve it. Identify the actual claims, the decision that turns on them and the specific question the next reply could settle. A single supported minority objection can qualify. If the supplied evidence already settles it, the judge can rule directly. If only new data or a preference from the user can settle it, give the conditional verdict and name what is missing.

Send the focused question and the relevant opposing claim or evidence **only to participants whose response could resolve it**. In Codex continue those same workers with a follow-up that starts a turn. When continuation is unavailable, give a fresh participant its original lens, opening and the disputed point. Let participants revise, retain or qualify their view. Preserve their original position in the record.

Apply the same decision after each exchange. Stop on agreement, an immaterial difference, or a repeated argument with no new way forward. Honor the requested depth. Otherwise use Quick for a straightforward decision and Full for a complex or high-stakes tradeoff. Quick allows at most one follow-up exchange and Full at most two. Either can finish after the openings. For example, two reviewers recommending the same launch with different supporting metrics need no exchange. If one says to launch now and another says the rollback requirement blocks launch, ask about the specific evidence that determines whether it is met.

## Verdict

As judge, lead with the recommended action. If a missing fact or priority
changes the choice, give the action for each relevant condition.

- Give the decisive evidence once. Attribute views fairly. Keep material
  dissent and explain when it would change the decision.
- State confidence (High, Moderate or Low) and why. Count a shared source
  once. Agreement cannot supply a missing measurement.
- Match the requested depth. Omit a round-by-round recap unless requested.
  When quoting participants, use their exact words.

For [post-debate requests](references/post-debate.md), follow the relevant
option. For a [transcript export](references/export-template.md), preserve
the original replies. Use the requested destination or the template's default.

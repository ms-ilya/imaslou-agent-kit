# Multi-agent debate plugin

Get independent opinions on a decision in Claude Code or Codex. The Judge compares the evidence, recommends a course of action and explains what could change the answer.

## Installation and invocation

**Claude Code** — run these commands inside the Claude Code prompt.

```text
/plugin marketplace add ms-ilya/imaslou-agent-kit
/plugin install multi-agent-debate@imaslou-agent-kit
```

**Codex** — run these commands in a terminal with a plugin-capable Codex CLI.

```sh
codex plugin marketplace add ms-ilya/imaslou-agent-kit
codex plugin add multi-agent-debate@imaslou-agent-kit
```

Start a new session. In Claude Code, use `/multi-agent-debate:multi-agent-debate` followed by your question. In Codex, select `$multi-agent-debate` in the picker or type `$multi-agent-debate:multi-agent-debate` in your prompt.

You can also ask to “debate this”, “red team this proposal”, “steelman this option” or “argue both sides”. A plain request for feedback or pros and cons gets a direct answer.

## How a debate works

The moderator frames the decision using your question, constraints and any material you provide. You can request specific perspectives or a panel of two to six. Participants receive the same facts in separate contexts. For example, when deciding whether to delay a launch, one participant might examine customer commitments and another the team's ability to roll back. Each forms an opening opinion before seeing anyone else's. If you ask for a steelman, the verdict distinguishes the best case for an option from the participant's own recommendation.

If the openings support the same decision and no consequential question remains for the panel, the Judge can give the verdict immediately. If they differ, the moderator identifies the specific claim that could change the recommendation and asks the relevant participants to address it. They can challenge the evidence, concede a point or revise their recommendation. When the deciding fact is missing, the Judge identifies what would settle it.

| Depth | After the independent openings |
|---|---|
| Quick | Up to one targeted exchange if it could resolve a material disagreement. |
| Full | Up to two targeted exchanges. A second exchange needs a remaining disagreement and something new to resolve it. |

The verdict gives the recommendation and its rationale, states how confident the Judge is, and preserves any dissent that would matter to the decision. Agreement can come from a shared, untested assumption. If the recommendation depends on that assumption, the verdict says so.

## Example requests

- “Run a Quick debate on moving our release day from Friday to Tuesday. Consider customer schedules and on-call coverage.”
- “Red team this migration plan. We need to restore service within 20 minutes if the migration fails.”
- “Run a Full debate on building or buying the scheduling tool. Include a maintenance perspective and use the attached cost estimates.”

Afterward, you can ask to go deeper on an open question, challenge the verdict with a new constraint or add a perspective. Ask for an export to save the actual participant replies, any exchanges that took place and the verdict in `debate-[topic-slug].md`.

## Host behavior

The moderator reads the supplied material and dispatches the bundled `debate-agent` role to fresh workers, queuing participants when slots are limited. Participants receive the material inline and are instructed to return one text reply without tools. Claude Code also restricts their tools and turn count through role metadata. Codex passes the instructions to its workers, whose permissions come from the host. A run with fewer than two independent openings discloses the limitation.

Model selection follows your host configuration, including subagent defaults and supported models you explicitly request. See the [runtime conventions](references/runtime.md).

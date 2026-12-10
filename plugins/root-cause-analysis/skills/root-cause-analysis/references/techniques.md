# Choosing an investigation technique

Choose a technique for the question still open. These examples show what a check can establish.

| Question | Useful comparison | What it establishes |
|---|---|---|
| Did a release introduce the regression? | Run the same failing input against known good and affected revisions in isolation. If they differ, narrow to the relevant change and trace its effect. | The difference localizes the regression. Calling a particular commit causal requires connecting its change to the failing path. |
| Why does a failure appear only in one environment? | Compare effective settings, dependency versions or input shapes for a failing run and a comparable healthy run. Vary the suspected difference alone where feasible. | If the outcome follows that difference, the mechanism gains support. If other conditions also changed, record the confounder. |
| Why is a failure intermittent? | Compare event order in passing and failing traces. If possible, replay the distinguishing order under controlled conditions. | A forced ordering can demonstrate a race. A clean rerun alone says little about an intermittent cause. |
| Why did the impact persist after the trigger cleared? | Align the initiating event, first user-visible failure and recovery signals. Trace queues, retries or dependent services only where the timeline points to them. | A backlog or retry policy may explain the duration even when another event initiated the failure. |

**5 Whys** helps when each answer raises a deeper question that changes the remedy. Stop or branch at the limit of the evidence. For example, a trace can show an item expired in a queue. Queue depth and arrival rate could distinguish a traffic burst from slowed processing. An absent queue alert could explain late detection if the timeline supports that link.

**Fishbone analysis** helps when plausible explanations cross boundaries. Consider code, data, infrastructure, operating procedures or the information available to people at the time. Pursue branches that make different predictions. Explain the conditions people worked under and ground process-related findings in evidence.

For a missing source at a service boundary, identify the request, time window and observation that would distinguish the remaining explanations. This gives the owner a specific question to answer.

These comparisons draw on [Google SRE's troubleshooting method](https://sre.google/sre-book/effective-troubleshooting/), [OpenAI's production investigation with Codex](https://developers.openai.com/blog/production-monitoring-with-codex), and [GitHub's analysis of a network partition and prolonged recovery](https://github.blog/news-insights/company-news/oct21-post-incident-analysis/).

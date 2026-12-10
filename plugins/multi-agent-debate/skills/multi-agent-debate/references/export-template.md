# Export a debate

On request, write `debate-[topic-slug].md` in the current working directory, or use the user's chosen destination. If that path is occupied, use a fresh filename and tell the user where the transcript went, unless they requested an update to that file. Record the mode, panel and completed rounds. Include a date when supplied by the user or verified against the host clock. Preserve the participants' words when exporting a transcript. If the user asks for a summary, label paraphrases accordingly.

```markdown
# Debate — [decision]
[Quick or Full, panel members with their lenses, and date if available]

## Independent openings
[Each responding participant's name and original response]

## Focused exchange — [disputed question]
[Include this section only for an exchange that occurred. Identify who was asked,
what claim could change the decision, and the responses actually received.
Repeat only for another actual exchange.]

## Verdict
[Recommendation, decisive evidence, confidence, and relevant conditions.
Include material dissent or missing coverage when present.]
```

Record an unavailable reply as missing. For an openings-only debate, go straight from the openings to the verdict.

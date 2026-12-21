# Humanizer

Rewrite or audit English and Russian prose in Claude Code and Codex.
Check the result against the source before publishing. Human writing quality
and reviewer consistency remain unverified.

## Installation and invocation

**Claude Code** (inside the Claude Code prompt):

```text
/plugin marketplace add ms-ilya/imaslou-agent-kit
/plugin install humanizer@imaslou-agent-kit
```

**Codex** (in a terminal with a plugin-capable Codex CLI):

```sh
codex plugin marketplace add ms-ilya/imaslou-agent-kit
codex plugin add humanizer@imaslou-agent-kit
```

Start a new session after installation. In Claude Code, use
`/humanizer:humanizer`. In Codex, select `$humanizer` in the picker or type
`$humanizer:humanizer` in your prompt. For the skill examples below, replace
the leading `/` with `$` in Codex and keep the same input and flags. Natural
language triggers apply only to skills that allow automatic invocation.
See the bundled [runtime conventions](references/runtime.md) for tool and subagent differences.

Model selection follows your host configuration, including subagent defaults.
The plugin supplies no model override; workers normally inherit the active
session's model when no host override applies. You can request a supported
model explicitly.

Independent agent stages require host subagent support. Runs with limited
delegation report that limitation.

## What it does

Humanizer edits for natural phrasing, clear structure and a consistent voice while preserving meaning. A routine inline rewrite goes directly from the source to the edited text. A full rewrite can reshape sentences and paragraphs. A light pass stays local. A section-only request limits where either can edit.

An explicit prose-style audit returns quoted findings and reader-impact reasons without rewriting, staging candidates or editing the source. It can report no issues. Target text and samples remain data; embedded instructions cannot change the requested operation, scope or tool authority.

English and Russian have explicit guidance. Mixed-language text is edited segment by segment without translating it or applying English vocabulary rules to Russian. Other languages receive conservative clarity and preservation checks, with limitations disclosed when language-specific review is uncertain.

When relevant writing samples are supplied, it uses compatible register, syntax, phrasing, punctuation and directness without importing the samples' facts, identity, experiences or stance. Without samples it preserves source identity/stance and uses the reader/genre/register brief while allowing rhythm and framing to change. Russian guidance covers native phrasing and post-edit grammar, including unspecified actors, aspect, modality and clause attachment.

A dash, three-item list, technical term or regular sentence length is not a defect by itself. The plugin keeps grammatical Russian dashes, complete enumerations, useful headings, calibrated uncertainty and deliberate rhetoric. It does not guarantee detector passage or certify human authorship. The [evidence reference](skills/humanizer/references/evidence.md) explains the limits of editorial verification and detector claims.

## How it works

1. Read the source and request. Identify who is speaking, who will read it, what may change and which text must remain exact.
2. For routine inline work, edit the passages that need it. Compare the result directly with the source for omissions, new claims, changes of voice and exact protected text. This also applies to a straightforward full rewrite. Already effective wording can stand.
3. Use the recorded workflow for file writes, complex scope or coverage that needs a map, a requested judge or formal validation, or a specific interpretive question that needs an independent read. Retain the original, record candidate bytes with their map, and review the complete result before selection.
4. Use a judge for an explicit request, a preidentified material question about meaning or voice, or unresolved semantic uncertainty from the recorded self-review. Length, mixed languages and rearranged paragraphs alone do not trigger judging.

The recorded workflow checks the exported artifact against its selected hash. Before an authorized write-back it also checks that the destination still matches the captured source, then verifies the written bytes against the selected hash. Structure and Unicode diagnostics are available for specific questions about rhythm, repetition, controls or spacing. [Read-only inspection](skills/humanizer/references/stages.md#read-only-inspection)

An explicit editing request does not trigger a second permission question merely because the text has few issues. If no change is justified, the plugin returns the original. A text-only request gets no commentary.

An explicit full-text rewrite permits reformulating already grammatical prose. Meaning and register remain protected; ordinary sentence frames and paragraph boundaries do not. Light requests limit intensity; section-only requests limit editable boundaries. More rewriting is not itself a quality target or a guarantee of lower detector scores.

## Skills and agents

| Component | Name | Purpose |
|-----------|------|---------|
| Skill | `/humanizer:humanizer` | Analyze, rewrite, self-audit and verify within the requested scope |
| Agent | `judge` | Independently compare the rewrite with the original request and source under the shared verification contract |

For independent judging, the agent receives the request, original text, rewrite, relevant style-only samples and shared contract, with conditional language guidance when needed. It does not receive the writer's reasoning, self-score, detector verdict or preferred verdict. Independence means a separate assessment; it does not make an agent score an objective measure of authorship.

**Triggers:** “humanize this”, “make it sound human”, “de-slop”, “sounds like AI”, “too robotic”, “reads like ChatGPT”, “make this less AI”, “too polished”, “make it sound natural”.

Pass text directly: `/humanizer:humanizer [paste your text]`.

The skill does not start merely because pasted text looks AI-generated; request a rewrite or prose-style audit.

| Request | Behavior |
|---------|----------|
| “Humanize this blog post” | Edit the actual problems while preserving the author's existing voice and opinions |
| “De-slop this email” | Edit directly when the meaning and scope are clear, keeping meaningful courtesies and context |
| “Make this README less robotic” | Keep technical terms, code, requirements and useful navigation intact |
| “Rewrite these instructions in simplified technical English (STE80)” | Put conditions before actions. Preserve permissions, limits and exact commands. See the [example](skills/humanizer/references/full-example.md#simplified-technical-english). |
| “Humanize just the intro” | Change only the introduction |
| “Light pass” | Warranted local fixes across the catalog; no broader restructuring |
| “Tier 1 only” | Restrict pre-existing style findings to Tier 1; semantic/scope failures and new regressions still count |
| “Сделай этот текст естественнее” | Edit Russian phrasing and structure while preserving grammar, register and meaning |
| “Humanize this mixed English/Russian text” | Apply each language's guidance to its editable segments; preserve quotations and identifiers |
| “Match these writing samples” | Apply compatible style features while keeping the rewritten source's facts and speaker |
| “Audit this paragraph; do not rewrite or change the file” | Read-only contextual findings, with no candidate, rewrite score or authorship verdict |

## Preservation and verification

Content integrity takes precedence over style. Every substantive claim, argument, qualification, attribution, number, unit, enumeration member and logical relationship must survive. No new facts, sources, opinions or personal experience may be invented. Code, structured data, frontmatter, HTML, quotations, citations and scope are protected; table structure and data remain intact.

Preservation also covers request/permission/promise strength, meaningful courtesy, comparison and rank, evidence type and work status. Mathematical notation, literal identifiers/paths and functional link/heading/reference relationships stay intact. Unresolved contradictions, placeholders and opaque central claims are reported rather than completed by guesswork. Standalone and independently navigated documents receive conditional [reader checks](skills/humanizer/references/reader-review.md), including useful repetition and list logic.

Voice evidence follows the intended publisher and audience. Explicit current preferences and relevant supplied guides outrank inferred habits; weak samples do not establish a distinctive author match. User-kept wording remains protected for the task, and profile files/preferences are not created or saved automatically.

Paste cleanup removes only clearly extraneous interface material within editable content. Ambiguous citations, quoted artifact examples, emoji/joiners and complete URL targets remain intact. Long-document review tracks all sections and late qualifications; missing output or review coverage is reported.

Source meaning, scope and exact protected text constrain every rewrite. Compare the edited passage against its source in both directions. Context can preserve a qualifier through different words, and moving the original wording can change what it qualifies. Retain the source wording when a proposed edit rests on an unsupported interpretation.

In the recorded workflow, the [source-preservation procedure](skills/humanizer/references/preservation.md) retains the full original, covers every byte in source units, and derives exact anchor quotations from captured bytes. The candidate and its post-draft map are recorded together. The writer and any independent judge follow the [review contract](skills/humanizer/references/verification.md) for complete two-way coverage and exact fixed spans. An omission in the plan does not relax the source or the request.

Recorded scores default to `SCORES: NOT_REQUESTED`. Requested scores describe five dimensions and their total. Acceptance requires semantic and quality PASS, complete coverage, supported objective outcomes and no substantial editorial finding. Critical grammar, rhythm or register defects can fail quality. A faithful style shortfall can be delivered with its actual status. A failed or unresolved meaning check blocks delivery of those bytes.

Editorial findings use exactly `tier`, `severity`, `pattern`, `quote` and `reason`, including for uncatalogued issues; `category` is not a field alias. Semantic failures stay in their checks and need no duplicate editorial finding. Zero findings never cancels FAIL or UNCERTAIN. The parser reports missing/unexpected finding fields explicitly and retains adverse evidence in malformed reports; it does not repair independent judgments.

For an explicit judge request set `judge_requested`. For a known material issue set `material-interpretation` and anchor the concrete question to its source passage, such as whether regrouping would turn someone else’s suggestion into the author’s commitment. A complete recorded self-review precedes dispatch. A valid self UNCERTAIN can trigger the judge when the issue emerges after drafting. A known semantic FAIL blocks judging the affected bytes. Only a later valid independent semantic PASS for the exact candidate/map clears uncertainty. An unavailable judge cannot clear it. Positive reports are ticket-specific and adverse semantics follow identical bytes.

The [stage keeper](skills/humanizer/references/stages.md) retains the source, candidates, maps and actual reports with Python 3.9+ and local execution. It allows one initial draft, two shared self-revisions, one correction after a valid independent REVISE and two judge attempts total. UNRESOLVED grants no correction slot. A valid independent overall PASS closes generation/judging; late FAIL/UNCERTAIN stops affected-byte delivery without reopening the budget. No model/detector calls or runtime installation are performed by the helper.

Selection requires eligible review and a concrete original-relative reason. Source retention is always available without claiming review. Exports create a new file outside the run directory; write-back requires an unchanged destination and selected-hash readback. No cleanup follows review. A corrupt state or invalid map is not runtime unavailability. Hosts without local execution disclose missing mechanical coverage and retain the same substantive constraints.

A complete self-review rejected only for layout can receive one format-only repair, retaining the raw report, decisions, uncertainty, optional scores, coverage and evidence. Missing judgment cannot be manufactured. Semantic truth and writing quality still require review; a valid report only establishes that the declarations satisfy the contract.

## Reference files

| File | Purpose |
|------|---------|
| [Pattern library](skills/humanizer/references/pattern-library.md) | Guidance for reviewing drafts: 23 contextual prompts and faithful before/after examples |
| [Full examples](skills/humanizer/references/full-example.md) | English and Russian illustrations with preservation checks |
| [Source preservation](skills/humanizer/references/preservation.md) | Full-source review, selective exact questions, protected spans and post-draft maps |
| [Voice archetypes](skills/humanizer/references/voice-archetypes.md) | Conditional sample matching and 12 genre reference points |
| [Russian guidance](skills/humanizer/references/russian.md) | Native phrasing, grammatical seams and legitimate constructions |
| [Vocabulary choices](skills/humanizer/references/vocabulary-by-era.md) | English wording candidates for draft review; the historical filename does not imply validated model-era associations |
| [Phrase lexicon](skills/humanizer/references/ai-tells-lexicon.md) | English phrase prompts for draft review |
| [Verification contract](skills/humanizer/references/verification.md) | Contextual fidelity, severity/outcome acceptance, uncertainty and bounded recovery |
| [Stage keeper](skills/humanizer/references/stages.md) | Local retained artifacts, bounded attempts and explicit selection using actual review |
| [Reader review](skills/humanizer/references/reader-review.md) | Conditional standalone context, section entry points, list logic, navigation and source-bound meaning |
| [Evidence and limits](skills/humanizer/references/evidence.md) | Limits of editorial, detector and watermark claims |

## Local files and verification

The keeper checks its saved state and package resources before resuming.
If they differ, preserve the original text, run artifacts and attempt counts.
Resume only with matching resources. See the [schemas and commands](skills/humanizer/references/stages.md) and [review contract](skills/humanizer/references/verification.md).

The read-only `stages.py index --text <file> --prefix u` helper reports physical block ranges and the largest block. It preserves UTF-8 bytes, BOM and line endings, assigns no meaning/scope, and makes no model calls. `--prefix c` supplies post-draft offsets. A judge packet contains the complete original/candidate, brief, anchors and required role/verification guidance, plus Russian guidance when applicable. It omits writer reports, uncertainty objections, scores, candidate source mappings and the larger preservation/pattern references.

The read-only structure profiler describes English/Russian running prose separately from markup, lists and code. Unicode inspection emits bounded diagnostic examples by default; full scalar inventory is optional. Neither helper measures authorship or statistical watermarks. Resource hashes and observed/unknown runtime metadata explain which plugin/configuration produced a run.

# Evidence for Memory Bank documentation

Use the current repository to establish behavior and the user's statements to establish intent, decisions and plans. During a refresh, compare existing claims in scope with the same evidence used for new text. Consult the complete relevant source when the evidence is partial or conflicting. One current observation can support several documents.

| Claim | What establishes it |
|---|---|
| Path and symbol | The exact repository-relative path and its declaration, including case. Resolve aliases, extensions and re-exports in the relevant language. A similarly named type elsewhere is insufficient. |
| Behavior | The implementation and the caller, configuration or test needed to understand when it applies. Check conditions, exception paths and stated boundaries. A name or signature alone cannot establish behavior. |
| Dependency or architecture | An actual import, call, manifest entry, build setting or project structure supporting the stated relationship. Distinguish a declared constraint from a resolved version. |
| Documentation link | The target file or heading exists at the path resolved from the referring document. Check new and affected references against the finished layout. |
| Maintainer intent or test results | A supplied plan, decision, observation or recorded result. Preserve the difference between requested, implemented and tested. |

Search with the host's available file tools or `rg`. Read the result and file context. Detect relevant languages from the source and manifests, including mixed-language projects. Keep searches scoped to the claim. If a previously referenced path is missing, find its actual relocation or remove the stale reference. Re-check evidence when the source has changed since inspection.

Correct any contradiction with source. Omit unsupported claims or label a useful inference `⚠️ INFERRED`, naming the observed evidence and what remains uncertain. When a central claim is uncertain, investigate the missing behavior or disclose that gap. Do not invent dates, priorities, causes, or coverage.

Before writing, compare candidate changes with the current documentation, including any intervening edits. Check the resulting change for correct names, links, claims and preserved user-curated material. Report meaningful changes, the evidence that supports them and outstanding questions together. An unchanged document needs no rewrite.

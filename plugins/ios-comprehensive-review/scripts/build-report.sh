#!/bin/bash
# ABOUTME: Merges the analyzers' findings and the verifiers' verdicts into the final markdown review report.

set -euo pipefail
source "$(dirname "$0")/review-artifacts.sh"

DIR=".ios-review-temp"
CONTEXT="$DIR/pr-context.json"
REPORT="$DIR/ios-review-report.md"
mode=${1:-write}
case "$mode" in write|--check-complete) ;; *) echo "Unexpected report mode" >&2; exit 1 ;; esac

if [[ -L "$DIR" || -L "$CONTEXT" || ! -f "$CONTEXT" ]] ||
   ! jq -es 'length == 1 and (.[0].changed_files | type == "array")' "$CONTEXT" >/dev/null; then
    echo "build-report: invalid review context. Run the extract stage first." >&2
    exit 1
fi

if [[ -e "$REPORT" || -L "$REPORT" ]] && ! is_review_report "$REPORT"; then
    echo "Unrecognized review report at $REPORT; preserving it" >&2
    exit 1
fi

shopt -s nullglob
FINDING_FILES=("$DIR"/review-*.json "$DIR"/{dry,breaking,solid}-analysis.json)
VERDICT_FILES=("$DIR"/verdicts-*.json)

# An agent that was cut off can leave a file that is not valid JSON. Such a file
# is named in the report instead of failing the build: the rest of the review is
# still worth reading, and a review that hides a file it could not read looks
# like a clean one.
READABLE=()
UNREADABLE=()
for file in ${FINDING_FILES[@]+"${FINDING_FILES[@]}"} ${VERDICT_FILES[@]+"${VERDICT_FILES[@]}"}; do
    [[ -e "$file" || -L "$file" ]] || continue
    if is_review_result "$file"; then
        READABLE+=("$file")
    else
        UNREADABLE+=("$(basename "$file")")
    fi
done

UNREADABLE_JSON='[]'
if [ ${#UNREADABLE[@]} -gt 0 ]; then
    UNREADABLE_JSON=$(printf '%s\n' "${UNREADABLE[@]}" | jq -R . | jq -s .)
fi

# Verdicts decide what is shown. "refuted" moves a finding to its own section,
# "confirmed" shows it as is, and a critical or warning finding with any other
# verdict, or none, is shown marked unverified. Nothing is dropped silently.
#
# The report and the one-line summary come out of one pass as one object, so the
# counts printed to the terminal cannot disagree with the counts in the file.
RESULT=$(jq -L "$(dirname "$0")" -n \
    --slurpfile context "$CONTEXT" \
    --argjson unreadable "$UNREADABLE_JSON" '
    include "verdicts";

    def blockquote: split("\n") | map("> " + .) | join("\n");

    def render:
        "### \(.category)\n"
        + "**File:** `\(.file):\(.line)` | **Agent:** \(.agent)\n\n"
        + .issue + (if .unverified then " (unverified)" else "" end) + "\n\n"
        + "> **Evidence:**\n"
        + (if (.evidence // "") == "" then "> No code evidence provided" else (.evidence | blockquote) end)
        + (if (.fix // "") == "" then "" else "\n\n**Fix:** \(.fix)" end)
        + "\n\n---\n";

    def section($title; $items):
        if ($items | length) == 0 then ""
        else "## \($title)\n\n" + ($items | map(render) | join("\n")) + "\n" end;

    def finished:
        .status == "completed" or (.status == "skipped" and .agent != "finding-verifier");

    # Assign the canonical output to each expected source before counting it.
    def file_coverage($pr; $outputs):
        ($outputs | map({key: .source, value: .doc}) | from_entries) as $results
        | [$pr.changed_files | to_entries[] | select(.value.change_type != "deleted")
            | {index: .key, path: .value.path, name: (.value.path | sub("\\.swift$"; "")
                | gsub("/"; "--") | gsub(" "; "__") | gsub("[.]"; "_DOT_"))}] as $files
        | ($files | group_by(.name) | map(select(length > 1) | .[0].name)) as $collisions
        | [$files[] | . as $file
            | (if $collisions | index($file.name) then ".\($file.index)" else $file.name end) as $name
            | $results["review-\($name).json"] as $result
            | select(($result.agent == "file-analyzer"
                      and ($result | finished)
                      and all($result.findings[]?; .file == $file.path)) | not)
            | $file.path] as $missing
        | {expected: ($files | length), reviewed: (($files | length) - ($missing | length)), missing: $missing};

    $context[0] as $pr
    | [inputs | {source: (input_filename | sub(".*/"; "")), doc: .}] as $files
    | [$files[] | select(.doc | finished | not)
       | "- `\(.source)` (\(.doc.status // "missing status"))"] as $incomplete
    | ([$files[] | .doc | recorded_verdicts | {key: .id, value: .}] | from_entries) as $verdicts
    | [ $files[]
        | .source as $source
        | (.doc.agent // "unknown") as $agent
        | .doc.findings // []
        | to_entries[]
        | .value + {id: "\($source)#\(.key)", agent: $agent}
      ]
    | unique_by([.file, .line, .issue, .agent])
    | map(. + {verdict: ($verdicts[.id].verdict // "none"), reason: ($verdicts[.id].reason // "")})
    | map(. + {unverified: (.severity != "suggestion" and .verdict != "confirmed" and .verdict != "refuted")}) as $all
    | ($all | map(select(.verdict == "refuted"))) as $dropped
    | ($all | map(select(.verdict != "refuted"))) as $kept
    | ($kept | map(select(.severity == "critical"))) as $critical
    | ($kept | map(select(.severity == "warning"))) as $warning
    | ($kept | map(select(.severity == "suggestion"))) as $suggestion
    | ($kept | map(select(.unverified)) | length) as $unverified
    | file_coverage($pr; $files) as $coverage
    | $coverage.expected as $expected | $coverage.reviewed as $reviewed
    | {
        complete: ($reviewed == $expected and ($unreadable | length) == 0 and ($incomplete | length) == 0
                   and all($all[] | select(.severity != "suggestion"); .verdict != "none")),
        report: (
            (if $pr.pr_number > 0 then "# iOS Review: #\($pr.pr_number) - \($pr.title)" else "# iOS Review: \($pr.title)" end) + "\n\n"
            + "**Author:** \($pr.author) | **Branch:** \($pr.head_branch) → \($pr.base_branch) | **Files:** \($pr.changed_files | length)\n\n"
            + "## Summary\n\n"
            + "| Severity | Count |\n|----------|-------|\n"
            + "| Critical | \($critical | length) |\n"
            + "| Warning | \($warning | length) |\n"
            + "| Suggestion | \($suggestion | length) |\n\n"
            + section("Critical Issues"; $critical)
            + section("Warnings"; $warning)
            + section("Suggestions"; $suggestion)
            + (if ($dropped | length) == 0 then ""
               else "## Dropped by verification\n\n"
                    + "A verifier re-read the code and could show these findings were wrong.\n\n"
                    + ($dropped | map("- `\(.file):\(.line)` (\(.agent)) \(.issue)\n  Reason: \(.reason)") | join("\n")) + "\n\n" end)
            + (if ($unreadable | length) == 0 then ""
               else "## Output files that could not be read\n\n"
                    + "These paths did not contain readable review results. Their contents are excluded.\n\n"
                    + ($unreadable | map("- `\(.)`") | join("\n")) + "\n\n" end)
            + (if ($incomplete | length) == 0 then ""
               else "## Incomplete agent outputs\n\n"
                    + ($incomplete | join("\n")) + "\n\n" end)
            + (if ($coverage.missing | length) == 0 then ""
               else "## Files missing a completed review\n\n"
                    + ($coverage.missing | map("- `\(.)`") | join("\n")) + "\n\n" end)
            + "## Statistics\n\n"
            + "Files Reviewed: \($reviewed) of \($expected) | Total Findings: \($kept | length)"
            + " | Unverified: \($unverified) | Dropped by verification: \($dropped | length)"
            + " | Agents: \([$kept[].agent] | unique | join(", "))\n"
        ),
        summary: "Critical: \($critical | length) | Warning: \($warning | length) | Suggestion: \($suggestion | length) | Unverified: \($unverified) | Dropped by verification: \($dropped | length) | Files reviewed: \($reviewed) of \($expected) | Unreadable output files: \($unreadable | length) | Incomplete output files: \($incomplete | length)"
      }
' ${READABLE[@]+"${READABLE[@]}"} </dev/null)

if [[ "$mode" == --check-complete ]]; then
    if ! jq -e '.complete' <<< "$RESULT" >/dev/null ||
       ! jq -r '.report' <<< "$RESULT" | cmp -s - "$REPORT"; then
        echo "Report is incomplete or differs from the current results; retaining intermediates" >&2
        exit 1
    fi
    exit 0
fi

draft=$(mktemp "$DIR/.report.XXXXXX")
trap 'rm -f -- "$draft"' EXIT
jq -r '.report' <<< "$RESULT" > "$draft"
mv -f -- "$draft" "$REPORT"

echo "Report: $REPORT"
jq -r '.summary' <<< "$RESULT"

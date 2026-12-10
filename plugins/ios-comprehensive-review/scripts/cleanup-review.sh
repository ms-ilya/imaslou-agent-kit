#!/bin/bash
# Keep the report and user files. Clear only the artifacts the review owns.
set -euo pipefail
source "$(dirname "$0")/review-artifacts.sh"

dir=".ios-review-temp"
mode=${1:-complete}
case "$mode" in complete|replace) ;; *) echo "Unexpected cleanup mode" >&2; exit 1 ;; esac
if [[ -L "$dir" || ! -d "$dir" ]]; then
    echo "Expected a local review directory" >&2
    exit 1
fi

report="$dir/ios-review-report.md"
if [[ -e "$report" || -L "$report" ]]; then
    if ! is_review_report "$report"; then
        echo "Unrecognized review report at $report; preserving it" >&2
        exit 1
    fi
elif [[ "$mode" == complete ]]; then
    echo "Missing review report; keep the run for resumption" >&2
    exit 1
fi

shopt -s nullglob
artifacts=()
for file in "$dir"/pr-context.json "$dir"/target.json "$dir"/target.diff \
            "$dir"/review-*.json "$dir"/{dry,breaking,solid}-analysis.json "$dir"/verdicts-*.json; do
    [[ -e "$file" || -L "$file" ]] || continue
    if [[ -L "$file" || ! -f "$file" ]]; then
        echo "Unexpected review artifact at $file; preserving it" >&2
        exit 1
    fi
    case "${file##*/}" in
        pr-context.json) signature='(.changed_files | type == "array") and (.signature_changes | type == "array")' ;;
        target.json) signature='(.base | type == "string") and (.head | type == "string")' ;;
        target.diff)
            if [[ -s "$file" ]] && ! head -n 1 "$file" | grep -q '^diff --git '; then
                echo "Unrecognized patch at $file; preserving it" >&2
                exit 1
            fi
            artifacts+=("$file")
            continue ;;
        *)
            if ! is_review_result "$file"; then
                echo "Unrecognized or incomplete artifact at $file; preserving it" >&2
                exit 1
            fi
            artifacts+=("$file")
            continue ;;
    esac
    if ! jq -e "$signature" "$file" >/dev/null 2>&1; then
        echo "Unrecognized or incomplete artifact at $file; preserving it" >&2
        exit 1
    fi
    artifacts+=("$file")
done

if [[ "$mode" == replace ]]; then
    # Save the old run before publishing another target. An interruption
    # while reviewing the new target must leave the previous evidence usable.
    if [[ -f "$report" ]]; then artifacts+=("$report"); fi
    if (( ${#artifacts[@]} )); then
        archive=$(mktemp -d "$dir/previous-review.XXXXXX")
        mv -- "${artifacts[@]}" "$archive/"
        echo "Previous review saved in $archive"
    fi
elif (( ${#artifacts[@]} )); then
    bash "$(dirname "$0")/build-report.sh" --check-complete
    rm -f -- "${artifacts[@]}"
fi

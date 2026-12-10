# Shared checks for files produced by the review stages.
is_review_report() {
    local file=$1
    [[ ! -L "$file" && -f "$file" ]] &&
        head -n 1 "$file" | grep -q '^# iOS Review: ' &&
        grep -qx '## Statistics' "$file" &&
        grep -q '^Files Reviewed: ' "$file"
}

is_review_result() {
    local file=$1 name=${1##*/} agent records
    [[ ! -L "$file" && -f "$file" ]] || return 1
    case "$name" in
        review-*.json) agent=file-analyzer; records=findings ;;
        verdicts-*.json) agent=finding-verifier; records=verdicts ;;
        dry-analysis.json|breaking-analysis.json|solid-analysis.json)
            agent=${name%-analysis.json}-analyzer; records=findings ;;
        *) return 1 ;;
    esac
    jq -es --arg agent "$agent" --arg records "$records" \
        'length == 1 and (.[0] | .agent == $agent and (.[$records] | type == "array"))' \
        "$file" >/dev/null 2>&1
}

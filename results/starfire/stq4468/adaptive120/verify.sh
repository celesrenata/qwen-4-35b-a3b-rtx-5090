#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
cmp v2/adaptive.patch ../../../../patches/starfire/adaptive-verification/0001-greedy-lookup-8-16.patch
python3 -I replay.py ../spec120/20*-starfire-specbalance | cmp - offline.txt
check_run() {
    local folder=$1 table=$2
    python3 -I validate.py "$folder"
    python3 -I analyze.py "$folder" | cmp - "$table.md"
    python3 -I trace.py "$folder" | cmp - "$table-WINDOWS.md"
}
check_run 20*-starfire-adaptive120 PILOT
check_run 20*-starfire-adaptedit LOOKUP
check_run 20*-starfire-adaptneural RESULTS
python3 -I completion.py 20*-starfire-adaptneural | cmp - COMPLETION.md
python3 -I check_archive.py
if [[ $# -ge 1 ]];then
    repo=$(realpath "$1")
    for dir in . v2; do
        (cd "$dir"; git -C "$repo" apply --check "$PWD/adaptive.patch"; bash test.sh "$repo")
    done
    if [[ $# -ge 2 ]];then
        python3 -B review_edits.py "$repo" "$2" 20*-starfire-adapt* | cmp - edit-coverage.txt
    fi
fi

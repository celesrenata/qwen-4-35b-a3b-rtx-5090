set -euo pipefail
runs=$1
py=$2
model=$3
target="$runs/$(cat check.id)"
wait_for() {
    until test -f "$1" && test "$(wc -l < "$1")" -ge "$2"; do
        if grep -q '^exit ' "$target/progress.log";then exit 1;fi
        sleep 2
    done
}
wait_for "$target/shared-split/records.jsonl" 7
"$py" -B detail.py "$runs" original
wait_for "$target/continuation/shared-split/records.jsonl" 7
"$py" -B detail.py "$runs" continuation
python3 -B summary.py > summary.txt
for suite in clean distributed; do
    wait_for "$target/$suite/shared-split/records.jsonl" 24
    python3 -B responses.py "$runs" "$model" "$suite" > "$suite.txt"
done
wait_for "$target/bench/results.jsonl" 4
python3 -B responses.py "$runs" "$model" extended > extended.txt
"$py" -B analyze.py "$runs" "$target" > results.json

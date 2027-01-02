set -euo pipefail
job=$1
py=$2
model=$3
wait_rows() {
    until [[ -e "$1" ]] && [[ $(wc -l < "$1") -ge $2 ]]; do
        if grep -q '^exit ' "$job/progress.log"; then exit 1;fi
        sleep 3
    done
}
for suite in bench long;do
    n=68
    if [[ "$suite" == long ]];then n=32;fi
    wait_rows "$job/$suite/results.jsonl" "$n"
    cp -r "$job/$suite" raw/
    python3 -B metrics.py "$suite" |tee "$suite.txt"
done
wait_rows "$job/shared-fixed/records.jsonl" 25
"$py" -B scores.py "$job" original |tee original.txt
wait_rows "$job/continuation/shared-fixed/records.jsonl" 7
"$py" -B scores.py "$job" continuation |tee continuation.txt
for suite in clean distributed;do
    wait_rows "$job/$suite/shared-fixed/records.jsonl" 24
    python3 -B tasks.py "$job" "$model" "$suite" | tee "$suite.txt"
done

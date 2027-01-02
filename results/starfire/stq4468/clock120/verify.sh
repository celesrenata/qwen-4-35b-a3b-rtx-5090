#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export TZ=America/Los_Angeles
sha256sum -c --quiet SHA256SUMS
python3 -B screen.py | cmp - screen.txt
python3 -B replay.py | cmp - replay.txt
python3 -B shared_replay.py | cmp - shared_replay.txt
python3 -B audit.py
python3 -B report.py "$(cat job.id)" | cmp - RESULTS.md
python3 -B analysis.py "$(cat job.id)" | cmp - CLOCKS.md
python3 -B check_pilots.py
if [[ $# -gt 0 ]];then (cd "$1";sha256sum -c --quiet -) < <(head -2 lock);fi

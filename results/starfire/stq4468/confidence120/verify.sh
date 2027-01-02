#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
python3 -B screen.py | cmp - screen.txt
python3 -B tune.py | cmp - grid.txt
python3 -B tune.py validate | cmp - held.txt
python3 -B audit.py
python3 -B report.py "$(cat job.id)" | cmp - RESULTS.md
if [[ $# -ge 1 ]];then bash test.sh "$1";fi

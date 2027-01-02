#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export TZ=America/Los_Angeles
sha256sum -c --quiet SHA256SUMS
python3 -B screen.py | cmp - screen.txt
python3 -B replay.py | cmp - replay.txt
python3 -B validate.py "$(cat job.id)"
(cd placement;python3 -B validate.py "$(cat job.id)")
python3 -B audit.py
python3 -B analyze.py "$(cat job.id)" | cmp - RESULTS.md
python3 -B analyze.py "placement/$(cat placement/job.id)" | cmp - PLACEMENT.md
if [[ $# -gt 0 ]];then python3 -B sections.py "$1" | cmp - sections.txt;fi

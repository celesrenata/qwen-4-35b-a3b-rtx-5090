#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export TZ=America/Los_Angeles
sha256sum --quiet -c SHA256SUMS
python3 -B screen.py | cmp - screen.txt
python3 -B audit.py
python3 -B report.py "$(cat job.id)" | cmp - RESULTS.md
python3 -B replay.py | cmp - replay.txt
python3 -B timings.py "$(cat job.id)" | cmp - GPU.md
python3 -B compare.py "$(cat job.id)" | cmp - BLOCKS.md
if [[ $# -gt 0 ]];then git -C "$1/port" apply --check "$PWD/wide.patch";fi
if [[ $# -ge 1 ]];then python3 -B sections.py "$1" | cmp - sections.txt;fi

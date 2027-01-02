#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
python3 -B screen.py | cmp - screen.txt
python3 -B audit.py
python3 -B report.py "$(cat job.id)" | cmp - RESULTS.md
python3 -B replay.py | cmp - replay.txt
python3 -B timings.py "$(cat job.id)" | cmp - GPU.md
if [[ $# -ge 1 ]];then python3 -B identity.py "$1" | cmp - identity.txt;fi
python3 -B compare.py "$(cat job.id)" | cmp - BLOCKS.md
if [[ $# -ge 1 ]];then python3 -B sections.py "$1" | cmp - sections.txt;fi

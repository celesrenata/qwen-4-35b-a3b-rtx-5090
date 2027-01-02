#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
python3 -B test.py
python3 -B replay.py | cmp - replay.txt
python3 -B audit.py
python3 -B report.py "$(cat job.id)" | cmp - RESULTS.md
python3 -B paired.py "$(cat job.id)" | cmp - PAIRED.md
python3 -B targets.py "$(cat job.id)" | cmp - TARGETS.md
python3 -B faults.py

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
python3 -B screen.py | cmp - screen.txt
python3 -B test.py
python3 -B rejection.py
python3 -B audit.py
python3 -B report.py "$(cat job.id)" | cmp - RESULTS.md

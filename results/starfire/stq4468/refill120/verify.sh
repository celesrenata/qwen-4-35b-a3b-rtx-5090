#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
python3 -B replay.py
python3 -B audit.py
python3 -B negative.py
python3 -I report.py "$(cat job.id)" | cmp - RESULTS.md

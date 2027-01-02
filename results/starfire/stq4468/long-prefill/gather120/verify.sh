#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
if [[ $# -gt 0 ]]; then python3 -B verify_sources.py "$1"; fi
python3 -I audit_stq_sweep.py 20*-starfire-gather*
python3 -B audit.py
sha256sum --quiet -c SHA256SUMS

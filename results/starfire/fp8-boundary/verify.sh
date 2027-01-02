#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
sha256sum --quiet -c SHA256SUMS
python3 regression.py
python3 sensitivity.py | cmp - sensitivity.txt
python3 traces.py logs | cmp - traces.txt
python3 summary.py rows.csv watch-rows.csv | cmp - summary.txt
python3 - <<'PY'
import hashlib
from pathlib import Path
count=0
for row in Path('lock').read_text().splitlines():
    h,p=row.split()
    if '/inputs/' not in p:continue
    name=Path(p).name
    f=Path(name) if name=='prefill.ids' else Path('../../wildfire/firebreak/workloads')/name
    assert hashlib.sha256(f.read_bytes()).hexdigest()==h
    count+=1
assert count==8
print('8 input fixtures match the frozen manifest')
PY

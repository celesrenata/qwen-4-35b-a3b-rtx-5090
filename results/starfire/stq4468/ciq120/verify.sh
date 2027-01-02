#!/usr/bin/env bash
# Offline checks only. Invoke from the saved campaign directory or via full path.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
first=$(cat job.id)
control=$(cat control.id)
final=$(cat confirm.id)
sha256sum --quiet -c SHA256SUMS
python3 validate.py "$first" | cmp - first-audit.txt
python3 confirm.py "$final" | cmp - confirmation-audit.txt
python3 checks.py "$control" | cmp - boundary.txt
python3 report.py "$first" | cmp - first.md
python3 report.py "$final" | cmp - confirmation.md
python3 replay.py "$first" | cmp - replay.txt
python3 aggregate.py | cmp - aggregate.txt
python3 - <<'PY'
from pathlib import Path
import json
read=lambda name: json.loads(Path(name+'.json').read_text())
before,after=map(read,['before','after'])
assert before.pop('pid')!=after.pop('pid') and before==after and after['smoke']
assert Path('services.txt').read_text().splitlines()==['active']*4
assert len(Path('queue.txt').read_text().splitlines())==3
assert all('succeeded' in r for r in Path('queue.txt').read_text().splitlines())
files={Path(f).name:h for h,f in (line.split() for line in Path('scores.sha256').read_text().splitlines())}
assert files['fp32.bin']==files['again-fp32.bin']==files['prior-fp32.bin']
assert files['x1.bin']==files['repeat.bin']
for mode in ['x1','x2']:
    rows=read(mode)
    assert len(rows)==320 and sum(a==b for _,_,a,b,*_ in rows)==267
assert read('repeat')==read('x1')
print('Verified both campaigns, replay, FP8 summaries and restoration receipts.')
PY

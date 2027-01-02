#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
python3 -I validate.py 20*-starfire-specbalance
python3 -I replay.py 20*-starfire-spec120 | cmp - PILOT.md
python3 -I replay.py 20*-starfire-specbalance | cmp - RESULTS.md
python3 -I marginal.py 20*-starfire-specbalance | cmp - WINDOWS.md
python3 -I - <<'PY'
import json,hashlib
from pathlib import Path
for lock in ['lock','lock2']:
    for line in Path(lock).read_text().splitlines():
        digest,filename=line.split()
        file=Path(filename).name
        if file!='basalt':assert hashlib.sha256(Path(file).read_bytes()).hexdigest()==digest
for path in Path('.').glob('20*-starfire-spec*'):
    assert (path/'progress.log').read_text().splitlines()[-1].startswith('exit 0 ')
    for p in path.glob('*/command.json'):
        cmd=json.loads(p.read_text())
        n,width=p.parent.name.split('-')[-2:]
        for flag,expected in [('--max-running',n),('--spec',width),('--max-context','4096'),('--suffix-draft','3'),('--drafter','dflash2'),('--kv','nvfp4'),('--prompt-cache','0')]:
            assert cmd[cmd.index(flag)+1]==expected
        assert '--greedy' in cmd
a,b,c=[json.loads(Path(f).read_text()) for f in ('before-spec120.json','before-specbalance.json','after.json')]
assert all(a[k]==b[k]==c[k] for k in a if k!='pid')
assert c['smoke'] and c['ready']['ready'] and c['context']==262144
print('Archive and restored runtime verified')
PY

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
python3 -I routing.py | cmp - routing.txt
python3 -I acceptance.py | cmp - acceptance.txt
python3 -I check.py 20*-starfire-foldwave | cmp - timing.txt
python3 -I - <<'PY'
import json,pathlib,hashlib
P=pathlib.Path
run,=P('.').glob('20*-starfire-foldwave')
assert (run/'progress.log').read_text().splitlines()[-1].startswith('exit 0 ')
assert (run/'A.digest').read_bytes()==(run/'B.digest').read_bytes()
for arm in 'AB':
    log=(run/(arm+'.parity')).read_text()
    assert 'FAIL' not in log and log.count('52 / 52 PASS')==2
    assert 'FP16 gather exact PASS' in log and 'Two-expert boundary exact PASS' in log
for line in P('lock').read_text().splitlines():
    sha,name=line.split()
    if name.endswith(('.py','.sh')): assert hashlib.sha256(P(P(name).name).read_bytes()).hexdigest()==sha
a,b=[json.load(open(k+'.json')) for k in ('before','after')]
assert b['smoke'] and b['ready']['ready'] and all(a[k]==b[k] for k in a if k!='pid')
PY
if [[ $# -gt 0 ]];then bash test-policy.sh "$1" | cmp - policy.log;fi
echo 'Replay passed'

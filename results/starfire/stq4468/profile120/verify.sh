#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
python3 -B screen.py | cmp - screen.txt
for dir in . split;do
    (cd "$dir"
     python3 -B validate.py "$(cat job.id)"
     python3 -I - <<'PY'
import hashlib,json
from pathlib import Path
assert __debug__
job=Path(Path('job.id').read_text().strip())
log=(job/'progress.log').read_text().splitlines()
assert log[-1].startswith('exit 0 ')
for line in Path('lock').read_text().splitlines():
    sha,name=line.split()
    assert name+': OK' in log
    if not name.endswith('/basalt') and not name.endswith('.so'):
        assert hashlib.sha256(Path(Path(name).name).read_bytes()).hexdigest()==sha
for path in job.glob('*/command.json'):
    cmd=json.loads(path.read_text())
    assert '--greedy' in cmd
    for k,v in [('--max-running','16'),('--max-context','4096'),('--prefill','2048'),('--spec','14'),('--suffix-draft','3'),('--kv','nvfp4'),('--drafter','dflash2'),('--expert-cache','10240'),('--prompt-cache','0')]:
        assert cmd[cmd.index(k)+1]==v
before,after=[json.loads(Path(f+'.json').read_text()) for f in ('before','after')]
assert after['smoke'] and after['ready']['ready'] and after['context']==262144
assert all(after[k]==v for k,v in before.items() if k!='pid')
PY
    )
done
cmp split/profile.patch profile.patch
cmp after.json split/before.json
python3 -B analyze.py | cmp - RESULTS.md
python3 -B depth.py | cmp - DEPTH.md
echo "All six profiles and service recovery verified"

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
sha256sum --quiet -c SHA256SUMS
python3 report.py | cmp - summary.txt
python3 - <<'PY'
import json
from pathlib import Path
def data(p):return json.loads(Path(p).read_text())
assert __debug__
prior=Path('../longfix16k')
a=data('accuracy.json')
assert a['main']['identical_sets']==4570 and a['main']['sha256']==data(prior/'shared-protected.metrics.json')['scores.bin']
assert a['continuation']['sha256']+' shared-protected/scores.bin' in (prior/'continuation/scores.sha256').read_text()
for suite,n in [('confirm',12),('distributed',7)]:
    assert a[suite]['coding']==12 and a[suite]['retrieval']==n
    assert len(data(suite+'.json'))==24
assert '1048576 values, 8257544 guard words, all passed' in Path('raw/test/progress.log').read_text()
assert Path('code-check.txt').read_text().count(' True ')==8
for suite in ['accuracy','bench','extended','wave','test','reference']:
    assert 'exit 0' in Path('raw',suite,'progress.log').read_text()
h=data('health.json')
assert h['ready']['ready'] and h['smoke'] and h['argv_sha256']==data(prior/'final-health.json')['argv_sha256']
print('Verified archived scores, campaign results, codec check and service health')
PY

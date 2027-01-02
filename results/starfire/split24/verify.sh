#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
sha256sum --quiet -c SHA256SUMS
python3 summary.py | cmp - summary.txt
python3 - <<'PY'
import csv,json,sys,statistics,math
from pathlib import Path
v=Path('../longfix16k')
sys.path.insert(0,str(v.resolve()))
from grade import grade
def load(p):return json.loads(Path(p).read_text())
r=load('results.json')
assert r['protected-split24']==r['p28-split24']
for arm in ['stock','protected','p28']:
    pair=r[arm+'-split24']
    assert pair['sets']==dict(exact=4570,overlap=1)
    for name in ['original','continuation']:
        q=pair[name]
        rows=list(csv.DictReader(open(name+'.csv')))
        assert sum(int(x[arm+'_exact']) for x in rows)==q['exact']
        assert sum(x[arm+'_top']==x['candidate_top'] for x in rows)==q['top1']
        assert math.isclose(statistics.mean(float(x[arm+'_kl']) for x in rows),q['mean_kl'])
        assert math.isclose(math.exp(statistics.mean(float(x['candidate_nll'])-float(x[arm+'_nll']) for x in rows)),q['ppl_ratio'])
    for suite,folder in [('clean','confirm'),('distributed','distributed')]:
        data=load(suite+'-output.json')
        for resp in data.values():
            assert grade(resp['outputs'],load(v/folder/'answers.json'))==resp['grades']
        assert sum(t==data[arm]['tokens'][k] for k,t in data['split24']['tokens'].items())==pair[suite]['same']
    for n,expected in pair['long'].items():
        seq=load('long-output.json')[n]['tokens']
        diff=[i for i,(a,b) in enumerate(zip(seq[arm],seq['split24'])) if a!=b]
        assert len(seq[arm])==len(seq['split24'])==256
        assert expected==dict(first=diff[:1],same=256-len(diff))
before,after=load('before.json'),load('after.json')
assert after['ready']['ready'] and after['smoke']
assert all(before[k]==after[k] for k in ('model','context','engine','argv_sha256'))
assert 'succeeded' in Path('queue.txt').read_text()
print('Verified archived comparisons, task grades, queue completion and FOXFIRE health')
PY

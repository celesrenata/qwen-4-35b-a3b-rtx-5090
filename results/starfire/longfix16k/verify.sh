#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
sha256sum --quiet -c SHA256SUMS
python3 report.py | cmp - summary.txt
python3 layers.py | cmp - layers.txt
python3 - <<'PY'
import hashlib,json
from pathlib import Path
from grade import code,grade
assert __debug__
def get(name):return json.loads(Path(name).read_text())
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
all_arms={f'{family}-{mode}' for family in ('shared','nv') for mode in ('base','e4','protected')}
assert len(list(Path('rows').glob('*.csv')))==11
assert {p.stem for p in Path('continuation/rows').glob('*.csv')}==all_arms
for family in ['shared','nv']:
    scores=get(family+'-protected.metrics.json')
    assert scores['top1']>=446 and scores['kl']<0.003 and abs(scores['ratio']-1)<0.005
    assert scores['score-all']['exact']==1120
    assert scores['kl']<get(family+'-e4.metrics.json')['kl']
    assert get('confirm/'+family+'-base.json')['outputs']==get('confirm/'+family+'-protected.json')['outputs']
assert get('nv-packed.metrics.json')['scores.bin']==get('nv-bf16.metrics.json')['scores.bin']
for d in ['distributed','confirm']:
    prompts=get(d+'/prompts.json')
    assert len(prompts)==24 and all(len(x)==16384 for x in prompts.values())
    assert set(prompts)==set(get(d+'/answers.json'))
    expected=all_arms if d=='distributed' else all_arms|{'nv-packed','shared-bf16'}
    assert {p.stem for p in Path(d).glob('*-*.json')}==expected
for name,v in get('continuation/prompts.json').items():
    assert len(v)==16449 and v[-193:]==get('prompts.json')[name][-193:]
for d,lock,filename in [('.','lock','prompts.json'),('confirm','lock2','clean.json'),('continuation','lock3','continuation.json'),('distributed','lock4','distributed.json')]:
    p=Path(d)
    hashes={Path(n).name:h for h,n in (line.split() for line in (p/lock).read_text().splitlines())}
    assert digest(p/'prompts.json')==hashes[filename]
    for f in [*p.glob('probe*.py'),*p.glob('run*.sh')]:assert digest(f)==hashes[f.name]
    assert 'succeeded' in (p/'queue.txt').read_text() and 'exit 0' in (p/'progress.log').read_text()
assert code('def transform(x): return (x*12+3)%17',[0,12,3,17])
assert not code('def transform(x): return (x*12+4)%17',[0,12,3,17])
assert not code('def transform(x): return eval(x)',[0,12,3,17])
assert not grade({'fetch-0':'222222 111111 333333'},{'fetch-0':[111111,222222,333333]})['fetch-0']['pass']
before,after=map(get,['before.json','final-health.json'])
assert all(before[k]==after[k] for k in ['engine','argv_sha256','context','model'])
assert after['ready']['ready'] and after['smoke']
print('Verified selection, scoring, workload results, manifests and recorded service health.')
PY

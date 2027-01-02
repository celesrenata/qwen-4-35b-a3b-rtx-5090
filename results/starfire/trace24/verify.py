"""Replay archived decode comparisons without a GPU."""
from pathlib import Path
import json,hashlib,numpy as np
assert __debug__
def load(f):return json.loads(Path(f).read_text())
def rows(f):return list(map(json.loads,Path(f).read_text().splitlines()))
data=np.load('trace-evidence.npz')
report=load('trace-results.json')
prior=load('../split24/long-output.json')
logs=rows('logs/trace.jsonl')+rows('logs/narrow.jsonl')
for n,d in report.items():
    paths={}
    for arm in ('protected','p28','split','narrow'):
        row,=[x for x in logs if x['label'].endswith('-'+arm) and x['n']==int(n)]
        paths[arm]=row['tokens']
        assert paths[arm]==prior[n]['tokens'][dict(split='split24',narrow='protected').get(arm,arm)]
        assert d['coverage'][arm]['committed']==2560
        v={k:data[n+'_'+arm+'_'+k] for k in ('sets','blocks','scores','query')}
        assert v['sets'].shape==(2560,512) and np.all(np.diff(v['sets'].astype(int),axis=1)>0)
        meta=d['scores'][arm]
        assert hashlib.sha256(v['query'].tobytes()).hexdigest()==meta['query_sha256']==d['scores']['protected']['query_sha256']
        for block,key in [(d['old'],'before'),(d['new'],'challenger')]:
            x=v['scores'][block]
            rank=int((v['scores']>x).sum())+1
            assert float(x)==meta[key]['score'] and rank==meta[key]['rank']
            assert (block in v['blocks'])==(rank==512)==meta[key]['selected']
            assert np.count_nonzero(v['scores']==x)==1
    for label,pair in d['pairs'].items():
        a,b=label.split('-')
        first=next((i for i,(x,y) in enumerate(zip(paths[a],paths[b])) if x!=y),None)
        assert first==pair['first_output']
        count=2560 if first==None else 10*(first+1)
        diff=np.flatnonzero(np.any(data[n+'_'+a+'_sets'][:count]!=data[n+'_'+b+'_sets'][:count],axis=1))
        assert count==pair['compared'] and len(diff)==pair['changed']
        assert (None if not len(diff) else [diff[0]//10,(diff[0]%10)*4+3])==pair['first_selection']
    print(n,'verified ranks, query, token history and first selection differences')
for suite in ['original','continuation']:
    hashes=load(suite+'-hashes.json')
    assert hashes['narrow']==hashes['p28']==hashes['protected']==load('../split24/'+suite+'-hashes.json')['protected']
r=load('results.json')
assert r['protected-narrow']==r['p28-narrow']
for name in ['original','continuation']:
    x=r['protected-narrow'][name]
    assert x['exact']==x['top1']==448 and x['mean_kl']==0 and x['ppl_ratio']==1
assert r['protected-narrow']['sets']['exact']==4570
h=load('after.json')
assert h['ready']['ready'] and h['smoke'] and h['argv_sha256']==load('../split24/after.json')['argv_sha256']
assert Path('queue.txt').read_text().count('succeeded attempt')==3
print('Verified score parity and service restoration')

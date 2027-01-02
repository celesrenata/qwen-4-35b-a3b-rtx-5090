"""Replay archived decode comparisons without a GPU."""
from pathlib import Path
import json,hashlib,numpy as np
assert __debug__
def load(f):return json.loads(Path(f).read_text())
def rows(f):return list(map(json.loads,Path(f).read_text().splitlines()))
data=np.load('trace-evidence.npz')
report=load('trace-results.json')
prior=load('long-output.json')
logs=rows('deep.jsonl')
for n,d in report.items():
    paths={}
    for arm in ('protected','p28','narrow','refine'):
        row,=[x for x in logs if x['label'].endswith('-'+arm) and x['n']==int(n)]
        paths[arm]=row['tokens']
        saved=load('../long-output.json') if arm=='narrow' else prior
        assert paths[arm]==saved[n]['tokens'][arm]
        assert d['coverage'][arm]['committed']==2560
        sets=data[n+'_'+arm+'_sets']
        assert sets.shape==(2560,512) and np.all(np.diff(sets.astype(int),axis=1)>0)
    for trial,e in d['events'].items():
        idx=e['step']*10+(e['layer']-3)//4
        assert int(n)-1+e['step']==e['position']
        assert d['pairs']['protected-'+trial]['first_selection']==[e['step'],e['layer']]
        a,b=(set(data[n+'_'+k+'_sets'][idx]) for k in ('protected',trial))
        assert sorted(a-b)==e['old'] and sorted(b-a)==e['new']
        for arm,meta in e['scores'].items():
            prefix=n+'_'+trial+'_'+arm+'_'
            assert hashlib.sha256(data[prefix+'query'].tobytes()).hexdigest()==meta['query_sha256']
            sc=data[prefix+'scores']
            for j,r in meta['ranks'].items():
                z=int(j)
                assert float(sc[z])==r['score'] and int((sc>sc[z]).sum())+1==r['rank']
                assert int((sc==sc[z]).sum())==r['tied']
                assert (z in data[n+'_'+arm+'_sets'][idx])==r['selected']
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
    assert hashes['refine']==hashes['p28']==hashes['protected']==load('../../split24/'+suite+'-hashes.json')['protected']
r=load('results.json')
assert r['protected-refine']==r['p28-refine']
for name in ['original','continuation']:
    x=r['protected-refine'][name]
    assert x['exact']==x['top1']==448 and x['mean_kl']==0 and x['ppl_ratio']==1
assert r['protected-refine']['sets']['exact']==4570
h=load('after.json')
assert h['ready']['ready'] and h['smoke'] and h['argv_sha256']==load('../../split24/after.json')['argv_sha256']
assert Path('queue.txt').read_text().count('succeeded attempt')==2
print('Verified score parity and service restoration')
for name in ['clean','distributed']:
    scores=load(name+'-output.json')
    for arm in ('protected','p28'):
        assert scores[arm]['tokens']==scores['refine']['tokens']
        assert scores[arm]['grades']==scores['refine']['grades']
    grades=scores['refine']['grades']
    assert len(grades)==24
    assert sum(v['pass'] for k,v in grades.items() if k.startswith('code'))==12
    assert sum(v['pass'] for k,v in grades.items() if k.startswith('fetch'))==(12 if name=='clean' else 7)
for n,matches in zip(['32768','131072','258048'],[2560,2520,2559]):
    t=prior[n]['tokens']
    assert len(t['refine'])==256 and t['refine']==t['p28']==t['protected']
    assert report[n]['pairs']['protected-p28']['changed']==0
    for arm in ('protected','p28'):
        assert report[n]['pairs'][arm+'-refine']['changed']==2560-matches
    for event in report[n]['events'].values():
        assert len(set(s['query_sha256'] for s in event['scores'].values()))==1
print('Verified task grades, generated tokens and selection counts')

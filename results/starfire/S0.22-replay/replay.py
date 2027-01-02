"""Run from S0.19 with PYTHONPATH=.:../S0.20 python3 -B ../S0.22-replay/replay.py"""
from policy import flag
from simulate import compare,suspicious
import score as g
import json,gzip,hashlib,collections
if not __debug__: raise RuntimeError('Assertions required')
pairs=collections.defaultdict(list)
hashes={}
seen=set()
for r in g.read('../S0.20/receipts.jsonl'):
    if 'hashes' in r: hashes[r['seed']]=r['hashes']
    if 'arm' not in r:continue
    k=r['seed']+r['arm'];i=r['id']
    assert (k,i) not in seen
    seen.add((k,i))
    if k=='ahigh':g.arms[k][i]=r
    else:assert r==g.arms[k][i]
assert len(seen)==435
for s,i,b in map(json.loads,gzip.open('inputs.gz')):
    x=b.copy()
    assert x.pop('reasoning_effort')=='low'
    assert hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()==hashes[s][i]
    a,h=[g.arms[s+k][i] for k in ['low','high']]
    assert a['usage']['prompt_tokens']==h['usage']['prompt_tokens']
    reason=flag(b,a)
    assert suspicious(b,a)==(reason=='original')
    pairs[s].append((i,reason,(g.good(a),a['usage']),(g.good(h),h['usage'])))
assert set(pairs)=={'a','b'}
for s,rows in sorted(pairs.items()):
    assert len(rows)==len(set(i for i,*_ in rows))==145
    for k in sorted(set(r for _,r,*_ in rows)):
        print(s,k,collections.Counter((a[0],h[0]) for _,r,a,h in rows if r==k))
    for name,flags in [('prior',{'original'}),('notes',{'original','overflow'}),('candidate',{'original','overflow','multiple'}),('diagnostic',{'original','overflow','multiple','missing'})]:
        result=compare([(a,h,r in flags,True) for _,r,a,h in rows])
        if name=='prior':assert result['correct']==dict(a=133,b=131)[s]
        print(s,name,json.dumps(result))
    print(s,'best possible choosing either',sum(a[0] or h[0] for _,r,a,h in rows))

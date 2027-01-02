import json,collections
from pathlib import Path
cases=json.load(open('prompts.json'))+json.load(open('short.json'))
refs=json.load(open('oracle.json'))
live=list(map(json.loads,open('rounds.jsonl')))
recheck=list(map(json.loads,open('recheck.jsonl')))
assert len(refs)==len(cases)==28 and len(live)==len(recheck)
prev={}; out={}
for x,y in zip(live,recheck):
 j=x['j'];r=x['r'];k=x['keep']
 assert (j,r)==(y['j'],y['r'])
 assert r==len(prev.setdefault(j,[])) and r<4
 ids=cases[j]+out.get(j,[])
 assert (len(ids)-1,ids[-1])==(x['pos'],x['anchor'])
 a=x['draft'];b=x['rows']
 assert len(a)==7 and len(b)==8 and a[:k]==b[:k] and (k==7 or a[k]!=b[k])
 emitted=a[:k]+[b[k]]
 assert (emitted==y['native'])==y['match']
 out[j]=out.get(j,[])+emitted
 assert out[j]==x['generated']
 assert (out[j]==refs[j][:len(out[j])])==x['ok']
 prev[j].append(x)
assert len(prev)==28
for lo,hi in [(0,16),(16,28),(0,28)]:
 rows=[x for x in live if lo<=x['j']<hi]
 hits=sum(x['keep'] for x in rows)
 print(lo,hi,'windows',len(rows),'kept',hits,'offered',7*len(rows),'mean emitted',round(1+hits/len(rows),3),'hist',sorted(collections.Counter(x['keep'] for x in rows).items()))
 print('fresh mismatches',[(x['j'],x['r']) for x in recheck if lo<=x['j']<hi and not x['match']],'continuous mismatches',[(x['j'],x['r']) for x in rows if not x['ok']])
 print('tokens',sum(len(out[j]) for j in range(lo,hi)))


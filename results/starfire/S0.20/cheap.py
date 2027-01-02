import score as g,hashlib,inspect
from simulate import compare,suspicious
from collections import defaultdict
from pathlib import Path
import json,gzip
D=Path(__file__).resolve().parent
records=list(g.read(D/'none.jsonl'))
hashes={r['seed']:r['hashes'] for r in records if 'hashes' in r}
for r in records:
 if 'arm' not in r:continue
 if r['seed']=='b':assert r==g.arms['b'+r['arm']][r['id']]
 else:g.arms['anone'][r['id']]=r
out=defaultdict(list)
for s,i,b in map(json.loads,gzip.open('inputs.gz')):
 if s!='a':continue
 x=b.copy();assert x.pop('reasoning_effort')=='low'
 assert hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()==hashes[s][i]
 notes=[m['content'] for m in b['messages'] if m['role']=='tool']
 _,ctx,idx=i.split('-')[-3:]
 t=g.t
 rng=t.rngmod.rng(4242 if s=='b' else 2000,'toolcall-v3',int(ctx)*1024,int(idx))
 pair=rng.choice(t.PAIRS3);rng.sample([q for q in t.PROJECTS3 if q not in pair],2)
 planted,_=t.GEN_V3[t.SCENARIOS_V3[int(idx)%12]](rng,pair[0])
 pos=sorted(rng.sample(range(max(2,len(notes)//4+1)),2))
 assert len(planted)==2 and all(n in notes[j] for j,n in zip(pos,planted))
 a,h=[g.arms[s+k][i] for k in ['low','none']]
 old=list(map(g.good,[a,h]))
 g.cases[i].truth['source']=''.join(notes[j] for j in pos)
 assert old==list(map(g.good,[a,h]))
 print('delta',h['usage']['prompt_tokens']-a['usage']['prompt_tokens'])
 u=suspicious(b,a)
 for k in ['all',ctx]:
  for name,use in [('low',False),('none',True),('retry',u),('long',a['usage']['prompt_tokens']>=65536)]:
   out[s,k,name].append(((old[0],a['usage']),(old[1],h['usage']),use,name=='retry'))
for key,items in sorted(out.items()):
 assert len(items)=={'32':125,'128':20,'all':145}[key[1]]
 print(*key,json.dumps(compare(items)))

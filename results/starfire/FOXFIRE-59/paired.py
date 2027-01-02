from observations import read
import json,csv,statistics as st,collections,math
from pathlib import Path
waves=list(csv.DictReader(open('waves.csv')))
rows=list(csv.DictReader(open('requests.csv')))
traces={(t['mode'],t['ledger']):t for t in read('trace.jsonl')}
items=read('on.jsonl')
assert all(x['timings']['cache_n']==x['usage']['prompt_tokens_details']['cached_tokens'] for x in items)
print('streams peak mismatches',[(x['mode'],x['peak']) for x in waves if int(x['peak'])!=int(x['mode'].split('-')[3])])
def digest(r):
 t=traces[r['mode'],r['name'].removeprefix('all-')]
 return t['key'],t['ids']
def key(r):return tuple(r[k] for k in ['effort','k','w','group','kind'])
def median(v,col):return st.median(float(r[col]) for r in v)
def ratio(a,b):return round((b/a-1)*100,2)
def cache(v):return round(100*sum(int(r['cached']) for r in v)/sum(int(r['prompt']) for r in v),6)
arms=collections.defaultdict(list);baseline=collections.defaultdict(list)
for x in rows:
 arms[x['arm']].append(x)
 if x['arm']=='B':baseline[key(x),x['name']].append(x)
for a,v in arms.items():
 print('arm',a,len(v),'valid',sum(int(x['valid']) for x in v),'correct',sum(int(x['correct']) for x in v),'tokens',sum(int(x['output']) for x in v),'reuse',cache(v))
 if a!='C':continue
 for k in ('tool','json'):
  u=[x for x in v if x['kind']==k]
  print(k,len(u),'correct',sum(int(x['correct']) for x in u),'exact vs B',sum(all(digest(x)==digest(b) for b in baseline[key(x),x['name']]) for x in u))
  print('mismatches',[(x['mode'],x['name']) for x in u if x['correct']!='1' or not all(digest(x)==digest(b) for b in baseline[key(x),x['name']])][:16])
out=[]
for g in dict.fromkeys(map(key,arms['C'])):
 v,w=([x for x in arms[a] if key(x)==g] for a in 'BC')
 assert v and w and {x['name'] for x in v}=={x['name'] for x in w}
 a,b=median(v,'latency'),median(w,'latency')
 d=dict(zip(['effort','k','w','group','kind'],g));d.update(B=round(a,4),C=round(b,4),pct=ratio(a,b),wait=round(median(w,'wait'),4),reuse=cache(w),n=len(w))
 out.append(d)
 if g[1:3]==('256','16'):print(*d.values())
assert len(out)==97
with open('changes.csv','w') as f:
 writer=csv.DictWriter(f,fieldnames=list(out[0]));writer.writeheader();writer.writerows(out)
for width in ['1','4','8','16']:
 for kind in ['json','tool']:
  v=[x for x in out if x['w']==width and x['kind']==kind and x['group']!='tools']
  print(width,kind,'median delta %',st.median(x['pct'] for x in v),'lower',sum(x['pct']<0 for x in v),'of',len(v))

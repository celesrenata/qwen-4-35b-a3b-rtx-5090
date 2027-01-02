from metrics import score
import json,sys,csv,statistics as st,collections,math
def read(p):return [json.loads(x) for x in open(p) if x.endswith('\n')]
ts={(r['mode'],r['ledger']):r for r in read('trace.jsonl')}
plan=dict(json.load(open('resume.json')))
raw=read('on.jsonl');final='--final' in sys.argv
if final:
 assert len(raw)==len(ts)==324 and 'PASS campaign' in open('campaign.log').read()
 assert collections.Counter((r['trial'],r['name']) for r in raw)==collections.Counter((m,n) for m,v in plan.items() for n in v)
rows=[];groups=collections.defaultdict(list);refs={};waves=collections.defaultdict(list)
for obj in raw:
 r=score(obj);m=obj['trial'];a,e,k,w,g,i=m.split('-')
 t=ts[m,r['name']];ref=refs.setdefault(r['name'],t)
 assert r['n']==t['n'] and len(t['ids'])==r['output']
 assert t['native']==(a=='D' and r['kind']=='tool')
 assert t['key']==ref['key'] and t['n']==ref['n']
 d=dict(mode=m,name=r['name'],arm=a,k=k,w=w,kind=r['kind'],native=t['native'],parity=int(t['ids']==ref['ids']),ok=r['ok'],correct=r['correct'],prompt=r['n'],cached=r['cached'],output=r['output'],latency=r['latency'],ttft=r['ttft'],first=r['first'],last=r['last'],start=r['start'],end=r['end'])
 rows.append(d);waves[m].append(d)
 if a!='P':groups[k,w,r['kind'],a].append(d)
def tot(v,k):return sum(x[k] for x in v)
def med(v,k):return round(st.median(x[k] for x in v),5)
def save(name,v):
 if not final:return
 with open(name+'.csv','w') as f:
  writer=csv.DictWriter(f,fieldnames=list(v[0]));writer.writeheader();writer.writerows(v)
report=[]
for (k,w,kind,a),v in groups.items():
 d=dict(k=k,w=w,kind=kind,arm=a,n=len(v),median=med(v,'latency'),p95=round(sorted(x['latency'] for x in v)[math.ceil(.95*len(v))-1],5),ttft=med(v,'ttft'),reuse=round(100*tot(v,'cached')/tot(v,'prompt'),6),correct=tot(v,'correct'),exact=tot(v,'parity'),tokens=tot(v,'output'))
 report.append(d)
 if w=='16':print(*d.values())
for a in 'BD':
 v=[r for r in rows if r['arm']==a]
 print(a,len(v),'correct',tot(v,'correct'),'exact',tot(v,'parity'),'tokens',tot(v,'output'),'errors',[(r['name'],r['w']) for r in v if not r['correct']])
save('requests',rows);save('matrix',report)

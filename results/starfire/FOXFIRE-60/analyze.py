from metrics import score,cs
from pathlib import Path
import json,statistics as st,csv,math,sys,collections
final='--final' in sys.argv
from observations import read
def save(name,v):
 if not final:return
 with open(name+'.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=list(v[0]));w.writeheader();w.writerows(v)
plan=dict(json.load(open('resume.json')))
raw=read('on.jsonl')
traces=read('trace.jsonl')
table={(t['mode'],t['ledger']):t for t in traces}
assert len(traces)==len(table)
if final:
 assert len(raw)==len(table)==sum(map(len,plan.values()))==2287
 assert 'PASS campaign' in Path('campaign.log').read_text()
refs={};rows=[];waves=collections.defaultdict(list)
for obj in raw:
 m=obj['trial'];name=obj['name']
 a,e,k,w,g,i=m.split('-');t=table[m,name.removeprefix('all-')]
 r=score(obj);p=t['passes']
 assert name in plan[m] and len(p)>0
 assert t['key']!='other' and t['n']==r['n'] and len(t['ids'])==r['output'],(m,name,t['n'],r['n'],len(t['ids']),r['output'])
 assert t['held']==(e!='off' and r['kind']=='tool'),(m,name,t['held'])
 assert t['native']==(a in 'PDF' and e=='off' and r['kind']=='tool'),(m,name,t['native'])
 assert obj['timings']['cache_n']==r['cached']
 ref=refs.setdefault((e,g,w,name),t)
 assert ref['key']==t['key'],(m,name)
 d=dict(mode=m,arm=a,effort=e,k=int(k),w=int(w),group=g,name=name,kind=r['kind'],ok=r['ok'],valid=r['valid'],correct=r['correct'],parity=int(t['ids']==ref['ids']),prompt=r['n'],cached=r['cached'],output=r['output'],latency=r['latency'],ttft=r['ttft'],passes=len(p),wait=t.get('wait59',0),gap=p[1][0]-p[0][2] if len(p)>1 else 0,pressure=t.get('pressure',0),native=t['native'],start=r['start'],first=r['first'],last=r['last'],end=r['end'])
 rows.append(d);waves[m].append(d)
def med(v,k):return round(st.median(x[k] for x in v),5) if v else None
def tot(v,k):return sum(x[k] for x in v)
def stats(v):
 return dict(n=len(v),correct=tot(v,'correct'),parity=tot(v,'parity'),tokens=tot(v,'output'),reuse=round(100*tot(v,'cached')/tot(v,'prompt'),6),median=med(v,'latency'),p95=round(sorted(x['latency'] for x in v)[math.ceil(.95*len(v))-1],5),wait=med(v,'wait'))
sums=[];groups=collections.defaultdict(list)
for m,v in waves.items():
 if len(v)!=len(plan[m]):
  assert not final
  continue
 assert sorted(r['name'] for r in v)==sorted(plan[m])
 peak=max(sum(z['first']<=r['first']<=z['last'] for z in v) for r in v)
 d=dict(mode=m,wall=round(max(r['end'] for r in v)-min(r['start'] for r in v),4),peak=peak,json=med([r for r in v if r['kind']=='json'],'latency'),tool=med([r for r in v if r['kind']=='tool'],'latency'),**stats(v))
 sums.append(d)
 if not m.startswith('P'):
  for r in v:groups[tuple(r[key] for key in ('effort','k','w','group','kind','arm'))].append(r)
 if '--waves' in sys.argv:print(m,*list(d.values())[1:])
report=[]
for key,v in groups.items():
 d=dict(zip(('effort','k','w','group','kind','arm'),key));d.update(stats(v))
 report.append(d)
 if d['w']==16 and (d['k']==256 or '--all' in sys.argv):print(*d.values())
if final:
 assert len(waves)==len(plan)
 save('requests',rows);save('waves',sums);save('matrix',report)
print('total',len(rows),'waves',len(waves),'problems',collections.Counter((r['effort'],r['arm'],r['correct'],r['parity']) for r in rows if not r['correct'] or not r['parity']))

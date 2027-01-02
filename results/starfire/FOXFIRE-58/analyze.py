from metrics import score,cs
import statistics as st,json,csv,sys,collections,math
from pathlib import Path
final='--final' in sys.argv
traces=list(map(json.loads,open('trace.jsonl')))
table={(r['mode'],r['ledger']):r for r in traces}
assert len(table)==len(traces)
rows=[]
waves=collections.defaultdict(list)
refs={}
for obj in map(json.loads,open('on.jsonl')):
 name=obj['name'];mode=obj['trial']
 arm,suite,i=mode.split('-')
 c=cs[name]
 t=table[mode,name.removeprefix('all-')]
 r=score(obj)
 assert t['n']==r['n'] and len(t['ids'])==r['output'],(mode,name,len(t['ids']),r['output'])
 assert t['held']==(arm=='B' and r['kind']=='tool')
 assert t['stamp']>=r['start']-0.1
 ref=refs.setdefault((suite,name),t)
 assert ref['key']==t['key']
 p=t['passes']
 gap=p[1][0]-p[0][2] if len(p)>1 else 0
 record=dict(mode=mode,suite=suite,arm=arm,i=int(i),name=name,kind=r['kind'],ok=r['ok'],valid=r['valid'],correct=r['correct'],parity=int(t['ids']==ref['ids']),prompt=r['n'],cached=r['cached'],output=r['output'],latency=r['latency'],ttft=r['ttft'],passes=len(p),gap=gap,assembly=sum(t['assembly']),encode=sum(t['reencode']),second_wait=p[1][1]-p[1][0] if len(p)>1 else 0,start=r['start'],first=r['first'],last=r['last'],end=r['end'])
 waves[mode].append(record);rows.append(record)
if final:
 assert len(rows)==len(traces)==336 and len(waves)==21
 assert 'PASS campaign' in Path('campaign.log').read_text()
def median(v,k):return st.median(r[k] for r in v)
def tot(v,k):return sum(r[k] for r in v)
def percent(v):return round(100*tot(v,'cached')/tot(v,'prompt'),6)
def save(name,v):
 with open(name+'.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=list(v[0]));w.writeheader();w.writerows(v)
sums=[]
for mode,g in waves.items():
 if len(g)!=16:continue
 v=[r for r in g if r['kind']=='tool']
 wall=max(r['end'] for r in g)-min(r['start'] for r in g)
 peak=max(sum(z['first']<=r['first']<=z['last'] for z in g) for r in g)
 d=dict(mode=mode,wall=wall,peak=peak,tool=median(v,'latency'),gap=median(v,'gap'),encode=median(v,'encode'),wait=median(v,'second_wait'),correct=tot(g,'correct'),parity=tot(g,'parity'),reuse=percent(g))
 sums.append(d)
 print(mode,*[round(x,4) for x in list(d.values())[1:]])
if final:save('requests',rows);save('waves',sums)
for suite in ('mixed','tools'):
 v=[r for r in rows if r['suite']==suite and r['i']>0]
 if len(v)!=128:continue
 for arm in 'AB':
  group=[r for r in v if r['arm']==arm]
  tools=[r for r in group if r['kind']=='tool']
  wall=[r['wall'] for r in sums if r['mode'].startswith(arm+'-'+suite) and not r['mode'].endswith('-0')]
  print(suite,arm,'wave median',round(st.median(wall),4),'correct/parity',tot(group,'correct'),tot(group,'parity'),'tools',len(tools),tot(tools,'correct'),'tokens',tot(group,'output'),'reuse',percent(group),'new',tot(group,'prompt')-tot(group,'cached'))
  print('medians',[(k,round(median(tools,k),4)) for k in ('latency','ttft','gap','encode','second_wait')],'p95',round(sorted(r['latency'] for r in tools)[math.ceil(.95*len(tools))-1],4))
print('mismatches',[(r['mode'],r['name']) for r in rows if not r['correct'] or not r['parity']][:15])

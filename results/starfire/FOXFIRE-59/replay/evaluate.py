from metrics import score
import json,sys,csv,statistics as st,collections,math
from pathlib import Path
def read(p):return [json.loads(x) for x in open(p) if x.endswith('\n')]
prior={(r['mode'].split('-')[1],r['ledger']):r for r in read('../../FOXFIRE-58/trace.jsonl')}
ts={(r['mode'],r['ledger']):r for r in read('trace.jsonl')}
plan=dict(json.load(open('resume.json')))
raw=read('on.jsonl')
final='--final' in sys.argv
if final:
 assert len(raw)==len(ts)==352 and 'PASS campaign' in Path('campaign.log').read_text()
 assert collections.Counter((r['trial'],r['name']) for r in raw)==collections.Counter((m,n) for m,v in plan.items() for n in v)
rows=[];waves=collections.defaultdict(list);groups=collections.defaultdict(list)
for obj in raw:
 r=score(obj);m=obj['trial'];a,e,k,w,g,i=m.split('-')
 l=r['name'].removeprefix('all-')
 t=ts[m,l];ref=prior[g,l]
 assert r['n']==t['n'] and len(t['ids'])==r['output']
 assert t['held']==(a in 'BC' and r['kind']=='tool')
 d=dict(mode=m,name=r['name'],arm=a,group=g,kind=r['kind'],sameprompt=int(t['key']==ref['key']),parity=int(t['ids']==ref['ids']),ok=r['ok'],correct=r['correct'],prompt=r['n'],cached=r['cached'],output=r['output'],latency=r['latency'],wait=t.get('wait59',0),first=r['first'],last=r['last'],start=r['start'],end=r['end'])
 rows.append(d);waves[m].append(d)
 if a!='P':groups[g,r['kind'],a].append(d)
def tot(v,key):return sum(x[key] for x in v)
def med(v,key):return round(st.median(x[key] for x in v),5)
def save(name,v):
 if not final:return
 with open(name+'.csv','w') as f:
  writer=csv.DictWriter(f,fieldnames=list(v[0]));writer.writeheader();writer.writerows(v)
sums=[]
for m,v in waves.items():
 peak=max(sum(x['first']<=r['first']<=x['last'] for x in v) for r in v)
 sums.append(dict(mode=m,wall=max(x['end'] for x in v)-min(x['start'] for x in v),peak=peak,correct=tot(v,'correct'),sameprompt=tot(v,'sameprompt'),parity=tot(v,'parity')))
report=[]
for (g,k,a),v in groups.items():
 waveset=[x for x in sums if x['mode'].startswith(a+'-') and x['mode'].split('-')[4]==g]
 entry=dict(group=g,kind=k,arm=a,n=len(v),median=med(v,'latency'),p95=round(sorted(x['latency'] for x in v)[math.ceil(.95*len(v))-1],5),wave=med(waveset,'wall'),wait=med(v,'wait'),reuse=round(100*tot(v,'cached')/tot(v,'prompt'),6),correct=tot(v,'correct'),sameprompt=tot(v,'sameprompt'),exact=tot(v,'parity'),tokens=tot(v,'output'))
 report.append(entry);print(*entry.values())
print('including warmup',len(rows),'peak16',sum(x['peak']==16 for x in sums),'of',len(sums),'correct',tot(rows,'correct'),'prompt match',tot(rows,'sameprompt'),'tokens match',tot(rows,'parity'))
save('requests',rows);save('waves',sums);save('matrix',report)

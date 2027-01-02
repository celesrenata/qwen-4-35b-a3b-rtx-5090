import json,sys,statistics,collections,csv,re,math
from pathlib import Path
cases={c['name']:c for c in json.load(open('manifest.json'))}
final='--final' in sys.argv
raw=list(map(json.loads,open('output.jsonl')))
logs=Path('engine.log').read_text()
reads=re.findall(r'prompt (\d+) tokens = (\d+) reused \+ (\d+) read in (\d+) ms',logs)
guards=re.findall(r'basalt grammar: (\d+) windows checked, (\d+) masked resamples, (\d+) drafts pruned, (\d+) forced',logs)
assert raw[0]['value']=={'probe':'FF56'}
if final:
 assert 'PASS campaign' in Path('campaign.log').read_text()
 assert len(reads)==len(raw)==len(guards),(len(reads),len(raw),len(guards))
groups=collections.defaultdict(list)
for i,r in enumerate(raw):
 c=cases[r['name']]
 n=c['n']
 f=r['done'].split()
 assert int(f[1])==len(r['ids']) and int(f[2])==int(f[14])==n and int(f[8])==0
 if i<len(reads):assert list(map(int,reads[i][:3]))==[n,0,n]
 assert n+len(r['ids'])<=262144
 if i:
  assert r['grammar']==c['grammar']
  groups[r['index']].append(r)
rows=[]
for index,attempts in groups.items():
 last=attempts[-1];c=cases[last['name']]
 key=last['name'].rsplit('-',1)[0]
 arm=c['effort'] if last['mode']=='fixed' else 'adaptive'
 if arm=='adaptive':
  path=['off','low','high','xhigh'] if c['task']=='tool' else ['low','high','xhigh']
  assert [r['name'] for r in attempts]==[key+'-'+e for e in path[:len(attempts)]]
  assert all(not r['reliable'] or r['done'].split()[5]!='stop' for r in attempts[:-1])
  if final:assert len(attempts)==len(path) or last['reliable'] and last['done'].split()[5]=='stop'
 else:assert len(attempts)==1
 ok=last['valid'] and last['value']==c['answer'] and last['done'].split()[5]=='stop'
 rows.append(dict(index=index,arm=arm,key=key,k=c['k'],task=c['task'],correct=int(ok),valid=int(last['valid']),attempts=len(attempts),selected=c['effort'],tokens=sum(len(r['ids']) for r in attempts),seconds=sum(r['elapsed'] for r in attempts),engine_seconds=sum(r['engine'] for r in attempts),first=attempts[0]['first'],input_tokens=sum(cases[r['name']]['n'] for r in attempts),value=last['value'],expected=c['answer']))
print('requests',len(rows),'attempts',len(raw)-1,'grammar records',len(guards),'tokens in',sum(r['input_tokens'] for r in rows),'stops',collections.Counter(r['done'].split()[5] for r in raw[1:]))
def stats(v):
 def total(k):return sum(r[k] for r in v)
 n=len(v)
 return [n,total('correct'),total('valid'),total('attempts'),total('tokens'),round(total('tokens')/n,2),round(total('seconds')/n,4),round(statistics.median(r['seconds'] for r in v),4),round(sorted(r['seconds'] for r in v)[math.ceil(.95*n)-1],4)]
summary=[]
for arm in ['off','low','high','xhigh','adaptive']:
 a=[r for r in rows if r['arm']==arm]
 if final:assert len(a)==len(set(r['key'] for r in a))==32
 if not a:continue
 print(arm,stats(a),'errors',[r['key'] for r in a if not r['correct']])
 summary.append([arm,'all','all']+stats(a))
 for k in ('k','task'):
  for x in sorted(set(r[k] for r in a)):
   summary.append([arm,k,x]+stats([r for r in a if r[k]==x]))
if final:
 assert len(groups)==160
 with open('trials.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 with open('summary.csv','w') as f:
  w=csv.writer(f);w.writerow(['arm','group','value','n','correct','valid','attempts','tokens','mean_tokens','mean_seconds','median_seconds','p95_seconds']);w.writerows(summary)

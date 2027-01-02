import json,hashlib,gzip,re,statistics,collections,sys
from pathlib import Path
cases=json.load(open('manifest.json'))
outputs=list(map(json.loads,open('output.jsonl')))
logs=re.findall(r'prompt (\d+) tokens = (\d+) reused \+ (\d+) read in (\d+) ms',Path('engine.log').read_text())
assert len(outputs)<=len(logs)
assert len(set(c['sha'] for c in cases))==len(cases)==54
counts=collections.defaultdict(list)
for c,o,l in zip(cases,outputs,logs):
 n=c['n']
 assert o['name']==c['name']
 fields=o['done'].split()
 assert int(fields[1])==len(o['ids']) and int(fields[2])==int(fields[14])==n and int(fields[8])==0
 assert list(map(int,l[:3]))==[n,0,n]
 assert n+len(o['ids'])<=262144
 raw=gzip.open(c['name']+'.gz','rt').read()
 assert raw.count(',')+1==n and hashlib.sha256(raw.encode()).hexdigest()==c['sha']
 # Reconstruct the join independently of the generator's answer table.
 facts=' '.join(c['facts'].values())
 lot=re.search(r'LOT-\d+',c['query'])[0]
 if c['task']=='chain':
  hub=re.search(lot+r' is assigned to hub (H-\d+)',facts)[1]
  key=hub
 else:key=lot
 assert re.findall(key+r' uses bin (\d+)',facts)==[c['expected']]
 counts[c['k'],c['effort']].append(n*1000/float(fields[3]))
print('prompt tokens',sum(int(l[0]) for l in logs[:len(outputs)]),'verified',len(outputs),'zero reuse')
for key,vals in counts.items():print(key,len(vals),round(statistics.median(vals),1),'median prefill tok/s')
if '--final' in sys.argv:
 assert len(outputs)==len(logs)==54
 assert 'PASS campaign' in Path('campaign.log').read_text()
 rows=json.load(open('scored.json'))
 assert [r['name'] for r in rows]==[r['name'] for r in cases]
 for r,c in zip(rows,cases):
  assert r['expected']==c['expected']
  assert (r['category'] in ('exact','format'))==(set(re.findall(r'(?<!\d)\d{6}(?!\d)',r['answer']))=={c['expected']})
 for key in ['k','task','depth']:
  for x in sorted(set(r[key] for r in rows)):
   v=[r for r in rows if r[key]==x and r['effort']=='off']
   print(key,x,len(v),dict(collections.Counter(r['category'] for r in v)))
 print('low',dict(collections.Counter(r['category'] for r in rows if r['effort']=='low')))

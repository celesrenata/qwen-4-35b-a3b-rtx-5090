import json, csv, statistics as st
from collections import defaultdict
trace={(x['mode'],x['ledger']):x for x in map(json.loads,open('trace.jsonl'))}
pairs=defaultdict(dict)
for x in csv.DictReader(open('requests.csv')):
 if x['suite']=='smoke' or int(x['i'])==0:continue
 pairs[x['suite'],x['kind'],x['name'],(int(x['i'])-1)//2][x['arm']]=x
assert len(pairs)==128
for suite,kind in [('mixed','json'),('mixed','tool'),('tools','tool')]:
 rows=[(v['A'],v['B']) for (s,k,_,_),v in pairs.items() if s==suite and k==kind]
 def t(x):return trace[x['mode'],x['name'].removeprefix('all-')]
 print(suite,kind,len(rows),'exact',sum(t(a)['ids']==t(b)['ids'] and t(a)['key']==t(b)['key'] for a,b in rows),'faster',sum(float(b['latency'])<float(a['latency']) for a,b in rows))
 for arm in zip(*rows):
  assert all(x['correct']==x['ok']==x['valid']=='1' for x in arm)
  print(arm[0]['arm'],'prompt range',min(int(x['prompt']) for x in arm),max(int(x['prompt']) for x in arm),'prompt/cache/output',*[sum(int(x[k]) for x in arm) for k in ('prompt','cached','output')],'median',round(st.median(float(x['latency']) for x in arm),4))

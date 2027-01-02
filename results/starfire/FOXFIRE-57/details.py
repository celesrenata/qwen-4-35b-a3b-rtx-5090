import json,re,statistics,collections
from score import score
from pathlib import Path
for arm in ['on','off']:
 rows=list(map(json.loads,open(arm+'.jsonl')))
 counts=collections.Counter()
 for x in rows:
  r=score(x)
  if not r['correct']:
   m=re.fullmatch(r'```(?:json)?\s*(\{.*\})\s*```',x['content'].strip(),re.S)
   if m:
    try:ok=json.loads(m[1])==r['expected']
    except ValueError:ok=False
    counts[(x['trial'],r['k'],'correct wrapped' if ok else 'wrong wrapped')]+=1
   else:print('other miss',r['name'],r['trial'],x['finish'],repr(x['content'][:160]),r['value'],r['expected'])
 print('format',arm,counts)
 for k in [4,64,256]:
  for w in [1,4,8,16]:
   v=[score(x) for x in rows if x['trial']=='repeat' and x['name'].startswith(f'{k}-{w}-')]
   if not v:continue
   print(arm,k,w,[(kind,round(statistics.median(r['latency'] for r in v if r['kind']==kind),3),round(max(r['latency'] for r in v if r['kind']==kind),3)) for kind in ['json','tool']])

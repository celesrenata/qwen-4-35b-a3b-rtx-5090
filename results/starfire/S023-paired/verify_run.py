"""Check saved pairing against the frozen plan and window telemetry."""
from paired import plan
import json,collections,os
from pathlib import Path
last=0
for t in 'CD':
 groups=collections.Counter()
 rows=list(map(json.loads,open(t+'.jsonl')))
 assert len(rows)==310 and len({r['id'] for r in rows})==155
 for row,(i,a,pos,kind,b) in zip(rows,plan(t),strict=True):
  assert [row[k] for k in ('id','arm','pos','kind')]==[i,a,pos,kind]
  assert row['end']>row['start']>=last
  if last==0:first=row['start']
  last=row['end']
  u=row['usage']
  groups[kind,u['prompt_tokens']>65536,a,pos]+=1
  assert u['total_tokens']==u['prompt_tokens']+u['completion_tokens']
  assert u['total_tokens']<=262144
  assert b['temperature']==0 and b['reasoning_effort']=='low'
  if kind=='tool':assert row['content'] is None
 print(t,'verified',len(rows),sorted(groups.items()))
samples=[list(map(float,l.split())) for l in open('monitor.log')]
assert samples[0][0]<=first and samples[-1][0]>=last-6
assert max(s[3] for s in samples)<=1 and max(s[4] for s in samples)==0
print('elapsed',last-first,'samples',len(samples),'max gap',max(b[0]-a[0] for a,b in zip(samples,samples[1:])))
print('minimum VRAM and BAR1 free MiB',min(s[1] for s in samples),min(s[2] for s in samples))

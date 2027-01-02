import json,statistics as st
from pathlib import Path
cnt=4 if '48' in Path.cwd().name else 2
rows={}
for tag in 'AB':
 for i in range(1,cnt+1):
  label=tag+str(i)
  assert label+' validated ' in Path('campaign.log').read_text()
  xs=list(map(json.loads,open(label+'.jsonl')))
  if cnt==2:assert ('FF49 skipped unused R widening' in Path(label+'.log').read_text())==(tag=='B')
  rows[label]=sorted([x for x in xs if not x['warm']],key=lambda r:(r['k'],r['c'],r['prompt_hash']))
for group in zip(*rows.values(),strict=True):
 for key in ['k','c','prompt_hash','ids','count','admission_tokens','limit','r']:
  assert all(z[key]==group[0][key] for z in group)
for cell in sorted({(r['k'],r['c']) for r in rows['A1']})+[None]:
 def metric(tag,i,mode):
  rs=[r for name,v in rows.items() if name.startswith(tag) and (i==0 or name==tag+str(i)) for r in v if not cell or (r['k'],r['c'])==cell]
  if mode=='decode':return sum(r['count'] for r in rs)/sum(r['sec'] for r in rs)
  if mode=='prompt':return sum(sum(r['pp']) for r in rs)
  return sum(r['wall'] for r in rs)
 for m in ('decode','prompt','wall'):
  def pair(i):
   a,b=[metric(t,i,m) for t in 'AB']
   return round(a,4),round(b,4),round(100*(b/a-1),3)
  print(cell,m,*pair(0),[pair(i)[2] for i in range(1,cnt+1)])
print('tokens/arm',sum(r['count'] for k,v in rows.items() if k.startswith('A') for r in v))

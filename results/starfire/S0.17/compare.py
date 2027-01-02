import re,statistics as st,json
from pathlib import Path
for job in ['s017','s017w']:
 p=Path(job)/'data'
 print(job)
 for arm in ['a','b','b2','a2']:
  f=p/f'c4_clean_{arm}_4096.jsonl'
  rows=[json.loads(l) for l in f.read_text().splitlines()]
  through=[]
  for wave in range(3):
   g=rows[4*wave:4*wave+4]
   through.append(sum(r['n'] for r in g)/(max(r['end'] for r in g)-min(r['start'] for r in g)))
  print(arm,'client output tok/s per wave, prompt and staggering included',*[round(t,1) for t in through])
 for arm in ['off','on']:
  f=p/f'c4_trace_{arm}_4096.hits'
  c={}
  for batch,fused,seg,v in re.findall(r'batch=(\d) fuse=(\d) seg=(\d+) N=2048 group=16 B=8 calls=(\d+)',f.read_text()):
   key=(batch,fused,int(seg))
   c[key]=max(c.get(key,0),int(v))
  print('observed',arm,'total',sum(c.values()),'fused',sum(v for k,v in c.items() if k[1]=='1'),'lower bounds')
  if job=='s017w':
   assert set(k[2] for k in c)=={1,2,3,4}
   assert all(k[1]==str(int(arm=='on')) for k in c)
   print('counted by segments', {n:sum(v for k,v in c.items() if k[2]==n) for n in range(1,5)})

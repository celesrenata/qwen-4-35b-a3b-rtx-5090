from analyze import *
from pathlib import Path
def get(f):return [json.loads(l) for l in open(f+'.jsonl')]
control=get('a1')[0]
for arms in [('a1','a2'),('b1','b2')]:
 series=[get(arm) for arm in arms]
 assert all(len(x)==3 for x in series)
 for rows in series:
  for x in rows:
   assert x['prompt_hash']==control['prompt_hash'] and x['ids']==control['ids']
 first=[s[0] for s in series]
 warm=[x for s in series for x in s[1:]]
 ready=[float(Path(n+'.load').read_text()) for n in arms]
 print(arms,'first',round(speed(first),2),'warm',round(speed(warm),2),'load',round(st.mean(ready),3),'wall',round(st.mean(x['wall'] for x in first),3),'incl load',round(st.mean(t+x['wall'] for t,x in zip(ready,first)),3))
 print([[round(x['tps'],2) for x in s] for s in series])
if Path('pressure.jsonl').exists():
 p=get('pressure')
 b=read('baseline')
 for x in p:
  u=b[x['k'],x['c'],x['r']]
  assert u['prompt_hash']==x['prompt_hash']
  print(x['k'],x['c'],sum(t==w for t,w in zip(x['ids'],u['ids'])),round(x['tps'],2),round(x['wall'],2))

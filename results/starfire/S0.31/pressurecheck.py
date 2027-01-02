from replay import get
from analyze import read
p=get('pressure')
b=get('pressurestock')
print('8K prefill stock vs candidate')
for x,y in zip(b,p):
 assert x['prompt_hash']==y['prompt_hash']
 print(x['k'],x['c'],sum(t==w for t,w in zip(x['ids'],y['ids'])),round(x['tps'],2),round(y['tps'],2))
print('8K prefill candidate vs S0.30 8K baseline, where complete')
old=read('../S0.30/production')
for x in p:
 i=x['k'],x['c'],x['r']
 if i in old:
  assert x['prompt_hash']==old[i]['prompt_hash']
  print(i,sum(t==w for t,w in zip(x['ids'],old[i]['ids'])))
print('completed waves',len(b),len(p))

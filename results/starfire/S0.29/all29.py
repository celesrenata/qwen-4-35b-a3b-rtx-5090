from check29 import check,ref
from longreport import stats
import statistics as st,re
from pathlib import Path
def load(name):
 rows=[]
 for p in ['0','1']:
  k=name+p
  part=check(k)
  assert all(x['ids']==ref[x['j']] for x in part),k
  log=Path(k+'.log').read_text()
  mem=re.findall(r'(\d+) MiB of VRAM free with everything',log)
  cache=re.findall(r'expert cache (\d+) -> (\d+) slots',log)
  assert cache and all(a==b=='10240' for a,b in cache)
  print(k,'free MiB',mem,'loans',log.count('a read lends'),'replays',re.findall(r'solo graph replays (\d+)',log))
  rows.extend(part)
 print(name,'pooled',stats(rows),'mean seconds',round(st.mean(x['dt'] for x in rows),4))
 print('256K',name,'by task',[stats([x for x in rows if x['j']==i])[0] for i in range(18,21)])
 return rows
names=['stock','tuned','dm','solo']
data=list(map(load,names))
print('level,stock,tuned,dm,solo,gain_vs_stock_pct,gain_vs_dm_pct,stock_s,tuned_s,dm_s,solo_s,stock_pp,tuned_pp,dm_pp,solo_pp')
for i in range(8):
 arms=[[x for x in r if i==7 or x['j']//3==i] for r in data]
 a,b,c,d=[stats(v)[0] for v in arms]
 print(','.join(map(str,['total' if i==7 else arms[0][0]['prompt'],a,b,c,d,round(100*(b/a-1),2),round(100*(b/c-1),2),*[round(st.mean(x['dt'] for x in v),4) for v in arms],*[stats(v)[3] for v in arms]])))
for a,b in [(0,1),(2,1),(0,3),(3,1)]:
 print('paired faster',names[b],'over',names[a],sum(x['ms']>y['ms'] for x,y in zip(data[a],data[b])),'of 42')
 for p in [0,1]:
  x,y=[stats(r[21*p:21*p+21])[0] for r in [data[a],data[b]]]
  print('pass',p,round(100*(y/x-1),2),'%')


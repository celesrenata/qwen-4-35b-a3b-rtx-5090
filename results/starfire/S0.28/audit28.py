from longreport import read,stats
from compare import ref,read as short
from summary import audit
from pathlib import Path
import json,re,statistics as st
def report(name):
 rows=audit(name)
 assert len(rows)==(42 if name in ['df','tuned'] else 21)
 assert all(x['ids']==truth[x['j']] for x in rows)
 log=Path(name+'.log').read_text()
 print('memory',re.findall('graph ready True ([0-9.]+) MiB',log),re.findall('(\\d+) MiB of VRAM free with everything',log),'loans',log.count('a read lends'))
 print('overall',stats(rows),'seconds',round(sum(x['dt'] for x in rows)/len(rows),4))
 print('pass rates',[stats([x for x in rows if x['r']==r])[0] for r in sorted(set(x['r'] for x in rows))])
 print('256K tasks',[stats([x for x in rows if x['j']==i])[0] for i in (18,19,20)])
 return rows
truth={x['j']:x['ids'] for x in read('target')}
assert truth=={x['j']:x['ids'] for x in read('../S0.27/target')}
a,b,c=[report(k) for k in ['df','previous','tuned']]
rev=report("reverse")
assert [x["j"] for x in rev]==list(range(20,-1,-1))
b+=rev
print("previous paired",stats(b),"seconds",sum(x["dt"] for x in b)/42)
for i in range(7):
 print('level',i,*[stats([x for x in w if x['j']//3==i])[0] for w in (a,b,c)])
for name in ['fast','repeat','rollback','oldtrace','newtrace']:
 rows=short(name)
 assert len(rows)==(56 if name=='repeat' else 28)
 assert all(x['ids']==ref[x['j']] for x in rows)
 times=re.findall('SF27 timing ([0-9.]+) ([0-9.]+)',Path(name+'.log').read_text())
 print(name,len(rows),'matched, timings',len(times),*[round(st.mean(map(float,col))*1000,2) for col in zip(*times)])
hits=re.findall(r'rollback expected=(\d+) kept=(\d+)',Path('rollback.log').read_text())
assert len(hits)==30 and len(set(hits))==8 and all(a==b for a,b in hits)
assert all(x['ids']==ref[x['j']] for x in map(json.loads,open('rollback.jsonl')))
print('forced prefixes passed',len(hits))


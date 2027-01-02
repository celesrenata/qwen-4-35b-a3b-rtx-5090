import json,re
from pathlib import Path
def load(n):
 a=list(map(json.loads,open(n+'.jsonl')))
 assert Path(n+'.ok').read_text()==str(sum(len(r['ids']) for r in a))
 return a
def t(a):return sum(r['count'] for r in a)/sum(r['sec'] for r in a)
def wall(a):return sum(r['wall'] for r in a)
for group in [['base','cost','guard'],['hot']]:
 ref=None
 by={}
 for arm in group:
  for i in range(4 if arm=='hot' else 3):
   n=arm+str(i)
   if not Path(n+'.ok').exists():continue
   a=load(n)
   seq=[(r['prompt_hash'],r['ids']) for r in a]
   if ref==None:ref=seq
   assert seq==ref
   b=[r for r in a if not r['warm']]
   info=Path(n+'.info').read_text()
   kv,free=[int(re.search(x+'=(\\d+)',info)[1]) for x in ['kv_resident','vram_free_mib']]
   key=kv if arm=='hot' else arm
   assert all(r["count"]==sum(map(len,r["ids"]))-sum(r["admission_tokens"]) for r in a)
   assert all(len(r["ids"])==r["c"] for r in a)
   by.setdefault(key,[]).extend(b)
   print(n,sum(len(r['ids']) for r in a),kv,free,round(t(b),2),round(wall(b),3))
 for key,a in by.items():
  print("accepted offered windows",*[sum(z[i] for r in a for z in r["done"].values()) for i in range(3)])
  print('pool',key,round(t(a),2),round(wall(a),3),sum(r['count'] for r in a))
  for k in sorted(set((r['k'],r['c']) for r in a)):
   b=[r for r in a if (r['k'],r['c'])==k]
   print(k,round(t(b),2),round(wall(b),3))

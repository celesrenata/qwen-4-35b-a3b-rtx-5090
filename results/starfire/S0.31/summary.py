from analyze import *
from pathlib import Path
import re
names=sys.argv[1:] or 'stock warm fixedwarm even four fused bounded rank fixed'.split()
b=read(names[0])
print('arm exact cold16 warm16 warm_all all_tps ready_s wall_s captures evictions warmup')
for name in names:
 if not Path(name+'.jsonl').exists():continue
 a=read(name)
 if len(a)!=12: print(name,len(a));continue
 assert all(a[k]['prompt_hash']==b[k]['prompt_hash'] for k in b)
 same=sum(t==w for k in b for t,w in zip(a[k]['ids'],b[k]['ids']))
 l=Path(name+'.log').read_text()
 def avg(c=None,r=None):
  return round(speed([v for (k,x,y),v in a.items() if (not c or x==c) and (y==r if r!=None else y>0)]),1)
 print(name,same,avg(16,0),avg(16),avg(),round(speed(a.values()),1),round(float(Path(name+'.load').read_text()),2),round(sum(v['wall'] for v in a.values()),2),l.count('captured the batch'),l.count('graphs are given up'),re.findall('sf31: warm .*',l)[:1])

from driver import *
import re
for name in sys.argv[1:]:
 print(name,'streams slot0_verify_ms window_ms gate_up down recur qkv attention total_gpu')
 a=rows(name)
 blocks=Path(name+'.log').read_text().split('KV ledger: admitted 0 of 16 slots')[1:-1]
 assert len(a)==len(blocks)
 for v,block in zip(a,blocks):
  if v['warm']:continue
  stats=[]
  for line in block.splitlines():
   if 'GPU stages' in line:
    def field(s):return sum(map(float,re.findall(re.escape(s)+r' ([\d.]+)',line)))
    stats.append([field(x) for x in ['gate_up','VRAM hits',' rec','q8+qkv/q-idx gemv','attention','total']])
  m=re.search(r'windows, slot 0,.*? ([\d.]+) ms/window: shared verify ([\d.]+)',block)
  if m:print(v['c'],m[2],m[1],*[round(sum(col)/len(col),3) for col in zip(*stats[1:])])

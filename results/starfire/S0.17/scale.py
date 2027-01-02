from pathlib import Path
import re,json
p=Path('s017w/data')
counts={}
for batch,seg,h in re.findall(r'batch=(\d) fuse=1 seg=(\d+) N=2048 group=16 B=8 calls=(\d+)',(p/'c4_trace_on_4096.hits').read_text()):
 k=(int(batch),8*int(seg))
 counts[k]=max(int(h),counts.get(k,0))
assert sum(counts.values())==2495
rows=list(map(json.loads,(p/'c4_trace_on_4096.jsonl').read_text().splitlines()))
span=max(r['end'] for r in rows)-min(r['start'] for r in rows)
for name in ['s017','s017w']:
 d={int(t):float(x)-float(y) for t,x,y in re.findall(r'^(\d+) rows ([.0-9]+) ([.0-9]+)',Path(name+'/report.txt').read_text(),re.M)}
 us=sum(d[t]*v for (_,t),v in counts.items())
 print(name,'observed trace calls including warmup',sum(counts.values()),'x individual median differences, serial ms',round(us/1000,3),'measured request span excluding warmup s',round(span,3))

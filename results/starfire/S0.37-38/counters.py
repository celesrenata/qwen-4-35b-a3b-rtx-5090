from pathlib import Path
import re,json
def parse(n,c):
 data=Path(n+'.log').read_text()
 a=re.findall(r'sf37: samples=(\d+) total_ns=(\d+) max_ns=(\d+) calls=(\d+) misses=(\d+)\s+basalt: sf37trim: calls=(\d+) misses=(\d+) lookups=(\d+) bytes=(\d+) overflow=(\d+)',data)
 a=[list(map(int,q)) for q in a]
 assert len(a)==10*c and data.count('sf37trim:')==len(a),(n,len(a),data.count('sf37trim:'))
 for s,t,peak,cc,mm,call,miss,lookup,size,ov in a:
  assert cc==call and mm==miss and not ov and s<=call and s<=miss and size==2304*miss
 s,t,_,_,_,calls,misses,lookups,size,ov=map(sum,zip(*a))
 print(n,calls,lookups,misses,round(100*misses/lookups,4),round(size/2**20,2),s,round(t/s/1000,3) if s else None,max(x[2] for x in a)/1000)
print('KxC calls lookups misses miss_pct MiB samples mean_us max_us')
for k,c in [(1,4),(16,4),(64,4),(128,4),(256,1)]:
 n=f't{k}x{c}'
 if Path(n+'.ok').exists():parse(n,c)

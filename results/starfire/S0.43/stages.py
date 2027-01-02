from pathlib import Path
import re,sys,statistics,csv
names=['scores+topk','kv-resolve','attention','VRAM hits','hc-read1+router','shared+quant','copy+combine','gate_up','head','rec','out-proj']
with open('profile.csv','w') as out:
 w=csv.writer(out)
 w.writerow(['arm','context','windows','ms_per_window',*names])
 for name in sys.argv[1:]:
  context=None; skip=True; stats={}
  for l in Path(name+'.log').read_text().splitlines():
   if 'slot 0 takes ' in l:
    m=re.search('slot 0 takes (\\d+) tokens',l)
    if m:
     context=int(m.group(1))//1024;skip=True
   if 'GPU stages (ms/window)' not in l or context not in [64,256]:continue
   if skip:
    skip=False;continue
   total,n=re.search(r'total ([\d.]+) ms/window over (\d+) windows',l).groups()
   vals=[float(total)]+[sum(float(v) for v in re.findall(' '+re.escape(k)+r' ([\d.]+)',l)) for k in names]
   w.writerow([name,context,n,*vals])
   stats.setdefault(context,[]).append((int(n),vals))
  for k,samples in stats.items():
   count=sum(n for n,v in samples)
   av=[round(sum(n*v[j] for n,v in samples)/count,3) for j in range(1+len(names))]
   print(name,k,count,'windows, total',av[0],sorted(zip(names,av[1:]),key=lambda t:-t[1])[:7])

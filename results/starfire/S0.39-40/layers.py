from pathlib import Path
import csv,re
with open('layers.csv','w') as f:
 w=csv.writer(f)
 w.writerow(['K','ordinal','clock','recent','frequency','pct_recent','pct_frequency'])
 for k in (64,128,256):
  cols=[]
  for mode in ('clock','recent','freq'):
   s=Path(f'{mode}{k}.log').read_text()
   data=[tuple(map(int,r)) for r in re.findall(r'sf37trim: calls=(\d+) misses=(\d+) lookups=(\d+) bytes=(\d+) overflow=(\d+)',s)]
   assert len(data)==(40 if k!=256 else 10)
   # Host trim iterates ten QSA maps in order for every slot.
   for i in range(0,len(data),10):
    assert len({(r[0],r[2]) for r in data[i:i+10]})==1
   signature=sorted((r[0],r[2]) for r in data)
   if mode=='clock':expected=signature
   assert signature==expected
   cols.append([sum(r[1] for r in data[i::10]) for i in range(10)])
  for l,(a,b,c) in enumerate(zip(*cols)):
   w.writerow([k,l,a,b,c,round((b/a-1)*100,3),round((c/a-1)*100,3)])
  first=sum(cols[0][:2])-sum(cols[2][:2])
  saved=sum(cols[0])-sum(cols[2])
  print(k,'total avoided',saved,'first two',first,'share',round(first*100/saved,2))

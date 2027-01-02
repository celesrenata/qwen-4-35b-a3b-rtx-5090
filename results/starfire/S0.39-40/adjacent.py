import struct,csv
from pathlib import Path
with open('adjacent.csv','w') as fd:
 w=csv.writer(fd)
 w.writerow(['k','qsa','fills','contiguous_runs','disjoint_pairs','with_neighbors','runs_of_4_plus','same_epoch_refills'])
 for k in (16,64,128,256):
  totals=[0]*6
  for l in range(10):
   a=[0]*6
   for slot in range(1 if k==256 else 4):
    d=Path(f'trace{k}/s{slot}-l{l}.pages').read_bytes()
    count=0
    for i in range(64,len(d),3*8224):
     miss=int.from_bytes(d[i+8224:i+16448],'little')
     count+=miss.bit_count()
     starts=miss&~(miss<<1)
     adjacent=miss&((miss>>1)|(miss<<1))
     remaining=miss
     pairs=0
     while remaining:
      base=remaining&~(remaining<<1)
      selected=base&(remaining>>1)
      pairs+=selected.bit_count()
      remaining&=~(base|(selected<<1))
     fours=miss&(miss>>1)&(miss>>2)&(miss>>3)
     for j,v in enumerate([miss.bit_count(),starts.bit_count(),pairs,adjacent.bit_count(),(fours&starts).bit_count(),(miss&int.from_bytes(d[i+16448:i+24672],'little')).bit_count()]):a[j]+=v
    assert count==struct.unpack_from('<Q',d,16)[0]
   w.writerow([k,l,*a]);totals=[x+y for x,y in zip(totals,a)]
  n,r,p,b,f,dup=totals
  print(k,n,'runs',r,'paired_percent',round(p*200/n,2),'has_neighbor_pct',round(b*100/n,2),'four_plus_runs',f,'same_epoch_refills',dup)

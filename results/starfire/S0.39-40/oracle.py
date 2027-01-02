# Future-aware fully associative bound. All pages in a resolve must coexist.
from pathlib import Path
import csv,struct
def take(mask,num):
 if not num:return 0
 if mask.bit_count()<=num:return mask
 low,high=1,mask.bit_length()
 while low<high:
  mid=(low+high)//2
  if (mask&((1<<mid)-1)).bit_count()<num:low=mid+1
  else:high=mid
 return mask&((1<<low)-1)
def optimal(sets,size):
 live=0
 total=0
 for i,req in enumerate(sets):
  total+=(req&~live).bit_count()
  old=live&~req
  free=size-req.bit_count()
  assert free>=0
  live=req
  if old.bit_count()<=free:
   live|=old;continue
  for nxt in sets[i+1:]:
   useful=old&nxt
   if not useful:continue
   keep=take(useful,free)
   live|=keep
   free-=keep.bit_count()
   old^=keep
   if not free:break
  assert live.bit_count()<=size
 return total
def validate():
 from itertools import combinations
 from random import Random
 rng=Random(73)
 for case in range(100):
  seq=[sum(1<<p for p in rng.sample(range(6),rng.randint(1,3))) for _ in range(9)]
  cost={0:0}
  for q in seq:
   after={}
   for live,v in cost.items():
    s=v+(q&~live).bit_count()
    free=[1<<b for b in range(6) if (live&~q)&(1<<b)]
    for subset in combinations(free,min(len(free),3-q.bit_count())):
     new=q|sum(subset)
     after[new]=min(s,after.get(new,10000))
   cost=after
  assert optimal(seq,3)==min(cost.values())
validate()
with open('future.csv','w') as out:
 w=csv.writer(out)
 w.writerow(['k','layer','clock','minimum','percent_reducible'])
 for k in (16,64,128,256):
  if not Path(f'trace{k}.ok').exists():continue
  M=O=0
  for layer in range(10):
   m=o=0
   for slot in range(1 if k==256 else 4):
    raw=Path(f'trace{k}/s{slot}-l{layer}.pages').read_bytes()
    m+=struct.unpack_from('<Q',raw,16)[0]
    seq=[int.from_bytes(raw[i:i+8224],'little') for i in range(64,len(raw),24672)]
    o+=optimal(seq,10240)
   assert m>=o
   w.writerow([k,layer,m,o,round(100*(m-o)/m,3)])
   M+=m;O+=o
  print(k,M,O,round(100*(M-O)/M,3))

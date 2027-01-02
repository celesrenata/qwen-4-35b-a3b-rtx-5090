import struct,collections,csv,sys
from pathlib import Path
C=collections.Counter
def quantile(hist,q):
 target=sum(hist.values())*q
 for x,v in sorted(hist.items()):
  target-=v
  if target<=0:return x
 return None
def page_stats(path):
 d=path.read_bytes()
 epochs,_,_,overflow,fills,lookups,calls=struct.unpack_from('<4I3Q',d)
 stride=2056*4
 assert len(d)==64+epochs*stride*3 and calls==epochs and not overflow
 frames=[tuple(int.from_bytes(d[64+stride*(i+j):64+stride*(i+j+1)],'little') for j in range(3)) for i in range(0,epochs*3,3)]
 s=C(calls=calls,lookups=lookups)
 dist=C();gaps=C()
 resident=fresh=seen=0
 for i,(req,miss,victim) in enumerate(frames):
  assert (miss & ~req)==0 and (req&victim)==0,(path,i)
  assert req&~resident==miss and victim&~resident==0,(path,i,'resident')
  s['requests']+=req.bit_count();s['misses']+=miss.bit_count()
  s['evict']+=victim.bit_count()
  s['unused']+=(victim&fresh).bit_count()
  s['refetch']+=(miss&seen).bit_count()
  if i+2<len(frames):
   s['eligible']+=victim.bit_count()
   s['soon']+=(victim&(frames[i+1][0]|frames[i+2][0])).bit_count()
  # At a batched resolve, all requested pages have the same age.
  left=req&seen
  between=0
  for j in range(i-1,-1,-1):
   if not left:break
   last=frames[j][0]
   group=last&left
   if group:
    count=group.bit_count()
    dist[between.bit_count()]+=count;gaps[i-j]+=count
    left^=group
   between|=last
  assert not left
  seen|=req
  fresh=(fresh&~(victim|req))|miss
  resident=(resident&~victim)|miss
  assert resident.bit_count()<=10240
 assert fills==s['misses'] and fills-s['evict']==resident.bit_count()
 s['cold']=seen.bit_count()
 s['survive']=resident.bit_count()
 assert sum(dist.values())==s['requests']-s['cold']
 return s,dist,gaps
def pct(x,y):return round(100*x/y,3) if y else ''
def summary(k,l,t,d,g):
 return [k,l,*[t[j] for j in ('calls','lookups','requests','misses','cold','refetch','evict','unused','eligible','soon')],pct(t['misses'],t['lookups']),pct(t['misses'],t['requests']),pct(t['unused'],t['evict']),pct(t['soon'],t['eligible']),quantile(d,.5),quantile(d,.95),quantile(g,.95),pct(sum(n for b,n in d.items() if b>=10240),sum(d.values()))]
with open('reuse.csv','w') as f:
 out=csv.writer(f)
 out.writerow('K QSA calls lookups distinct_per_epoch fills first_seen refetch evictions unused_evictions eligible_refault evicted_then_needed_within_two miss_per_lookup_pct miss_per_distinct_pct unused_pct refault_pct distance50 distance95 gap95 distance_over_capacity_pct'.split())
 for k in (16,64,128,256):
  if not Path(f'trace{k}.ok').exists():continue
  totals=C();D=C();G=C()
  for l in range(10):
   t=C();d=C();g=C()
   for slot in range(1 if k==256 else 4):
    st,ds,gs=page_stats(Path(f'trace{k}/s{slot}-l{l}.pages'))
    t+=st;d+=ds;g+=gs
   out.writerow(summary(k,l,t,d,g))
   totals+=t;D+=d;G+=g
  row=summary(k,'all',totals,D,G)
  out.writerow(row);print(*row)

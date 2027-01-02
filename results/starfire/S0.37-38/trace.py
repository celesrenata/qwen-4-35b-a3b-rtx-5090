from pathlib import Path
import sqlite3,collections,statistics,sys
for label in sys.argv[1:]:
 db=sqlite3.connect('file:traces/'+label+'.sqlite?mode=ro',uri=True)
 desc={i:n for i,n in db.execute('select id,value from StringIds')}
 table='CUPTI_ACTIVITY_KIND_KERNEL'
 print(label,db.execute('select count(*) from '+table).fetchone())
 active=[]
 by=collections.defaultdict(list)
 for s,e,st,n in db.execute('select start,end,streamId,shortName from '+table+' order by start'):
  name=desc[n]
  focus=name in ('copy_kernel','copy_seg_kernel','resolve_kernel','resolve_seg_kernel')
  active=[q for q in active if q[1]>s]
  # CUDA graph nodes can share a reported stream. Compare device intervals.
  if focus:
   bucket=[s,e,[]]
   by[name].append(bucket)
  else:bucket=None
  for start,end,stream,other,old in active:
   if not (old or bucket):continue
   end2=min(e,end)
   if end2<=s:continue
   if old:old[2].append((s,end2,name))
   if bucket:bucket[2].append((s,end2,other))
  active.append((s,e,st,name,bucket))
 for name,cases in sorted(by.items()):
  raw=[e-s for s,e,_ in cases]
  sums=collections.Counter()
  shared=0; cases_shared=0
  for a,b,intervals in cases:
   prev=a
   if intervals:cases_shared+=1
   for x,y,other in sorted(intervals):
    sums[other]+=y-x
    shared+=max(0,y-max(x,prev));prev=max(prev,y)
  print(name,len(cases),'avg_us',round(statistics.mean(raw)/1e3,3),'p50_us',round(statistics.median(raw)/1e3,3),'total_ms',round(sum(raw)/1e6,3),'overlapped_calls',cases_shared,'overlap_ms',round(shared/1e6,4),'pct',round(100*shared/sum(raw),3),sums.most_common(5))
 if not by:print([v for v in desc.values() if 'copy_seg_kernel' in v][:3])

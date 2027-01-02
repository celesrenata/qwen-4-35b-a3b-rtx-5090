"""Measure sensitivity only on identical queries and matching token histories."""
from records import *
import sys
root=Path(sys.argv[1])/Path('deep.id').read_text().strip()
stats={}
for i,n in enumerate([32768,131072,258048],1):
    a,u=valid(root,'protected',i)
    margins={}
    for k,r in a.items():
        s=r['scores'][:r['blocks']]
        t=np.partition(s,[-513,-512])
        margins[k]=float((t[-512]-t[-513])/np.spacing(t[-512]))
    stats[n]=dict(margins_in_ulps={m:sum(v<=m for v in margins.values()) for m in [0,1,2,4,8,16,32,64]})
    for arm in ['p28','narrow','refine']:
        b,v=valid(root,arm,i)
        end=next((j for j in range(256) if v[j]!=u[j]),255)
        matched=total=0
        flips=[]
        for k in sorted(a):
            if k[0]>end:break
            total+=1
            if not np.array_equal(a[k]['q'].view('u4'),b[k]['q'].view('u4')):continue
            matched+=1
            if blocks(a[k])!=blocks(b[k]):flips.append([*k,margins[k]])
        stats[n][arm]=dict(rows=total,identical_queries=matched,changed_sets_at_identical_queries=flips)
print(json.dumps(stats,indent=2))

"""Revisit the three observed cutoffs with the second trial."""
from records import *
import sys
root=Path(sys.argv[1])/Path('deep.id').read_text().strip()
report={}
for i,(k,x,y) in enumerate([((25,23),2501,7675),((24,27),3771,31969),((97,19),64314,236)],1):
    control,tokens=valid(root,'protected',i)
    for arm in ['protected','p28','narrow','refine']:
        a,b=valid(root,arm,i)
        r=a[k]
        sc=r['scores'][:r['blocks']]
        report.setdefault(int(r['pos']),{})[arm]=dict(same_prefix=tokens[:k[0]]==b[:k[0]],same_query=np.array_equal(r['q'],control[k]['q']),margin=float(sc[x]-sc[y]),winner=x if x in blocks(r) else y if y in blocks(r) else None)
print(json.dumps(report,indent=2))

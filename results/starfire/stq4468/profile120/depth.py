"""Fixed-window replay, one normal queue. No prediction of future windows."""
from analyze import *
path=Path(Path('job.id').read_text().strip())/'0-normal'
req=sorted(json.loads((path/'results.jsonl').read_text())['requests'],key=lambda x:x['id'])
print('| Source | Draft positions | Offered in budget | Accepted | Rejected | Acceptance |')
print('|---|---|---:|---:|---:|---:|')
for label in ['code','edit','repeat']:
    sums=Counter()
    for l in (path/'groups').read_text().splitlines():
        if not l.startswith('W '):continue
        g,b,i,pos,read,lookup,orig,t,a,k,w=map(int,l.split()[1:])
        if read or not req[i]['key'].startswith(label):continue
        for j in range(1,min(t,256-pos)):
            sums[j,'off']+=1
            sums[j,'acc']+=int(j<=a)
    for lo,hi in [(1,1),(2,2),(3,3),(4,4),(5,7),(8,15)]:
        off,acc=[sum(sums[j,key] for j in range(lo,hi+1)) for key in ['off','acc']]
        if off:print(f"| {label} | {lo if lo==hi else f'{lo}–{hi}'} | {off} | {acc} | {off-acc} | {100*acc/off:.1f}% |")

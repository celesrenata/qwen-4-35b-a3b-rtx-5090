"""Count accepted proposals at each observed position, never extrapolate unseen ones."""
from pathlib import Path
import json,sys,collections
data=collections.defaultdict(list)
for f in Path(sys.argv[1]).glob('*-14/draft.log'):
    ls=f.read_text().splitlines()
    idx=[i for i,l in enumerate(ls) if l.startswith('R ')]+[len(ls)]
    pos=0
    for r in map(json.loads,(f.parent/'results.jsonl').read_text().splitlines()):
        c=len(r['keys']);events=ls[idx[pos]:idx[pos+c]];pos+=c
        if r['trial']<0:continue
        k='copy' if r['keys'][0].startswith('repeat') else 'code'
        data[c,k].extend(tuple(map(int,l.split()[1:4])) for l in events if l.startswith('W '))
    assert pos==len(idx)-1
print('| Clients | Task | Window count | Lookup windows | Rows 9–12 accepted/offered | Rows 13–16 accepted/offered |')
print('|---:|---|---:|---:|---:|---:|')
for (c,k),values in sorted(data.items()):
    def band(lo,hi):
        def count(x):return sum(max(0,min(hi,v[x])-lo+1) for v in values)
        return f'{count(1):,}/{sum(max(0,min(hi,t-1)-lo+1) for t,a,s in values):,}'
    assert all(0<=a<t<=16 for t,a,s in values)
    print(f'| {c} | {k} | {len(values)} | {sum(s for t,a,s in values)} | {band(8,11)} | {band(12,15)} |')

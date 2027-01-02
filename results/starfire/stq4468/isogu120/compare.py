"""Compare process-level rates with equal work, retaining order information."""
from pathlib import Path
import json,sys
from report import stats
root=Path(sys.argv[1])
paths=sorted(root.glob('[0-7]-*/results.jsonl'))
assert [p.parent.name.split('-')[1] for p in paths]=='base isolated isolated base isolated base base isolated'.split()
rows=[json.loads(p.read_text()) for p in paths]
print('| Block | Base t/s | Isolated t/s | Relative |')
print('|---|---:|---:|---:|')
for title,inds in [('ABBA',range(4)),('BAAB',range(4,8)),('A first',[0,1,6,7]),('B first',[2,3,4,5]),('Combined',range(8))]:
    a,b=[stats([rows[i] for i in inds if paths[i].parent.name.endswith(arm)])['rate'] for arm in ['base','isolated']]
    print(f'| {title} | {a:.2f} | {b:.2f} | {100*(b/a-1):+.3f}% |')
print()
def counts(row):
    return {r['item']:tuple(map(int,r['done'][5:8])) for r in row['requests']}
print('Requests with different accepted, offered or window counts versus run 0, by run')
for p,row in zip(paths,rows):
    ref=counts(rows[0])
    print('-',p.parent.name,sum(ref[k]!=v for k,v in counts(row).items()))

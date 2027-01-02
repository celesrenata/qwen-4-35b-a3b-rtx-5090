"""Replay completion order and slot timing for each mixed batch."""
from pathlib import Path
from collections import defaultdict,Counter
from statistics import median
import json,sys
data=defaultdict(list)
last=Counter()
size=Counter()
for d in sorted(Path(sys.argv[1]).glob('*-16-*')):
    arm=d.name.split('-')[-1]
    for row in map(json.loads,(d/'results.jsonl').read_text().splitlines()):
        if row['trial']<0:continue
        n=len(row['keys'])
        assert len(row['done'])==n
        size[n,arm]+=1
        for i,t in row['done'].items():
            assert t[:4]==['BDONE',i,'256','length']
            key=row['keys'][int(i)].rstrip('0123456789')
            data[n,arm,key].append((float(t[4]),int(t[7])))
        slot=int(next(reversed(row['done'])))
        last[n,arm,row['keys'][slot].rstrip('0123456789')]+=1
print('| Clients | Setting | Task | Median slot time ms | Median windows | Last to finish / batches |')
print('|---:|---|---|---:|---:|---:|')
for (n,arm,k),entries in sorted(data.items()):
    times,windows=zip(*entries)
    print(f'| {n} | {arm} | {k} | {median(times):.1f} | {median(windows):.1f} | {last[n,arm,k]} / {size[n,arm]} |')

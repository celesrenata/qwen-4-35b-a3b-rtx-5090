"""Replay only measured outputs. Reconstruct each batch's windows from admission markers."""
import json,statistics,sys,math,re
from collections import defaultdict
from pathlib import Path
root=Path(sys.argv[1])
pilot=root.name.endswith('spec120')
measurements=defaultdict(list)
refs={}
for d in sorted(root.glob('*-*')):
    if not (d/'results.jsonl').is_file():continue
    slots,spec=map(int,d.name.split('-')[-2:])
    w=8 if spec==8 else spec+2
    lines=(d/'messages').read_text().splitlines()
    assert any(f' spec={w} ' in s for s in lines)
    assert any('spill_experts=0 spill_total=10240' in s for s in lines)
    logs=(d/'draft.log').read_text().splitlines()
    start=[i for i,l in enumerate(logs) if l.startswith('R ')]+[len(logs)]
    cursor=0
    rows=list(map(json.loads,(d/'results.jsonl').read_text().splitlines()))
    for row in rows:
        n=len(row['keys'])
        events=logs[start[cursor]:start[cursor+n]]
        cursor+=n
        widths=[int(l.split()[1]) for l in events if l.startswith('W ')]
        assert widths and max(widths)<=w
        for j,ids in enumerate(row['tokens']):
            k=(n,row['trial'],row['keys'][j])
            assert refs.setdefault(k,ids)==ids,(d,k)
        if row['trial']<0:continue
        assert all(len(ids)==256 for ids in row['tokens'])
        kind='copy' if row['keys'][0].startswith('repeat') else 'code'
        done=list(row['done'].values())
        assert len(done)==n and all(int(t[1 if n==1 else 2])==256 for t in done)
        off=6 if n==1 else 5
        values=dict(tokens=256*n,seconds=row['elapsed'],first=[v*1000 for v in row['ttft'].values()],
            accepted=sum(int(t[off]) for t in done),offered=sum(int(t[off+1]) for t in done),
            windows=len(widths),wide=sum(v>8 for v in widths),widest=max(widths),
            decode_ms=sum(float(t[4]) for t in done) if n==1 else None)
        measurements[n,kind,w].append((d.name,values))
    assert cursor==len(start)-1
def rate(rows):return sum(z['tokens'] for _,z in rows)/sum(z['seconds'] for _,z in rows)
print('| Clients | Task | Rows | Output t/s | vs 8 | Process rates | TTFT median ms | Accepted | >8 rows / total | Max | Solo decode t/s |')
print('|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|')
for (n,k,w),rows in sorted(measurements.items()):
    def total(key):return sum(z[key] for _,z in rows)
    assert len(rows)==(2 if pilot else 8 if n==1 else 4)
    tt=statistics.median(v for _,z in rows for v in z['first'])
    sub=sorted(set(d for d,z in rows),key=lambda d:int(d.split('-')[0]))
    block=' / '.join(f'{rate([r for r in rows if r[0]==a]):.1f}' for a in sub)
    decode=f"{1000*total('tokens')/total('decode_ms'):.1f}" if n==1 else '—'
    pct=100*(rate(rows)/rate(measurements[n,k,8])-1)
    print(f"| {n} | {k} | {w} | {rate(rows):.1f} | {pct:+.2f}% | {block} | {tt:.1f} | {total('accepted')/total('offered'):.1%} | {total('wide')} / {total('windows')} | {max(v['widest'] for _,v in rows)} | {decode} |")

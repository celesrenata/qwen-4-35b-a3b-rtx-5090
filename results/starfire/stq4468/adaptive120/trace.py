"""Verify each adaptive slot against its own previous observed acceptances."""
from collections import defaultdict, Counter
from pathlib import Path
import sys,json
root=Path(sys.argv[1])
neural=root.name.endswith("adaptneural")
counts=defaultdict(Counter)
for folder in sorted(root.glob('*-adaptive')):
    lines=(folder/'draft.log').read_text().splitlines()
    starts=[i for i,line in enumerate(lines) if line.startswith('R ')]+[len(lines)]
    cursor=0
    for record in map(json.loads,(folder/'results.jsonl').read_text().splitlines()):
        n=len(record['keys'])
        streams=[[] for _ in range(n)]
        caps=[8]*n
        tag=None
        for line in lines[starts[cursor]:starts[cursor+n]]:
            parts=line.split()
            if parts[0]=='A':
                assert tag is None
                tag=tuple(map(int,parts[1:]))
            elif parts[0]=='W':
                width,accepted,lookup=map(int,parts[1:4])
                if n>1 and tag is None:
                    assert width==1 and accepted==0
                    continue  # admission before slot handoff
                slot,actual,terminal=tag if tag else (0,None,False)
                tag=None
                assert 0<=slot<n and 0<=accepted<width<=caps[slot]
                cap=16 if (lookup or (neural and width==8 and accepted==7)) and width>=8 and accepted/(width-1)>=.85 else 8
                if actual is not None and not terminal:assert actual==cap
                streams[slot].append((width,accepted,lookup,caps[slot],cap))
                caps[slot]=cap
        assert tag is None
        cursor+=n
        if record['trial']<0:continue
        for slot,stream in enumerate(streams):
            assert stream
            key=record['keys'][slot].rstrip('0123456789')
            c=counts[n,key]
            c['requests']+=1
            c['windows']+=len(stream)
            c['wide']+=sum(w>8 for w,*_ in stream)
            c['up']+=sum(old<new for _,_,_,old,new in stream[:-1])
            c['down']+=sum(old>new for _,_,_,old,new in stream[:-1])
            c['switch']+=any(old>new for _,_,_,old,new in stream[:-1])
            c['extra']+=sum(max(0,w-8) for w,*_ in stream)
            c['accepted']+=sum(max(0,a-7) for _,a,*_ in stream)
    assert cursor==len(starts)-1
print('| Clients | Task | Requests | Wide / windows | Increases | Decreases | Requests returning to 8 | Extra accepted / offered |')
print('|---:|---|---:|---:|---:|---:|---:|---:|')
for (n,key),c in sorted(counts.items()):
    print(f"| {n} | {key} | {c['requests']} | {c['wide']} / {c['windows']} | {c['up']} | {c['down']} | {c['switch']} | {c['accepted']} / {c['extra']} |")

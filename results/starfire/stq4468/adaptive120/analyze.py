"""Reconstruct admission groups, per-slot limits and matched throughput."""
import sys,json,statistics,collections
from pathlib import Path
root=Path(sys.argv[1])
neural=root.name.endswith("adaptneural")
metrics=collections.defaultdict(list)
stats=collections.Counter()
quality={}
for folder in sorted(root.glob('*-*-*'),key=lambda p:int(p.name.split('-')[0])):
    seq,slots,arm=folder.name.split('-')
    if not (folder/'results.jsonl').exists():continue
    messages=(folder/'messages').read_text()
    assert 'spill_experts=0 spill_total=10240' in messages
    assert f" spec={8 if arm=='base' else 16} " in messages
    rows=list(map(json.loads,(folder/'results.jsonl').read_text().splitlines()))
    log=(folder/'draft.log').read_text().splitlines()
    starts=[i for i,l in enumerate(log) if l.startswith('R ')]+[len(log)]
    pos=0
    for r in rows:
        n=len(r['keys'])
        batch=log[starts[pos]:starts[pos+n]]
        pos+=n
        limits=[8]*n
        tag=None
        wide=0
        for l in batch:
            if l.startswith('A '):
                tag=list(map(int,l.split()[1:]))
                continue
            if not l.startswith('W '):continue
            t,a,lookup=map(int,l.split()[1:4])
            assert 0<=a<t
            wide+=t>8
            if arm!='adaptive':continue
            # Solo logs do not carry slot IDs. Batch A records precede each slot W.
            idx,after,end=(0,None,0) if tag is None else tag
            tag=None
            old=limits[idx]
            assert t<=old,(folder.name,r['keys'][idx],idx,t,old)
            new=16 if (lookup or (neural and t==8 and a==7)) and t>=8 and 100*a>=85*(t-1) else 8
            if after is not None and not end:assert after==new,(folder.name,l,after,new)
            limits[idx]=new
            if r['trial']>=0:
                stats[n,'windows']+=1
                if new!=old and not end:stats[n,'up' if new>old else 'down']+=1
                if n>1 and len(set(limits))>1:stats[n,'distinct']+=1
        if r['trial']<0:continue
        assert len(r['tokens'])==n and all(len(t)==256 for t in r['tokens'])
        for name,tokens in zip(r['keys'],r['tokens']):
            key=(n,r['trial'],name)
            assert quality.setdefault(key,tokens)==tokens,(folder.name,key)
        tag=r['keys'][0].rstrip('0123456789') if n==1 else 'mixed'
        sample=(int(seq),n*256,r['elapsed'],list(r['ttft'].values()),wide)
        metrics[n,tag,arm].append(sample)
        if n==1:metrics[1,'all',arm].append(sample)
    assert pos==len(starts)-1
def rate(v):
    return sum(r[1] for r in v)/sum(r[2] for r in v)
print('| Clients | Work | Limit | Pooled t/s | vs 8 | vs 16 | First / second t/s | Median TTFT ms | Wide windows |')
print('|---:|---|---|---:|---:|---:|---|---:|---:|')
for n,kind in sorted(set(k[:2] for k in metrics)):
    for arm in ('base','wide','adaptive'):
        v=metrics[n,kind,arm]
        if not v:continue
        runs=sorted(set(r[0] for r in v))
        rates=' / '.join(f'{rate([r for r in v if r[0]==i]):.1f}' for i in runs)
        first=statistics.median(t for r in v for t in r[3])*1000
        gains=[100*(rate(v)/rate(metrics[n,kind,ref])-1) for ref in ('base','wide')]
        print(f'| {n} | {kind} | {arm} | {rate(v):.1f} | {gains[0]:+.2f}% | {gains[1]:+.2f}% | {rates} | {first:.1f} | {sum(r[4] for r in v)} |')
print()
for n in (1,4,16):
    print(f"- {n} clients, {stats[n,'windows']} adaptive windows, {stats[n,'up']} increases and {stats[n,'down']} decreases in the replay.")

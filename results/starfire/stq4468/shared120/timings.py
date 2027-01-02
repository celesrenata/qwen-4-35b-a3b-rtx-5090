import csv,sys,datetime,collections
from statistics import mean
from pathlib import Path
root=Path(sys.argv[1])
def stamps(file):
    lines=file.read_text().splitlines()
    assert lines[0]=='# dropped 0'
    return sorted(tuple(map(int,l.split()[1:])) for l in lines if l.startswith('T '))
def summary(rows):
    a=[r for r in rows if r[2]==32]
    b=[r for r in rows if r[2]==-1]
    c=[r for r in rows if r[2]==64]
    assert len(b)==len(c)>0
    assert all(m[0]<d[0] for m,d in zip(b,c))
    gu=mean(y-x for x,y,_ in a)/1000
    down=mean(y-x for x,y,_ in c)/1000
    overlap=mean(max(0,m[1]-d[0]) for m,d in zip(b,c))/1000
    return gu,down,overlap,down-overlap
clocks=[(datetime.datetime.strptime(t,'%Y/%m/%d %H:%M:%S.%f').timestamp(),float(sm),float(mem)) for t,sm,mem,*_ in csv.reader((root/'clocks.csv').open())]
print('| Live process | Gate/up µs | Down µs | Mid overlap µs | Down after mid µs | SM MHz | Memory MHz |')
print('|---|---:|---:|---:|---:|---:|---:|')
for path in sorted(root.glob('diag*/kernels')):
    rows=stamps(path)
    clock=[(sm,mem) for t,sm,mem in clocks if rows[0][0]/1e9<=t<=rows[-1][1]/1e9]
    assert len(clock)>95
    print('|',path.parent.name,'|',' | '.join(f'{n:.3f}' for n in summary(rows)),'|',round(mean(s for s,m in clock),1),'|',round(mean(m for s,m in clock),1),'|')
print()
for path in sorted(root.glob('diag*/kernels')):
    bands=[line.split() for line in path.read_text().splitlines() if 'exl3_pair_bands_v8_dev_kernel' in line]
    assert len(bands)==2 and all(int(n)>22000 for n,t,k in bands)
    names=[k.rsplit('_x',1) for n,t,k in bands]
    assert names[0][0]==names[1][0] and {x for name,x in names}=={'32','64'}
    assert ('282894c4_15_exl3_pair_w4_cu' if path.parent.name.endswith('base') else 'c6122759_15_exl3_pair_w4_cu') in names[0][0]
digests=(root/'output.sha256').read_text().splitlines()
assert len(digests)==4 and len(set(digests))==1 and len(digests[0])==64
print('Full replay output SHA-256',digests[0])
times=collections.defaultdict(list)
plans=[]
for filename in ['0-base','1-wide','2-wide','3-base']:
    data=(root/(filename+'.replay')).read_text().splitlines()
    assert data[-1]=='exact'
    current=[l for l in data if l.startswith('plan ')]
    assert len(current)==2
    if plans:assert current==plans
    plans=current
    assert [l for l in data if l.startswith('graph ')]==[f'graph {m} 0 pdl {4*m}' for j in range(2) for m in range(2)]
    for line in data:
        if not line.startswith('time '):continue
        _,j,m,v=line.split()
        times[int(j),int(m),filename.split('-')[1]].append(float(v))
print()
print('| Groups | Wide groups | Wide rows / total | PDL | Base graph µs | Wide graph µs | Duration change |')
print('|---|---|---|---|---:|---:|---:|')
for j,plan in enumerate(plans):
    sizes=list(map(int,plan.split()[7:]))
    assert len(sizes)==int(plan.split()[2]) and sum(sizes)==int(plan.split()[3])
    assert all(1<=v<=8 for v in sizes)
    wide=[v for v in sizes if v>4]
    for m in range(2):
        x,y=[times[j,m,k] for k in ('base','wide')]
        assert len(x)==len(y)==16
        print(f'| {len(sizes)} | {len(wide)} | {sum(wide)} / {sum(sizes)} | {m} | {mean(x):.3f} | {mean(y):.3f} | {100*(mean(y)/mean(x)-1):+.2f}% |')
print()
from statistics import median
print('| Live process | Paired calls | Median reuse gap µs | Gate/up through down µs |')
print('|---|---:|---:|---:|')
for path in sorted(root.glob('diag*/kernels')):
    rows=stamps(path)
    gaps=[]
    spans=[]
    for i,(start,end,k) in enumerate(rows):
        if k==64 and i>=2 and rows[i-2][2]==32 and rows[i-1][2]==-1:
            gaps.append((start-rows[i-2][1])/1000)
            spans.append((end-rows[i-2][0])/1000)
    assert len(gaps)>22000
    print(f'| {path.parent.name} | {len(gaps)} | {median(gaps):.3f} | {mean(spans):.3f} |')
starts=[datetime.datetime.fromisoformat(l).timestamp() for l in (root/'progress.log').read_text().splitlines() if l[:4].isdigit() and l[4:5]=='-']
samples=[(datetime.datetime.strptime(t,'%Y/%m/%d %H:%M:%S.%f').timestamp(),float(sm),float(temp),float(w)) for t,sm,mem,w,temp,u in csv.reader((root/'clocks.csv').open())]
print()
print('| Timed run | SM MHz | GPU °C | Power W |')
print('|---|---:|---:|---:|')
for start,path in zip(starts[:8],sorted(root.glob('[0-7]-*/results.jsonl')),strict=True):
    active=[s[1:] for s in samples if start+8<=s[0]<start+18]
    assert len(active)>85
    print('|',path.parent.name,'|',' | '.join(f'{mean(col):.1f}' for col in zip(*active)),'|')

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
if not (root/"timing").exists():sys.exit(0)
timing=collections.defaultdict(list)
for line in (root/'timing').read_text().splitlines():
    if line.startswith('time '):
        _,j,m,a,v=line.split()
        timing[int(j),int(m),int(a)].append(float(v))
print('| Groups | PDL | Arm | Gate/up µs | Down µs | Mid overlap µs | Down after mid µs | Full graph µs |')
print('|---|---|---|---:|---:|---:|---:|---:|')
for j,g in enumerate([199,154]):
    for mode in range(2):
        for arm in range(2):
            r=stamps(root/f'fixed{arm}.kernels')
            assert len(r)==2322*4
            i=4*(1161*j+1+mode*580+4)
            rows=r[i:i+576*4]
            assert [x[2] for x in rows]==[32,-1,64,-2]*576
            times=timing[j,mode,arm]
            assert len(times)==16
            print('|',g,'|',mode,'|',['base','isolated'][arm],'|',' | '.join(f'{n:.3f}' for n in (*summary(rows),mean(times))),'|')
print()
counters=collections.defaultdict(dict)
for r in csv.DictReader(line for line in (root/'ncu.csv').read_text().splitlines() if line.startswith('"')):
    i=int(r['ID'])
    assert r['Grid Size']==f"({[32,64][i%2]}, {[768,512][i//8]}, 1)"
    assert ('isolated_' in r['Kernel Name'])==(i%8 in [2,4])
    counters[i][r['Metric Name']]=float(r['Metric Value'].replace(',',''))
assert len(counters)==16
print('| Groups | Stage | Arm | TEX read hits | TEX read misses | Overall L2 hit % | SM MHz |')
print('|---|---|---|---:|---:|---:|---:|')
for j,g in enumerate([199,154]):
    for k in [0,1]:
        for a,indices in enumerate([[0,6],[2,4]]):
            pair=[counters[j*8+k+i] for i in indices]
            def metric(key):return mean(d[key] for d in pair)
            hits,misses=[metric('lts__t_sectors_srcunit_tex_op_read_lookup_'+h+'.sum') for h in ['hit','miss']]
            print('|',g,'|',['gate/up','down'][k],'|',['base','isolated'][a],f"| {hits:.1f} | {misses:.0f} | {metric('lts__t_sector_hit_rate.pct'):.3f} | {metric('sm__cycles_elapsed.avg.per_second')/1e6:.1f} |")

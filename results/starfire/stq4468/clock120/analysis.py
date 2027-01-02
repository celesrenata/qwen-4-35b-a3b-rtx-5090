"""Process-level clock observations and balanced throughput contrasts."""
from checkclock import samples,window
from statistics import mean,stdev
from pathlib import Path
import sys,json,math
d=Path(sys.argv[1])
entries=Path('order').read_text().split()
assert entries==[f"{i:02d}-"+('base' if x=='A' else 'wide') for i,x in enumerate('ABBABAABBAABABBA')]
data=samples(d)
rows=[]
def summarize(name):
    row=json.loads((d/name/'results.jsonl').read_text())
    active=window(d,name,data)
    assert len(active)>90 and all(t[0]-s[0]<.5 for s,t in zip(active,active[1:]))
    sm=[x[1] for x in active]
    mem=[x[2] for x in active]
    flags=sum(x[6] for x in active)
    return dict(name=name,arm=name.split('-')[-1],seconds=row['elapsed'],rate=32768/row['elapsed'],sm=mean(sm),lo=min(sm),hi=max(sm),mem=min(mem),peak=max(mem),power=mean(x[3] for x in active),temp=mean(x[4] for x in active),n=len(active),flags=flags,counts={x['item']:x['done'][5:8] for x in row['requests']})
def table(records):
    print('| Run | Tokens/s | Mean SM MHz | SM range | Memory MHz | W | °C | Flagged / samples |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    for x in records:
        print('| {name} | {rate:.2f} | {sm:.2f} | {lo}–{hi} | {mem}–{peak} | {power:.1f} | {temp:.1f} | {flags}/{n} |'.format(**x))
    print()
print('## Calibration')
table([summarize(p.name) for p in sorted(d.glob('trial*-base')) if (p/'results.jsonl').exists()])
for name in entries:
    if not (d/name/'results.jsonl').exists():break
    rows.append(summarize(name))
print('## Comparison')
table(rows)
if len(rows)<16:
    assert '--partial' in sys.argv
    sys.exit()
def contrast(group):
    a,b=[[x for x in group if x['arm']==k] for k in ('base','wide')]
    assert len(a)==len(b)
    rates=[32768/mean(x['seconds'] for x in g) for g in (a,b)]
    sm=[mean(x['sm'] for x in g) for g in (a,b)]
    return rates[0],rates[1],100*(rates[1]/rates[0]-1),sm[0],sm[1]
blocks=[rows[i:i+4] for i in range(0,16,4)]
pairs=[rows[i:i+2] for i in range(0,16,2)]
print('| Comparison | Base t/s | Wide t/s | Change | Base MHz | Wide MHz |')
print('|---|---:|---:|---:|---:|---:|')
groups=[(f'Block {i+1}',g) for i,g in enumerate(blocks)]
groups.extend([(k+' first',[x for pair in pairs if pair[0]['arm']==k for x in pair]) for k in ('base','wide')])
for title,g in groups+[('Pooled',rows)]:
    a,b,p,m,n=contrast(g)
    print(f'| {title} | {a:.2f} | {b:.2f} | {p:+.4f}% | {m:.2f} | {n:.2f} |')
print()
v=[math.log(1+contrast(g)[2]/100) for g in blocks]
margin=3.182446305*stdev(v)/2
print('Approximate 95% interval from four log ratios',*[f'{100*math.expm1(mean(v)+s*margin):+.3f}%' for s in (-1,1)])
print()
print('Wide wins',sum(contrast(p)[2]>0 for p in pairs),'of 8 adjacent pairs.')
print('Clock samples',sum(x['n'] for x in rows),'with',sum(x['flags'] for x in rows),'flagged.')
print('Per-run requests with different draft counts versus run 00',*[sum(x['counts'][k]!=v for k,v in rows[0]['counts'].items()) for x in rows])
print()
print('| Pair | First | Relative t/s | SM difference | Relative t/s per MHz |')
print('|---|---|---:|---:|---:|')
for i,g in enumerate(pairs+[rows]):
    a,b,p,m,n=contrast(g)
    print(f"| {i+1 if i<8 else 'Pooled'} | {g[0]['arm'] if i<8 else 'both'} | {p:+.4f}% | {100*(n/m-1):+.4f}% | {100*(b*m/(a*n)-1):+.4f}% |")
print()
print('Leave-one-block-out throughput changes',*[f'{contrast(rows[:j]+rows[j+4:])[2]:+.4f}%' for j in range(0,16,4)])

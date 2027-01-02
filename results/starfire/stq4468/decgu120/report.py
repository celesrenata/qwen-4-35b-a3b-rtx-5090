from collections import defaultdict
import json,sys,math
from statistics import median,mean
from pathlib import Path
from policy import ARRIVAL
def p95(xs):return sorted(xs)[math.ceil(.95*len(xs))-1]
def stats(rows,kind='all'):
    items=[x for row in rows for x in row['requests']]
    if kind in ['train','held']:
        items=[r for r in items if r['key'].startswith('code') and (int(r['key'][4:])%4>=2)==(kind=='held')]
    elif kind!='all':
        items=[x for x in items if x['key'].startswith(kind)]
    a,o,w=[sum(int(x['done'][i]) for x in items)/len(rows) for i in (5,6,7)]
    assert 0<=a<=o and w>0
    duration=mean(r['elapsed'] for r in rows)
    end=[x['end']-ARRIVAL[x['item']] for x in items]
    return dict(rate=32768/duration,accepted=a,offered=o,rejected=o-a,windows=w,accept=100*a/o,
                rows=o+w,med=median(end),p95=p95(end),service=p95([x['end']-x['sent'] for x in items]),
                first=p95([x['first']-ARRIVAL[x['item']] for x in items]))
def report(root):
    runs=defaultdict(list)
    for path in sorted(root.glob('[0-5]*/results.jsonl')):
        row,=map(json.loads,path.read_text().splitlines())
        runs[path.parent.name.split('-')[1]].append(row)
    print('| Build | Output t/s | vs base | Forward / reverse | Code first p95 | Code completion p50 / p95 | All dispatch p95 |')
    print('|---|---:|---:|---|---:|---:|---:|')
    for arm,rs in runs.items():
        s=stats(rs)
        c=stats(rs,'code')
        pair=' / '.join(f"{stats([r])['rate']:.1f}" for r in rs)
        print(f"| {arm} | {s['rate']:.1f} | {100*(s['rate']/stats(runs['base'])['rate']-1):+.2f}% | {pair} | {c['first']:.3f} | {c['med']:.3f} / {c['p95']:.3f} | {s['service']:.3f} |")
    print()
    print('| Work | Build | Offered | Rejected | Acceptance | Windows | Verified rows | Service p95 | Completion p95 |')
    print('|---|---|---:|---:|---:|---:|---:|---:|---:|')
    for kind in ['all','code','train','held','edit','repeat']:
        for arm,rs in runs.items():
            s=stats(rs,kind)
            print(f"| {kind} | {arm} | {s['offered']:g} | {s['rejected']:g} | {s['accept']:.2f}% | {s['windows']:g} | {s['rows']:g} | {s['service']:.3f} | {s['p95']:.3f} |")
    print()
    print('| Order | Build | Code completion p95 | Held completion p95 | Code dispatch p95 | Held dispatch p95 |')
    print('|---|---|---:|---:|---:|---:|')
    for arm,rs in runs.items():
        for i,r in enumerate(rs):
            c,h=[stats([r],k) for k in ['code','held']]
            print(f"| {['forward','reverse'][i]} | {arm} | {c['p95']:.3f} | {h['p95']:.3f} | {c['service']:.3f} | {h['service']:.3f} |")
if __name__=='__main__':report(Path(sys.argv[1]))

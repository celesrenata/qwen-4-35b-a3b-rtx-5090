"""Pooled timings and paired sensitivity. All latency columns in seconds."""
from collections import defaultdict
from statistics import median
import sys,json
from pathlib import Path
from policy import ARRIVAL,INTERACTIVE
from replay import p95
def rows(root):
    groups=defaultdict(list)
    for path in sorted(root.glob('*/results.jsonl')):
        for r in map(json.loads,path.read_text().splitlines()):
            groups[r['clients'],r['mode']].append(r)
    return groups
def stats(runs):
    samples=defaultdict(list)
    elapsed=sum(row['elapsed'] for row in runs)
    for row in runs:
        for r in row['requests']:
            i=r['item']
            kind='interactive' if INTERACTIVE[i] else 'background'
            for group in ['all',kind]:
                samples[group+'wait'].append(r['sent']-ARRIVAL[i])
                samples[group+'first'].append(r['first']-ARRIVAL[i])
                samples[group+'total'].append(r['end']-ARRIVAL[i])
                samples[group+'service'].append(r['end']-r['sent'])
                samples[group+'stream'].append(r['end']-r['first'])
    values={'rate':sum(len(r['requests'])*r['n'] for r in runs)/elapsed,
            'outstanding':sum(samples['allservice'])/elapsed,
            'drain':elapsed/len(runs)}
    for k,valueset in samples.items():
        values[k]=p95(valueset)
        values[k+'50']=median(valueset)
    return values
def report(groups):
    print('| Cap | Policy | Output t/s | Interactive wait p95 | Interactive first p95 | Interactive completion p50 / p95 | Background completion p95 |')
    print('|---:|---|---:|---:|---:|---:|---:|')
    for (cap,policy),runs in sorted(groups.items()):
        s=stats(runs)
        print(f"| {cap} | {policy} | {s['rate']:.1f} | {s['interactivewait']:.3f} | {s['interactivefirst']:.3f} | {s['interactivetotal50']:.3f} / {s['interactivetotal']:.3f} | {s['backgroundtotal']:.3f} |")
    print()
    print('| Cap | Policy | Outstanding | All dispatch p95 | Interactive dispatch p95 | Interactive first to finish p95 | All arrival p95 | Drain time |')
    print('|---:|---|---:|---:|---:|---:|---:|---:|')
    for (cap,policy),runs in sorted(groups.items()):
        s=stats(runs)
        print(f"| {cap} | {policy} | {s['outstanding']:.2f} | {s['allservice']:.3f} | {s['interactiveservice']:.3f} | {s['interactivestream']:.3f} | {s['alltotal']:.3f} | {s['drain']:.3f} |")
    print()
    print('| Cap | Order | FIFO / priority t/s | Rate change | Interactive p95 change | Background p95 change |')
    print('|---:|---|---:|---:|---:|---:|')
    for cap in [8,12,14,16]:
        a=groups.get((cap,'fifo'),[])
        b=groups.get((cap,'priority'),[])
        def pair(x,y,label):
            u,v=stats(x),stats(y)
            def diff(key):
                return f"{100*(v[key]/u[key]-1):+.2f}%"
            print(f"| {cap} | {label} | {u['rate']:.1f} / {v['rate']:.1f} | {diff('rate')} | {diff('interactivetotal')} | {diff('backgroundtotal')} |")
        for j,(x,y) in enumerate(zip(a,b)):
            pair([x],[y],['forward','reverse'][j])
        if len(a)==len(b)==2:pair(a,b,'pooled')
if __name__=='__main__':report(rows(Path(sys.argv[1])))

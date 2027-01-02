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
def metrics(runs):
    s=stats(runs)
    stalls=[]
    gaps=[]
    first=[]
    for r in runs:
        for x in r['requests']:
            if not INTERACTIVE[x['item']]:
                if x['id']>=16:first.append((x['first']-x['sent'])*1000)
                continue
            times=[b[0] for b in x['bursts']]
            delta=[(y-x)*1000 for x,y in zip(times,times[1:])]
            stalls.append(max(delta))
            gaps+=delta
    s.update(worst=p95(stalls),gap=p95(gaps),slow=sum(g>50 for g in gaps)/len(runs),bgstart=p95(first))
    return s
def report(root):
    groups=defaultdict(list)
    for path in sorted(root.glob('*/results.jsonl')):
        for row in map(json.loads,path.read_text().splitlines()):
            groups[str(row['pace'])].append(row)
    print('| Groups | Output t/s | Change | Interactive TTFT p95 | Completion p95 | Background p95 | Dispatch p95 all | Streaming p95 interactive |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    base=metrics(groups['0'])
    for arm,runs in groups.items():
        s=metrics(runs)
        print(f"| {arm} | {s['rate']:.1f} | {(s['rate']/base['rate']-1)*100:+.2f}% | {s['interactivefirst']:.3f} | {s['interactivetotal']:.3f} | {s['backgroundtotal']:.3f} | {s['allservice']:.3f} | {s['interactivestream']:.3f} |")
    print()
    print('| Groups | Gap p95 ms | Longest gap per request p95 ms | Gaps >50 ms per run | Background refill TTFT p95 ms after dispatch |')
    print('|---|---:|---:|---:|---:|')
    for arm,runs in groups.items():
        s=metrics(runs)
        print(f"| {arm} | {s['gap']:.2f} | {s['worst']:.2f} | {s['slow']:.1f} | {s['bgstart']:.1f} |")
    print()
    print('| Groups | Order | Output t/s | Interactive completion p95 | Longest gap p95 ms |')
    print('|---|---|---:|---:|---:|')
    for arm,runs in groups.items():
        for i,r in enumerate(runs):
            s=metrics([r])
            print(f"| {arm} | {['forward','reverse'][i]} | {s['rate']:.1f} | {s['interactivetotal']:.3f} | {s['worst']:.2f} |")
    print()
    print('| Groups | Held | Progress | Finished | Budget | Hold p50 / p95 ms | Background refill first p95 ms from reservation |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for arm,runs in groups.items():
        bg=[r for row in runs for r in row['requests'] if r['id']>=16 and not INTERACTIVE[r['item']]]
        held=[r for r in bg if 'witness' in r]
        waits=[(r['sent']-r['reserved'])*1000 for r in bg]
        reasons=[r['release'] for r in held]
        total=p95([(r['first']-r['reserved'])*1000 for r in bg])
        print(f"| {arm} | {len(held)} | {reasons.count('progress')} | {reasons.count('finished')} | {reasons.count('budget')} | {median(waits):.1f} / {p95(waits):.1f} | {total:.1f} |")
if __name__=='__main__':report(Path(sys.argv[1]))

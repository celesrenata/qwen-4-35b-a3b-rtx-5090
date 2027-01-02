from collections import defaultdict
from statistics import median
from math import ceil
import json,sys
from pathlib import Path

root=Path(sys.argv[1])
groups=defaultdict(list)
for path in sorted(root.glob('*/results.jsonl')):
    arm=path.parent.name.split('-')[1]
    for line in path.read_text().splitlines():
        r=json.loads(line)
        groups[r['clients'],arm,r['mode']].append(r)

def rate(rows):
    return sum(len(r['requests'])*r['n'] for r in rows)/sum(r['elapsed'] for r in rows)

def p95(values):
    return sorted(values)[ceil(.95*len(values))-1]

print('| Clients | Width | Dispatch | Output t/s | First / second | vs waves | Outstanding | TTFT median / p95 ms | Latency median / p95 ms |')
print('|---:|---|---|---:|---|---:|---:|---|---|')
for c in (4,16):
    for arm in ['base','adaptive']:
        base=groups[c,arm,'wave']
        for mode in ['wave','refill']:
            rows=groups[c,arm,mode]
            if not rows or not base:continue
            req=[x for r in rows for x in r['requests']]
            byrun=' / '.join(f'{rate([r]):.1f}' for r in rows)
            def latency(key):
                values=[1000*(x[key]-x['sent']) for x in req]
                return f'{median(values):.1f} / {p95(values):.1f}'
            busy=sum(x['end']-x['sent'] for x in req)/sum(r['elapsed'] for r in rows)
            pct=100*(rate(rows)/rate(base)-1)
            print(f"| {c} | {arm} | {mode} | {rate(rows):.1f} | {byrun} | {pct:+.2f}% | {busy:.2f} | {latency('first')} | {latency('end')} |")
print()
print('| Clients | Width | Dispatch | Fresh code median / p95 ms | Edit median / p95 ms | Repeat median / p95 ms | Refill send gap p95 ms | Refill admission p95 ms |')
print('|---:|---|---|---|---|---|---:|---:|')
for (c,arm,mode),rows in sorted(groups.items()):
    if not rows:continue
    gaps=[]
    waits=[]
    times=defaultdict(list)
    for row in rows:
        free={}
        for r in sorted(row['requests'],key=lambda x:x['id']):
            times[r['key'].rstrip('0123456789')].append(1000*(r['end']-r['sent']))
            if mode=='refill' and r['slot'] in free:
                gaps.append(1000*(r['sent']-free[r['slot']]))
                waits.append(1000*(r['adm']-r['sent']))
            free[r['slot']]=r['end']
    task=' | '.join(f'{median(times[t]):.1f} / {p95(times[t]):.1f}' for t in ['code','edit','repeat'])
    gap=f'{p95(gaps):.3f} | {p95(waits):.1f}' if gaps else '— | —'
    print(f'| {c} | {arm} | {mode} | {task} | {gap} |')
print()
print('| Clients | Width | Dispatch | Mean drain time s | Backlog completion median / p95 s | Admitted requests (mean) |')
print('|---:|---|---|---:|---|---:|')
for (c,arm,mode),rows in sorted(groups.items()):
    if not rows:continue
    elapsed=sum(r['elapsed'] for r in rows)
    req=[t for row in rows for t in row['requests']]
    ends=[t['end'] for t in req]
    active=sum(t['end']-t['adm'] for t in req)/elapsed
    print(f'| {c} | {arm} | {mode} | {elapsed/len(rows):.3f} | {median(ends):.3f} / {p95(ends):.3f} | {active:.2f} |')

"""Rank burst limits using archived per-request service durations."""
from policy import ARRIVAL,INTERACTIVE,KEYS,Queue,HERE,json
import heapq, math
def p95(xs):
    return sorted(xs)[math.ceil(len(xs)*.95)-1]
def simulate(limit,service):
    q=Queue(limit)
    completed=[]
    now=0
    latency=[[],[]]
    while q.waiting:
        if len(completed)==16:
            now=heapq.heappop(completed)
        i=q.pop(now)
        if i is None:
            now=ARRIVAL[q.waiting[0]]
            while completed and completed[0]<=now:heapq.heappop(completed)
            continue
        end=now+service[i]
        heapq.heappush(completed,end)
        latency[int(INTERACTIVE[i])].append(end-ARRIVAL[i])
    return [p95(v) for v in latency]
if __name__=='__main__':
    root=HERE.parent/'refill120'
    runs=sorted((root/(root/'job.id').read_text().strip()).glob('*-adaptive/results.jsonl'))
    assert len(runs)==2
    for name in ('inputs.json','queue16.json','gold.json'):
        assert (HERE/name).read_bytes()==(root/name).read_bytes()
    for f in runs:
        row,=[r for r in map(json.loads,f.read_text().splitlines()) if r['clients']==16 and r['mode']=='refill']
        requests=sorted(row['requests'],key=lambda r:r['id'])
        assert [r['key'] for r in requests]==KEYS
        service=[r['end']-r['sent'] for r in requests]
        for limit in (0,1,2,3,4,128):
            print(f.parent.name,limit,'background / interactive p95 s',*(round(v,3) for v in simulate(limit,service)))

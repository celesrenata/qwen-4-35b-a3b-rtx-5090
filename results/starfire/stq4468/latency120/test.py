from controlled import check, drive, gold, KEYS
from policy import Queue, ARRIVAL, INTERACTIVE
from collections import deque
from validate import parse
from pathlib import Path
# Check parser against the previous run's real tagged and untagged tokens.
base=Path('../refill120')
import json
for path in (base/(base/'job.id').read_text().strip()).glob('*-adaptive'):
    lines=iter((path/'messages').read_text().splitlines())
    while not next(lines).startswith('READY '):pass
    for r in map(json.loads,(path/'results.jsonl').read_text().splitlines()):
        c=r['clients']
        if (path.name.startswith('1') and r['mode']=='wave') or (path.name.startswith('2') and r['mode']=='refill'):
            for n in (64,96):parse(lines,c,n,None)
        if r['mode']=='refill':parse(lines,c,256,r['requests'])
        else:
            for i in range(0,len(r['requests']),c):parse(lines,c,256,r['requests'][i:i+c])
    print(path.name,'prior messages replayed')
for c in (8,12,14,16):
    for mode in ('fifo','priority'):
        events=deque()
        active={}
        now=0
        def send(slot,key,n,more):
            assert slot not in active
            active[slot]=key
            events.extend([['T',gold[key][0]],['BADM',slot,'1']])
        def receive():
            global now
            if not events:
                now+=.098
                slot=list(active)[-1 if len(active)%3 else 0]
                key=active.pop(slot)
                events.extend([['BT',slot,*gold[key][1:]],['BDONE',str(slot),'256','length']])
            return events.popleft()
        r=drive(KEYS,c,mode,256,send,receive,lambda:now)
        check(r)
        assert not events and not active
        print(c,mode,'OK')
q=Queue(3,[0,0,0,0,1.41],[False,True,True,True,True])
assert [q.pop(2) for _ in range(5)]==[1,2,3,0,4]
q=Queue(3,[0,1.41],[False,True])
assert q.pop(2)==0
q=Queue(3,[0,1.4],[False,True])
assert q.pop(1.4)==1

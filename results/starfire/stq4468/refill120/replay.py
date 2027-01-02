from refill import *
from collections import deque

def replay(path, plans):
    with path.open() as f:
        it=(l.split() for l in f)
        while next(it)[0]!='READY':pass
        for keys,c,mode,n in plans:
            yield drive(keys,c,mode,n,lambda *a:None,lambda:next(it))
        assert not any(t and t[0] in ('BADM','BT','T','BDONE','BWAIT','ERR') for t in it)

def test():
    src,=Path('../adaptive120').glob('20*neural')
    for arm in ['6-16-base','5-16-adaptive']:
        rows=[json.loads(l) for l in (src/arm/'results.jsonl').read_text().splitlines()]
        plans=[(r['keys'],len(r['keys']),'wave',len(r['tokens'][0])) for r in rows]
        for rec,ref in zip(replay(src/arm/'messages',plans),rows,strict=True):
            for r in rec['requests']:assert r['tokens']==ref['tokens'][r['id']]
        print(arm,'prior protocol replay exact')
    for c in [4,16]:
        for mode in ['wave','refill']:
            events=deque()
            def send(slot,k,n,more):
                events.extend([['T',gold[k][0]],['BADM',slot,'1']])
                active[slot]=k
            def recv():
                if not events:
                    s=max(active) if len(active)%2 else min(active)
                    k=active.pop(s)
                    events.extend([['BT',s,*gold[k][1:]],['BDONE',str(s),'256','length']])
                return events.popleft()
            active={}
            row=drive(load(f'queue{c}'),c,mode,256,send,recv)
            check(row)
            assert not active and not events
            print(c,mode,'slot reuse replay exact')
if __name__=='__main__':test()

"""Generate from the frozen protocol driver, retaining its admission-token handling."""
from pathlib import Path
s=Path('../refill120/refill.py').read_text()
s=s.replace('Closed-loop finite FIFO','Controlled refill').replace('import json,','from policy import Queue, KEYS, ARRIVAL, INTERACTIVE\nimport json,')
s=s.replace('    cursor = 0','    cursor = 0\n    queue = Queue(3 if mode=="priority" else 0) if n==256 else None')
s=s.replace('        k = keys[cursor]', '''        sent = clock()-start
        item = queue.pop(sent) if queue else cursor
        if item is None:
            raise RuntimeError("arrival stream ran dry before refill")
        k = keys[item]''').replace('id=cursor, key=k, slot=slot, sent=clock()-start','id=cursor, item=item, key=k, slot=slot, sent=sent')
s=s.replace("if mode=='refill' and cursor<len(keys):","if cursor<len(keys):")
s=s[:s.index('def check(')]+'''def check(row):
    c, n, mode = (row[k] for k in ('clients','n','mode'))
    items = sorted(row['requests'], key=lambda x:x['id'])
    assert len(items)==len(KEYS)==128 and n==256 and mode in ('fifo','priority')
    ends = sorted(r['end'] for r in items)
    assert ends[-1]==row['elapsed'] and ends==[r['end'] for r in row['requests']]
    queue = Queue(3 if mode=='priority' else 0)
    last=0
    for i,r in enumerate(items):
        slot=r['slot']
        assert last<=r['sent']<=r['first']<=r['end']
        last=r['sent']
        assert i==r['id'] and 0<=slot<c
        assert r['sent']<=r['adm']<=r['end'] and r['done'][:4]==['BDONE',str(slot),'256','length']
        idx=queue.pop(last)
        assert idx==r['item'] and r['key']==KEYS[idx]
        assert r['tokens']==gold[r['key']], (c,mode,i,r['key'])
        if i<c:
            assert slot==i
        else:
            prev=row['requests'][i-c]
            assert slot==prev['slot'] and prev['end']<=last
    assert not queue.waiting

'''+s[s.index('def live('):]
s=s.replace('([16,4] if reverse else [4,16])','([16,14,12,8] if reverse else [8,12,14,16])').replace("q=load(f'queue{c}')","q=KEYS")
s=s.replace("['refill','wave'] if reverse else ['wave','refill']","['priority','fifo'] if reverse else ['fifo','priority']")
s=s.replace('    adaptive = arm', '    assert arm=="adaptive"\n    adaptive = arm')
Path('controlled.py').write_text(s)

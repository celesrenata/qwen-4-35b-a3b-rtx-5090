"""Replay actual wire records independently of the recorded dispatch timings."""
from controlled import check, KEYS, Path, json, sys
assert __debug__
def validate(root):
    for order in (0,1):
        path=root/str(order)
        lines=iter((path/'messages').read_text().splitlines())
        startup=[]
        for line in lines:
            startup.append(line)
            if line.startswith('READY '):break
        assert any('continuous=1' in s and 'batch_slots=16' in s for s in startup)
        assert any('spill_experts=0 spill_total=10240' in s for s in startup)
        rows=list(map(json.loads,(path/'results.jsonl').read_text().splitlines()))
        plans=[(c,m) for c in ([16,14,12,8] if order else [8,12,14,16])
              for m in (['priority','fifo'] if order else ['fifo','priority'])]
        assert [(row['clients'],row['mode']) for row in rows]==plans
        for i,row in enumerate(rows):
            check(row)
            c=row['clients']
            if not i%2:
                for n in [64,96]: parse(lines,c,n,None)
            parse(lines,c,256,row['requests'])
        assert all(s.startswith('INFO') or not s for s in lines)
        print(order,'1024 timed requests exact')
def parse(lines,c,n,records):
    active={i:[] for i in range(c)}
    pending=list(range(c))
    done=0
    total=c if records is None else len(records)
    reuse=0
    while done<total:
        msg=next(lines).split()
        if not msg:continue
        op=msg[0]
        if op=='REUSED':
            assert msg==['REUSED','0']
            reuse+=1
        elif op=='T':active[pending[0]].extend(map(int,msg[1:]))
        elif op=='BT':active[int(msg[1])].extend(map(int,msg[2:]))
        elif op=='BADM':
            assert pending.pop(0)==int(msg[1]) and msg[2] in ('1','2')
        elif op=='BDONE':
            slot=int(msg[1])
            tokens=active.pop(slot)
            assert len(tokens)==n and msg[2:4]==[str(n),'length'] and slot not in pending
            if records:
                r=records[done]
                assert (slot,tokens,msg)==(r['slot'],r['tokens'],r['done'])
            if done+c<total:
                active[slot]=[]
                pending.append(slot)
            done+=1
        else:assert op in ('INFO','RESUME','DONE','PP'),msg
    assert not pending and not active and reuse==total
if __name__=='__main__':validate(Path(sys.argv[1]))

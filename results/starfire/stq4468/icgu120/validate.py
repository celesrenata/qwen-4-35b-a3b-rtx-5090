"""Replay actual wire records independently of the recorded dispatch timings."""
from controlled import check, KEYS, Path, json, sys
assert __debug__
def validate(root):
    for order in '0-capture 1-A 2-C 3-C 4-A diag0-A diag1-B diag2-C diag3-C diag4-B diag5-A'.split():
        path=root/str(order)
        tags=[l for l in (path/'engine.log').read_text().splitlines() if 'STARFIRE GU' in l]
        assert tags==([] if not order.endswith('-C') else ['STARFIRE GU clone gridX=32']),tags
        assert ('preloaded GU regs 80' in (path/'engine.log').read_text()) == (order[-1] in 'BC')
        lines=iter((path/'messages').read_text().splitlines())
        startup=[]
        for line in lines:
            startup.append(line)
            if line.startswith('READY '):break
        assert any('continuous=1' in s and 'batch_slots=16' in s for s in startup)
        assert any('spill_experts=0 spill_total=10240' in s for s in startup)
        rows=list(map(json.loads,(path/'results.jsonl').read_text().splitlines()))
        assert [r['pace'] for r in rows]==[0]
        for n in [64,96]:parse(lines,16,n,None)
        for row in rows:
            check(row)
            assert (row['clients'],row['mode'])==(16,'priority')
            parse(lines,16,256,row['requests'])
            held=[x for x in row['requests'] if 'witness' in x]
            assert bool(held)==bool(row['pace'])
            print(order,row['pace'],len(held),'held, exact IDs')
        assert all(s.startswith('INFO') or not s for s in lines)
def parse(lines,c,n,records):
    active={i:[] for i in range(c)}
    chunks={i:[] for i in range(c)}
    pending=[x["slot"] for x in sorted(records,key=lambda x:x["sent"])] if records else list(range(c))
    admitted=set()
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
        elif op=='T':chunks[pending[0]].append(len(msg)-1);active[pending[0]].extend(map(int,msg[1:]))
        elif op=='BT':chunks[int(msg[1])].append(len(msg)-2);active[int(msg[1])].extend(map(int,msg[2:]))
        elif op=='BADM':
            assert pending.pop(0)==int(msg[1]) and msg[2] in ('1','2')
            assert int(msg[1]) not in admitted;admitted.add(int(msg[1]))
        elif op=='BDONE':
            slot=int(msg[1])
            admitted.remove(slot)
            tokens=active.pop(slot)
            assert len(tokens)==n and msg[2:4]==[str(n),'length']
            if records:
                r=records[done]
                times,sizes=zip(*r['bursts'])
                assert chunks[slot]==list(sizes) and times[0]==r['first'] and list(times)==sorted(times) and times[-1]<=r['end']
                assert (slot,tokens,msg)==(r['slot'],r['tokens'],r['done'])
            if done+c<total:
                active[slot]=[]
                chunks[slot]=[]

            done+=1
        else:assert op in ('INFO','RESUME','DONE','PP'),msg
    assert not pending and not active and reuse==total
if __name__=='__main__':validate(Path(sys.argv[1]))

"""Replay actual wire records independently of the recorded dispatch timings."""
from controlled import check, KEYS, Path, json, sys
assert __debug__
arms=['base','192','512','512','192','base']
def validate(root):
    for order,arm in enumerate(arms):
        path=root/f'{order}-{arm}'
        lines=iter((path/'messages').read_text().splitlines())
        startup=[]
        for line in lines:
            startup.append(line)
            if line.startswith('READY '):break
        assert any('continuous=1' in s and 'batch_slots=16' in s for s in startup)
        assert any('spill_experts=0 spill_total=10240' in s for s in startup)
        row,=map(json.loads,(path/'results.jsonl').read_text().splitlines())
        check(row)
        assert (row['clients'],row['mode'])==(16,'priority')
        for n in [64,96]:parse(lines,16,n,None)
        parse(lines,16,256,row['requests'])
        assert all(s.startswith('INFO') or not s for s in lines)
        hits=[int(l.split()[-1]) for l in (path/'engine.log').read_text().splitlines() if l.startswith('STARFIRE paced ')]
        assert set(hits)=={'base':set(),'192':{131},'512':{131,424}}[arm],(arm,hits)
        print(path.name,'exact, folds',hits.count(131),hits.count(424))
def parse(lines,c,n,records):
    active={i:[] for i in range(c)}
    chunks={i:[] for i in range(c)}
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
        elif op=='T':chunks[pending[0]].append(len(msg)-1);active[pending[0]].extend(map(int,msg[1:]))
        elif op=='BT':chunks[int(msg[1])].append(len(msg)-2);active[int(msg[1])].extend(map(int,msg[2:]))
        elif op=='BADM':
            assert pending.pop(0)==int(msg[1]) and msg[2] in ('1','2')
        elif op=='BDONE':
            slot=int(msg[1])
            tokens=active.pop(slot)
            assert len(tokens)==n and msg[2:4]==[str(n),'length'] and slot not in pending
            if records:
                r=records[done]
                times,sizes=zip(*r['bursts'])
                assert chunks[slot]==list(sizes) and times[0]==r['first'] and list(times)==sorted(times) and times[-1]<=r['end']
                assert (slot,tokens,msg)==(r['slot'],r['tokens'],r['done'])
            if done+c<total:
                active[slot]=[]
                chunks[slot]=[]
                pending.append(slot)
            done+=1
        else:assert op in ('INFO','RESUME','DONE','PP'),msg
    assert not pending and not active and reuse==total
if __name__=='__main__':validate(Path(sys.argv[1]))

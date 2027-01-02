"""Closed-loop finite FIFO driver for Basalt continuous BGEN."""
import json, os, subprocess, sys, time
from pathlib import Path

assert __debug__
here = Path(__file__).resolve().parent
def load(name):
    return json.loads((here/(name+'.json')).read_text())

prompts, gold = load('inputs'), load('gold')
def drive(keys, clients, mode, n, send, receive, clock=time.monotonic):
    """Keep at most clients requests outstanding. Reuse a slot only after BDONE."""
    active, finished = {}, []
    pending = []
    cursor = 0
    start = clock()
    def issue(slot, more):
        nonlocal cursor
        assert slot not in active
        k = keys[cursor]
        active[slot] = dict(id=cursor, key=k, slot=slot, sent=clock()-start, tokens=[])
        cursor += 1
        pending.append(slot)
        send(slot, k, n, more)
    while len(finished) < len(keys):
        if not active:
            count = min(clients, len(keys)-cursor)
            for slot in range(count):
                issue(slot, slot+1<count)
        msg = receive()
        now = clock()-start
        if not msg or msg[0] in ("INFO","RESUME","REUSED","DONE","PP"):
            continue
        if msg[0]=="T":
            msg=["BT",str(pending[0]),*msg[1:]]
        op = msg[0]
        if op not in ('BADM','BT','BDONE'):
            raise RuntimeError(msg)
        slot = int(msg[1])
        r = active[slot]
        if op=='BADM':
            assert pending.pop(0)==slot and "adm" not in r and msg[2] in ('1','2')
            r['adm'] = now
        elif op=='BT':
            assert msg[2:]
            r.setdefault('first',now)
            r['tokens'].extend(map(int,msg[2:]))
        else:
            assert msg[2:4]==[str(n),'length'] and len(r['tokens'])==n and 'adm' in r, msg
            r.update(end=now, done=msg)
            finished.append(active.pop(slot))
            if mode=='refill' and cursor<len(keys):
                issue(slot, False)
    return dict(clients=clients,mode=mode,n=n,elapsed=now,requests=finished)

def check(row):
    c, n, mode = (row[k] for k in ('clients','n','mode'))
    q = load(f'queue{c}')
    items = sorted(row['requests'], key=lambda x:x['id'])
    assert [r['key'] for r in items]==q and len(q)==8*c and n==256
    ends = sorted(r['end'] for r in items)
    assert ends[-1]==row['elapsed']
    free = [0]*c
    for i,r in enumerate(items):
        slot=r['slot']
        assert i==r['id'] and 0<=slot<c and free[slot]<=r['sent']<=r['first']<=r['end']
        assert r['sent']<=r['adm']<=r['end'] and r['done'][:4]==['BDONE',str(slot),'256','length']
        assert r['tokens']==gold[r['key']], (c,mode,i,r['key'])
        if i>=c:
            if mode=='refill':
                assert free[slot]==ends[i-c]
            else:
                assert r['sent']>=ends[i//c*c-1]
        free[slot]=r['end']

def live(out, model, arm, reverse):
    assert os.environ['GPUQ_JOB_DIR']
    out.mkdir()
    adaptive = arm=='adaptive'
    binary='long/adapt120/v2/bin/basalt' if adaptive else 'long/gather120/tile4Limit/bin/basalt'
    cmd=[binary,'--serve','--model',model,'--gpu','0','--kv','nvfp4','--max-context','4096','--prefill','2048','--spec','14' if adaptive else '8','--suffix-draft','3','--drafter','dflash2','--prompt-cache','0','--adapt-every','0','--expert-cache','10240','--expert-profile','port/data/profiles/qwen4exp-40x256.prof','--max-running','16','--greedy']
    (out/'command.json').write_text(json.dumps(cmd))
    env=dict(os.environ,STARFIRE_ADAPTIVE_VERIFY=str(int(adaptive)))
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=(out/'engine.log').open('w'),text=True,bufsize=1,env=env)
    log=(out/'messages').open('w')
    def receive():
        s=proc.stdout.readline()
        if not s or s.startswith(('ERR','BWAIT')):raise RuntimeError(s)
        log.write(s)
        return s.split()
    def send(slot,k,n,more):
        marker=' more=1' if more else ''
        print(f'BGEN {slot} {n} top_k=1 seed=4468{marker} '+','.join(map(str,prompts[k])),file=proc.stdin,flush=True)
    try:
        while receive()[0]!='READY':pass
        for c in ([16,4] if reverse else [4,16]):
            q=load(f'queue{c}')
            drive(q[:c],c,'wave',64,send,receive)
            drive(q[:c],c,'wave',96,send,receive)
            for mode in (['refill','wave'] if reverse else ['wave','refill']):
                row=drive(q,c,mode,256,send,receive)
                log.flush()
                with (out/'results.jsonl').open('a') as f:print(json.dumps(row),file=f)
                check(row)
                print(out.name,c,mode,round(len(q)*256/row['elapsed'],1),flush=True)
        print('QUIT',file=proc.stdin,flush=True)
        assert proc.wait(timeout=20)==0
    finally:
        if proc.poll() is None:proc.terminate();proc.wait(timeout=10)

if __name__=='__main__':
    live(Path(sys.argv[1]),sys.argv[2],sys.argv[3],int(sys.argv[4]))

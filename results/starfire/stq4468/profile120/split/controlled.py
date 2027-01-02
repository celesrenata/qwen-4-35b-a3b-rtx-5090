"""Controlled refill driver for Basalt continuous BGEN."""
from policy import Queue, KEYS, ARRIVAL, INTERACTIVE
import json, os, subprocess, sys, time
from pathlib import Path

assert __debug__
here = Path(__file__).resolve().parent
def load(name):
    return json.loads((here/(name+'.json')).read_text())

prompts, gold = load('inputs'), load('gold')
def drive(keys, clients, mode, n, send, receive, clock=time.monotonic, pace=0):
    """Keep at most clients requests outstanding. Reuse a slot only after BDONE."""
    active, finished = {}, []
    pending = []
    held = {}
    def dispatch(r,more=False):
        slot=r['slot']
        r['sent']=clock()-start
        active[slot]=r
        pending.append(slot)
        send(slot,r['key'],n,more)
    def release(now):
        if not held:return
        # Only count progress of requests already streaming at reservation.
        for slot,r in list(held.items()):
            witness=r['witness']
            live=active.get(witness[0])
            if live is None or live['id']!=witness[1]:
                reason='finished'
            elif len(live['bursts'])-witness[2]>=pace:
                reason='progress'
            elif now-r['reserved']>=0.075:
                reason='budget'
            else:
                continue
            r['release']=reason
            dispatch(held.pop(slot))
            break
    cursor = 0
    queue = Queue(3 if mode=="priority" else 0) if n==256 else None
    start = clock()
    def issue(slot, more):
        nonlocal cursor
        assert slot not in active and slot not in held
        sent = clock()-start
        item = queue.pop(sent) if queue else cursor
        if item is None:
            raise RuntimeError("arrival stream ran dry before refill")
        k = keys[item]
        r = dict(id=cursor, item=item, key=k, slot=slot, reserved=sent, tokens=[],bursts=[])
        cursor += 1
        if pace and n==256 and cursor>clients and len(prompts[k])>129:
            streaming=[x for x in active.values() if INTERACTIVE[x['item']] and x['bursts']]
            if streaming:
                oldest=min(streaming,key=lambda x:x['sent'])
                r['witness']=[oldest['slot'],oldest['id'],len(oldest['bursts'])]
                held[slot]=r
                return
        dispatch(r,more)
    while len(finished) < len(keys):
        if not active and held:
            release(clock()-start)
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
            r['bursts'].append([now,len(msg)-2])
            r['tokens'].extend(map(int,msg[2:]))
        else:
            assert msg[2:4]==[str(n),'length'] and len(r['tokens'])==n and 'adm' in r, msg
            r.update(end=now, done=msg)
            finished.append(active.pop(slot))
            if cursor<len(keys):
                issue(slot, False)
        release(now)
    return dict(pace=pace,clients=clients,mode=mode,n=n,elapsed=now,requests=finished)

def check(row):
    c, n, mode = (row[k] for k in ('clients','n','mode'))
    items = sorted(row['requests'], key=lambda x:x['id'])
    assert len(items)==len(KEYS)==128 and n==256 and mode in ('fifo','priority')
    ends = sorted(r['end'] for r in items)
    assert ends[-1]==row['elapsed'] and ends==[r['end'] for r in row['requests']]
    queue = Queue(3 if mode=='priority' else 0)
    last=0
    for i,r in enumerate(items):
        slot=r['slot']
        assert last<=r['reserved']<=r['sent']<=r['first']<=r['end']
        last=r['reserved']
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

def live(out, model, arm, reverse):
    assert os.environ['GPUQ_JOB_DIR']
    out.mkdir()
    adaptive=True
    binary='long/profile120/split/bin/basalt'
    cmd=[binary,'--serve','--model',model,'--gpu','0','--kv','nvfp4','--max-context','4096','--prefill','2048','--spec','14' if adaptive else '8','--suffix-draft','3','--drafter','dflash2','--prompt-cache','0','--adapt-every','0','--expert-cache','10240','--expert-profile','port/data/profiles/qwen4exp-40x256.prof','--max-running','16','--greedy']
    (out/'command.json').write_text(json.dumps(cmd))
    env=dict(os.environ,STARFIRE_ADAPTIVE_VERIFY=str(int(adaptive)))
    import struct
    (out/"ref").mkdir()
    env.update(CUDA_INJECTION64_PATH=str(here/"profile.so"),SF_KERNELS=str(out/"kernels"),SF_GROUPS=str(out/"groups"),SF_REF=str(out/"ref"))
    env.pop("SF_TRIM",None)
    if arm=="oracle":env["SF_TRIM"]="1"
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=(out/'engine.log').open('w'),text=True,bufsize=1,env=env)
    log=(out/'messages').open('w')
    def receive():
        s=proc.stdout.readline()
        if not s or s.startswith(('ERR','BWAIT')):raise RuntimeError(s)
        log.write(s)
        return s.split()
    next_id=0
    def send(slot,k,n,more):
        nonlocal next_id
        if n==256:
            (out/'ref'/str(slot)).write_bytes(struct.pack('=257i',next_id,*gold[k]))
            next_id+=1
        marker=' more=1' if more else ''
        print(f'BGEN {slot} {n} top_k=1 seed=4468{marker} '+','.join(map(str,prompts[k])),file=proc.stdin,flush=True)
    try:
        while receive()[0]!='READY':pass
        for c in [16]:
            q=KEYS
            drive(q[:c],c,'wave',64,send,receive)
            drive(q[:c],c,'wave',96,send,receive)
            for pace in [0]:
                row=drive(q,c,'priority',256,send,receive,pace=pace)
                log.flush()
                with (out/'results.jsonl').open('a') as f:print(json.dumps(row),file=f)
                check(row)
                print(out.name,pace,round(len(q)*256/row['elapsed'],1),sum('witness' in r for r in row['requests']),flush=True)
        print('QUIT',file=proc.stdin,flush=True)
        assert proc.wait(timeout=20)==0
    finally:
        if proc.poll() is None:proc.terminate();proc.wait(timeout=10)

if __name__=='__main__':
    live(Path(sys.argv[1]),sys.argv[2],sys.argv[3],int(sys.argv[4]))

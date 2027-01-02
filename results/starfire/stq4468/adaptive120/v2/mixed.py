import sys,json,subprocess as sp,os,time,hashlib
from pathlib import Path
assert os.environ['GPUQ_JOB_DIR']
p=Path(__file__).resolve().parent
cases=json.loads((p/'inputs.json').read_text())
out,model,spec,slots,rep=sys.argv[1:]
out=Path(out); out.mkdir()
slots=int(slots)
adaptive=rep=='adaptive'
os.environ['STARFIRE_ADAPTIVE_VERIFY']='1' if adaptive else '0'
cmd=['long/adapt120/v2/bin/basalt' if adaptive else 'long/gather120/tile4Limit/bin/basalt','--serve','--model',model,'--gpu','0','--kv','nvfp4','--max-context','4096','--prefill','2048','--spec',spec,'--suffix-draft','3','--drafter','dflash2','--prompt-cache','0','--adapt-every','0','--expert-cache','10240','--expert-profile','port/data/profiles/qwen4exp-40x256.prof','--max-running',str(slots),'--greedy','--draft-log',str(out/'draft.log')]
(out/'command.json').write_text(json.dumps(cmd))
log=(out/'messages').open('w')
proc=sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=(out/'engine.log').open('w'),text=True,bufsize=1)
def line():
    s=proc.stdout.readline()
    if not s:raise RuntimeError('closed '+str(proc.poll()))
    log.write(s); log.flush()
    if s.startswith(('ERR','BWAIT')):raise RuntimeError(s)
    return s.split()
def run(keys,n,trial):
    batch=len(keys)
    results=[[] for k in keys]; done={};adm=0;first={}
    start=time.monotonic()
    for i,k in enumerate(keys):
        head=f'BGEN {i} ' if slots>1 else 'GEN '
        more=' more=1' if i+1<batch else ''
        print(head+str(n)+' top_k=1 seed=4468'+more+' '+','.join(map(str,cases[k])),file=proc.stdin,flush=True)
    while len(done)<batch:
        t=line()
        if not t:continue
        if t[0] in ('T','BT'):
            idx=adm if t[0]=='T' else int(t[1])
            vals=t[1:] if t[0]=='T' else t[2:]
            if vals:first.setdefault(idx,time.monotonic()-start)
            results[idx].extend(map(int,vals))
        if t[0]=='BADM':
            assert int(t[1])==adm and int(t[2])>0,t
            adm+=1
        if t[0]=='DONE' and slots==1:done[0]=t
        if t[0]=='BDONE':done[int(t[1])]=t
    elapsed=time.monotonic()-start
    assert all(len(t)==n for t in results)
    rec=dict(keys=keys,trial=trial,tokens=results,done=done,elapsed=elapsed,ttft=first)
    with (out/'results.jsonl').open('a') as f:print(json.dumps(rec),file=f)
    print(out.name,trial,keys[0],batch,[len(t) for t in results],round(sum(map(len,results))/elapsed,1),flush=True)
    assert all(0<len(v)<=n for v in results) and len(first)==batch
try:
    while line()[0]!='READY':pass
    for c in ([1] if slots==1 else [4,16]):
        run(['code'+str(i) for i in range(c)],64,-1)
        run(['repeat'+str(i) for i in range(c)],96,-2)
        for trial in range(4):
            if c==1:
                order=['code','edit','repeat']
                if trial%2:order.reverse()
                for kind in order:run([kind+str(trial)],256,trial)
            else:
                # Reverse which slots get high-acceptance work every round.
                kinds=['code','repeat','edit','code']
                run([kinds[(i+trial)%4]+str((i+4*trial)%16) for i in range(c)],256,trial)
    print('QUIT',file=proc.stdin,flush=True)
    assert proc.wait(timeout=30)==0
finally:
    if proc.poll() is None:proc.terminate();proc.wait(timeout=10)

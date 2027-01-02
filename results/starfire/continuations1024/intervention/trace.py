"""Paired 1024-token continuations with compact decode selection capture."""
from pathlib import Path
import subprocess as sp,json,sys,time,os
assert __debug__ and os.environ['GPUQ_JOB_DIR']
root=Path(__file__).resolve().parent
out=Path(sys.argv[1])
model=sys.argv[2]
out.mkdir()
prompts=json.loads((root/'extended.json').read_text())
def sample(pid):
    s=sp.check_output(['nvidia-smi','--query-compute-apps=pid,used_gpu_memory','--format=csv,noheader,nounits'],text=True)
    return next(int(z.split(',')[1]) for z in s.splitlines() if z.split(',')[0].strip()==str(pid))
def run(label,cap):
    arm=label.split('-')[1]
    binary='long/shared120/wide/bin/basalt' if arm=='base' else str(root/arm)
    cmd=[binary,'--serve','--model',model,'--gpu','0','--kv','nvfp4','--max-context',str(cap),'--kv-pool','full','--prefill','4096','--prompt-cache','0','--adapt-every','0','--expert-cache','10240','--expert-profile','port/data/profiles/qwen4exp-40x256.prof']
    print(label,cap,time.strftime('%T'),flush=True)
    with (out/(label+'.log')).open('w') as log:
        p=sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,text=True)
        def wait(tag):
            got=[]
            for s in p.stdout:
                if s.startswith('T '):got.extend(map(int,s.split()[1:]))
                else:print(s.strip(),file=log,flush=True)
                if s.startswith('ERR'):raise RuntimeError(s)
                if s.startswith(tag):return s.split(),got
            raise RuntimeError(p.poll())
        try:
            ready,_=wait('READY')
            assert int(ready[1])==cap
            for i,ids in enumerate(prompts[:4] if arm=="history" else prompts):
                budget=64 if i==0 else 256 if i==1 or (arm=="history" and i==2) else 1024
                msg=f'GEN {budget} temperature=0 top_k=1 seed=4468 '+','.join(map(str,ids))
                start=time.monotonic()
                print(msg,file=p.stdin,flush=True)
                done,tokens=wait('DONE')
                elapsed=time.monotonic()-start
                assert int(done[2])==len(ids) and len(tokens)==int(done[1])
                mem=sample(p.pid)
                print(i,len(ids),len(tokens),mem,done[3:6],flush=True)
                with (out/'results.jsonl').open('a') as f:
                    print(json.dumps(dict(label=label,cap=cap,cmd=cmd,pid=p.pid,idx=i,n=len(ids),tokens=tokens,done=done,wall=elapsed,mib=mem)),file=f)
            print('QUIT',file=p.stdin,flush=True)
            assert p.wait(timeout=15)==0
        finally:
            if p.poll() is None:p.kill();p.wait()
for i,arm in enumerate(sys.argv[3:]):
    os.environ['TRACE_DIR']=str(out/arm)
    (out/arm).mkdir()
    run(f'{i}-{arm}',262144)

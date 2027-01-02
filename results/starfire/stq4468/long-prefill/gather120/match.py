"""Exercise GEN from real prefill fixtures. Only run inside a GPUQ job."""
import hashlib,sys,subprocess as sp,json,os
from pathlib import Path
def fixture(n,nonce):
    pre,body,post=([int(i) for i in l.strip().split(',') if i] for l in Path('port/data/bench/prefill.ids').read_text().splitlines() if l.strip())
    lead=pre+[1001+nonce,1137+nonce,4468,2410]
    take=n-len(lead)-len(post)
    assert take>0
    return ','.join(str(i) for i in lead+(body*(take//len(body)+1))[:take]+post)
def test(out,build,cap,model):
    out.mkdir()
    engine=Path(build)/'bin/basalt'
    rows=out/'rows.txt'
    cmd=[str(engine),'--serve','--model',model,'--kv','nvfp4','--max-context','73728','--prefill',str(cap),'--spec','0','--prompt-cache','0','--adapt-every','0','--expert-cache','10240','--expert-profile',str(Path('port/data/profiles/qwen4exp-40x256.prof').resolve()),'--gpu','0','--ppl-out',str(rows)]
    (out/'command.json').write_text(json.dumps(cmd))
    with (out/'engine.log').open('w') as err,(out/'messages').open('w') as log:
        proc=sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,text=True,bufsize=1)
        data=[]
        try:
            def until(tag):
                tok=[]
                for line in proc.stdout:
                    print(line.strip(),file=log,flush=True)
                    if line.startswith('ERR'):raise RuntimeError(line)
                    if line.startswith('T '):tok.append(line.split()[1])
                    if line.startswith(tag):return tok,line.split()
                raise RuntimeError('engine closed')
            until('READY')
            for i,n in enumerate([2110,8353,16676,33537,66617]):
                ids=fixture(n,i)
                print('GEN 32 top_k=1 seed=4468 '+ids,file=proc.stdin,flush=True)
                tokens,info=until('DONE')
                assert int(info[1])==len(tokens)>0 and int(info[2])==n and int(info[8])==0,info
                data.append([n,tokens])
            (out/'tokens.json').write_text(json.dumps(data))
            for i,n in enumerate([8353,66617]):
                print(f'GEN 1 score={n-16} score_top=64 ppl_t=16 '+fixture(n,20+i),file=proc.stdin,flush=True)
                until('DONE')
            print('QUIT',file=proc.stdin,flush=True)
            assert proc.wait(timeout=30)==0
        finally:
            if proc.poll() is None:proc.terminate();proc.wait()
    assert rows.stat().st_size>0
    print(build,sum(len(t) for n,t in data),'generated tokens',hashlib.sha256(rows.read_bytes()).hexdigest())
if __name__=='__main__':
    assert os.environ.get('GPUQ_JOB_DIR')
    target,build,cap,model=sys.argv[1:]
    test(Path(target),build,cap,model)

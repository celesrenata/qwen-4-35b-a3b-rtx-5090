"""Teacher-force matched keys and storage controls. Run only as an authorized GPU queue job."""
import json,os,subprocess as sp,sys
from pathlib import Path
def cases(root,watch):
    files=[root/'inputs/prefill.ids']
    if not watch: files+=sorted((root/'inputs').glob('*32K-0.ids'))
    for f in files:
        stream=list(map(int,f.read_text().strip().replace('\n',',').split(',')))
        starts=[2016,2047,4096,8192] if watch else ([1024,2051,4099,8193,16384] if f==files[0] else [2016,4096,16384])
        for start in starts:
            tokens=stream[:start+65]
            if len(tokens)!=start+65: raise ValueError(f)
            yield f.stem,start,tokens
def main(out,tag):
    if not os.getenv('GPUQ_JOB_DIR'):raise RuntimeError("requires GPU queue")
    root=Path(__file__).resolve().parent
    watch=tag.startswith('watch-')
    arm=tag.split('-')[-1]
    kind=arm[:-1]
    mult=int(arm[-1])
    assert mult in (1,2) and kind in ('fp','round','byte')
    binary=root/('rounded' if kind=='round' else 'control')/('wide' if mult==2 and kind!='byte' else 'basalt')
    model='/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt'
    cmd=[str(binary),'--serve','--model',model,'--gpu','0','--kv','nvfp4','--max-context','20480','--prefill','4096','--prompt-cache','0','--adapt-every','0','--expert-cache','10240','--expert-profile','port/data/profiles/qwen4exp-40x256.prof','--ppl-out',str(out/(tag+'.bin'))]
    if kind=='byte':cmd+=['--indexer-fp8']
    env={k:v for k,v in os.environ.items() if not k.startswith('BASALT_QSA_')}
    if kind=='byte':env['BASALT_QSA_FP8_BUDGET_MULT']=str(mult)
    if watch:env['BASALT_QSA_WATCH_BLOCK']='1'
    (out/(tag+'.json')).write_text(json.dumps([cmd,{k:v for k,v in env.items() if k.startswith('BASALT_QSA_')}]))
    with (out/(tag+'.log')).open('w') as log:
        proc=sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,text=True,env=env)
        def wait(key):
            for line in proc.stdout:
                if not line.startswith('T '):print(line.strip(),file=log,flush=True)
                if line.startswith('ERR'):raise RuntimeError(line)
                if line.startswith(key):return line
            raise RuntimeError(proc.poll())
        try:
            wait('READY')
            n=0
            for name,pos,tokens in cases(root,watch):
                print(f'GEN 1 temperature=0 score={pos} score_top=0 '+','.join(map(str,tokens)),file=proc.stdin,flush=True)
                done=wait('DONE').split()
                assert done[1:3]==['64',str(pos+1)] and done[5]=='length',done
                n+=64
            print('QUIT',file=proc.stdin,flush=True)
            assert proc.wait(timeout=15)==0
            assert (out/(tag+'.bin')).stat().st_size==n*(12+248320*4)
            print(tag,n,flush=True)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
if __name__=='__main__':main(Path(sys.argv[1]),sys.argv[2])

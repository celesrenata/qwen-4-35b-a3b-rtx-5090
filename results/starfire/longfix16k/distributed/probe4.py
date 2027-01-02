"""Record actual selected blocks and exact full-vocabulary scores, one process per arm."""
import json,os,struct,subprocess as sp,sys,tempfile,time
from pathlib import Path
def read_ids(file):
    result={}
    with file.open('rb') as f:
        while h:=f.read(32):
            layer,start,n,cap=struct.unpack('<4q',h)
            assert 0<=layer<10 and 0<n<=4096 and 2048<=cap<=4096,(layer,start,n,cap)
            origin=f.tell()
            for pos in [4095,8191,12287,*range(16368,16385)]:
                if start<=pos<start+n:
                    f.seek(origin+4*cap*(pos-start))
                    size=2048+(pos+1)%4
                    cells=struct.unpack('<%di'%size,f.read(size*4))
                    full=sorted(set(x//4 for x in cells if x<4*((pos+1)//4)))
                    assert len(full)==512 and full[0]>=0 and len(set(cells))==size and max(cells)<=pos
                    assert set(cells)=={4*b+i for b in full for i in range(4)}|set(range((pos+1)//4*4,pos+1))
                    result[f'{layer}:{pos}']=full
            f.seek(origin+n*cap*4)
    return result
def main(root,out,arm):
    assert __debug__ and os.environ['GPUQ_JOB_DIR']
    family,mode=arm.split('-')
    nv=family=='nv'
    path=root/family/mode
    if nv and mode in ('base','e4'):path=root.parent/'fp8diag.uuK7NB/control/basalt'
    if not nv and mode=='base':path=Path('long/shared120/wide/bin/basalt')
    model='/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt' if nv else '/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt'
    out.mkdir()
    cmd=[str(path),'--serve','--model',model,'--gpu','0','--kv','nvfp4','--max-context','20480','--prefill','4096','--prompt-cache','0','--adapt-every','0','--expert-cache','10240','--expert-profile','port/data/profiles/qwen4exp-40x256.prof','--ppl-out',str(out/'scores.bin')]
    if nv and mode in ('e4','packed'):cmd+=['--indexer-fp8']
    (out/'command.json').write_text(json.dumps(cmd))
    clean=len(sys.argv)>3
    prompts=json.loads((root/('distributed.json' if clean else 'prompts.json')).read_text())
    with tempfile.TemporaryDirectory(dir='/dev/shm') as tmp,(out/'engine.log').open('w') as log,(out/'records.jsonl').open('w') as rec:
        dump=Path(tmp)/'blocks'
        env=dict(os.environ,BASALT_QSA_FP8_BUDGET_MULT='1',BASALT_QSA_DUMP=str(dump))
        if clean:
            env.pop('BASALT_QSA_DUMP')
        proc=sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,text=True,env=env)
        def wait(key):
            tokens=[]
            for line in proc.stdout:
                if line.startswith('T '):tokens+=list(map(int,line.split()[1:]))
                else:print(line.strip(),file=log,flush=True)
                if line.startswith('ERR'):raise RuntimeError(line)
                if line.startswith(key):return line.split(),tokens
            raise RuntimeError(proc.poll())
        try:
            wait('READY')
            for name,ids in prompts.items():
                score=name.startswith('score-')
                prefix='1 temperature=0 score=16384 score_top=0' if score else '96 temperature=0 top_k=1 seed=4468'
                print(f'GEN {prefix} '+','.join(map(str,ids)),file=proc.stdin,flush=True)
                done,tokens=wait('DONE')
                assert int(done[2])==16384+int(score) and (int(done[1])==64 if score else 0<len(tokens)<=96),done
                blocks={} if clean else read_ids(dump)
                if not clean and len(blocks)<180: print('check dump',name,len(blocks),flush=True)
                if not clean:dump.unlink()
                print(json.dumps(dict(case=name,tokens=tokens,done=done,blocks=blocks),separators=(',',':')),file=rec,flush=True)
            print('QUIT',file=proc.stdin,flush=True)
            assert proc.wait(timeout=15)==0
            assert clean or (out/'scores.bin').stat().st_size==448*(12+248320*4)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
    print(arm,'completed',len(prompts),flush=True)
if __name__=='__main__':main(Path(__file__).resolve().parent,Path(sys.argv[1]),sys.argv[2])

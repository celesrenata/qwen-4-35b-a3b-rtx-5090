import os,sys,json,subprocess as sp
from pathlib import Path
out=Path(sys.argv[1])
tag=sys.argv[2]
mode=tag.split('-')[-1]
assert os.environ['GPUQ_JOB_DIR'] and mode in ('fp32','x1','x2','repeat')
engine='/nix/store/sw7z1lq3pgy3rv17yklrzlc1zx9qn5jm-basalt-qwen4-starfire-cpu-tests-0.12.0/bin/basalt'
if tag.startswith('prior'):
    engine='/nix/store/cdzk7n64p0m0xn2asycw99cl0r7vb3b5-basalt-qwen4-starfire-cpu-tests-0.12.0/bin/basalt'
if tag.startswith('watch'):os.environ['BASALT_QSA_WATCH_BLOCK']='1'
model='/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt'
cmd=[engine,'--serve','--model',model,'--gpu','0','--kv','nvfp4','--max-context','20480','--prefill','4096','--prompt-cache','0','--adapt-every','0','--expert-cache','10240','--expert-profile','port/data/profiles/qwen4exp-40x256.prof','--ppl-out',str(out/(tag+'.bin'))]
if mode!='fp32':cmd+=['--indexer-fp8']
if mode in ('x1','x2'):os.environ['BASALT_QSA_FP8_BUDGET_MULT']=mode[1]
else:os.environ.pop('BASALT_QSA_FP8_BUDGET_MULT',None)
ids=[int(v) for line in Path('port/data/bench/prefill.ids').read_text().splitlines() for v in line.split(',')]
(out/(tag+'.cmd')).write_text(json.dumps(cmd))
with (out/(tag+'.log')).open('w') as log:
    proc=sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,text=True)
    def wait(key):
        for line in proc.stdout:
            if not line.startswith('T '):print(line.strip(),file=log,flush=True)
            if line.startswith('ERR'):raise RuntimeError(line)
            if line.startswith(key):return
        raise RuntimeError(proc.poll())
    try:
        wait('READY')
        for pos in ([2016,2047,4096,8192] if tag.startswith('watch') else [1024,2051,4099,8193,16384]):
            tokens=ids[:pos+65]
            assert len(tokens)==pos+65
            print(f'GEN 1 temperature=0 score={pos} score_top=0 '+','.join(map(str,tokens)),file=proc.stdin,flush=True)
            wait('DONE')
        print('QUIT',file=proc.stdin,flush=True)
        assert proc.wait(timeout=15)==0
    finally:
        if proc.poll() is None:proc.kill();proc.wait()

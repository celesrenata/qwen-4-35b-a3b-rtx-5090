"""Matched simultaneous BGEN waves with admission, output and first-token clocks."""
from pathlib import Path
import sys,os,json,subprocess as sp,time
assert __debug__ and os.environ['GPUQ_JOB_DIR']
root=Path(__file__).resolve().parent
out=Path(sys.argv[1])
model=sys.argv[2]
out.mkdir()
p=json.loads((root/'bench.json').read_text())
prompts=[p[0][:4]+p[1+i%3][512+i*271:512+i*271+3964]+p[0][-128:] for i in range(16)]
assert all(len(x)==4096 for x in prompts)
for i,arm in enumerate(['base','packed','packed','base']):
    binary='long/shared120/wide/bin/basalt' if arm=='base' else str(root/'shared/packed')
    cmd=[binary,'--serve','--model',model,'--gpu','0','--kv','nvfp4','--max-context','8192','--prefill','4096','--max-running','16','--greedy','--kv-pool','full','--prompt-cache','0','--adapt-every','0','--expert-cache','10240','--expert-profile','port/data/profiles/qwen4exp-40x256.prof']
    with (out/f'{i}-{arm}.log').open('w') as log:
        proc=sp.Popen(cmd,stdout=sp.PIPE,stdin=sp.PIPE,stderr=log,text=True)
        def receive():
            s=proc.stdout.readline()
            if not s or s.startswith(('ERR','BWAIT')):raise RuntimeError(s)
            print(s.strip(),file=log)
            return s.split()
        try:
            while receive()[0]!='READY':pass
            for c,budget in [(16,32),(1,128),(4,128),(8,128),(16,128)]:
                rows=[dict(slot=k,tokens=[]) for k in range(c)]
                start=time.monotonic()
                for k,row in enumerate(rows):
                    marker=' more=1' if k<c-1 else ''
                    print(f'BGEN {k} {budget} top_k=1 seed=4468{marker} '+','.join(map(str,prompts[k])),file=proc.stdin,flush=True)
                done=0
                while done<c:
                    msg=receive()
                    now=time.monotonic()-start
                    op=msg[0]
                    if op=='REUSED':assert msg[1]=='0'
                    if op in ('INFO','RESUME','REUSED','DONE','PP'):continue
                    if op=='T':msg=['BT','0',*msg[1:]];op='BT'
                    row=rows[int(msg[1])]
                    if op=='BADM':row['adm']=now
                    elif op=='BT':
                        row.setdefault('first',now)
                        row['tokens']+=list(map(int,msg[2:]))
                    elif op=='BDONE':
                        assert len(row['tokens'])==int(msg[2]) and 'adm' in row and 'end' not in row
                        row.update(end=now,done=msg)
                        done+=1
                    else:raise RuntimeError(msg)
                print(i,arm,c,budget,now,sum(len(r['tokens']) for r in rows),flush=True)
                with (out/'waves.jsonl').open('a') as f:
                    print(json.dumps(dict(rep=i,arm=arm,c=c,budget=budget,rows=rows,elapsed=now,cmd=cmd)),file=f)
            print('QUIT',file=proc.stdin,flush=True)
            assert proc.wait(timeout=15)==0
        finally:
            if proc.poll() is None:proc.kill();proc.wait()

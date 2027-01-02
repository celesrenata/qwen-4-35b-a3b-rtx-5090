"""Matched GEN runs on the unmodified production reference or the test executable."""
from pathlib import Path
import json,os,sys,subprocess as sp,time,random,re,hashlib
W=Path(os.environ['W'])
native='/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt'
name,mode=sys.argv[1:3]
dm=mode.startswith('dm')
width=int(os.getenv('WIDTH','8'))
scale=float(os.getenv('SCALE','1'))
pack=W/('dm.basalt' if dm else 'target.basalt')
if not pack.is_symlink():pack.symlink_to('/proc/self/fd/9' if dm else '/proc/self/fd/8')
assert pack.stat().st_size==(35116180375 if dm else 34384262390)
os.environ.update(BASALT_QWEN4_OWN_MIN_RING='1',BASALT_QWEN4_PROMPT_WHOLE='1')
name,mode=sys.argv[1:3]
assert mode in ('greedy','dflash2','dm','dmb','base','off','fuse','graph','stockdf')
reps=int(sys.argv[3])
length=int(sys.argv[4])
spine=False

binary=native if mode in ('greedy','stockdf') else str(W/('base' if mode=='base' else 'engine/bin/basalt'))
args=[binary,'--serve','--model',str(pack),'--max-context','4096','--kv','nvfp4','--spec','1' if mode=='greedy' else os.getenv("SPEC","8"),'--greedy','--gpu','0','--prefill','2048','--indexer-fp8','--expert-profile','/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof','--expert-cache','10240','--prompt-cache','0','--max-running','1','--short-read','0','--suffix-draft','0']
if mode!='greedy':args+=['--drafter','dmtp' if dm else 'dflash2']
if dm:args+=['--dmtp-weights','bf16' if mode=='dmb' else 'nvfp4']
elif mode not in ('greedy','stockdf','base'):
 args+=['--exp',f'sf29_fuse={int(mode not in ("off","graph"))},sf29_graph={int(mode not in ("off","fuse"))},sf29_width={width},sf29_scale={scale},sf29_router={int(os.getenv("ROUTER","1"))}']
if os.environ.get('TRACE'):
 Path(name+'.windows').write_text('')
 args+=['--draft-log',name+'.windows']
prompts=json.load(open('prompts.json'))+json.load(open('short.json'))
long=os.getenv('LONG')
if long:
 import gzip
 prompts=json.load(gzip.open('ladder.gz'))
 args[args.index('4096')]='263168'
 args[args.index('2048')]=os.getenv('CHUNK','8192')
 if os.getenv('HOT'):args+=['--kv-resident','40960','--kv-ram-pool-mib','8192']
assert max(map(len,prompts))+length<=263168
print(name,args,flush=True)
info=[]
def readto(mark):
 ids=[]
 while True:
  line=p.stdout.readline()
  if not line or line.startswith('ERR'):raise RuntimeError((p.poll(),line))
  if line.startswith('T '):ids.append(int(line.split()[1]))
  if line.startswith('INFO'):info.append(line)
  if line.startswith(mark):return ids
def run(j,r):
 ids=prompts[j]
 payload='GEN '+str(length)+' '+','.join(map(str,ids))+'\n'
 start=time.perf_counter()
 p.stdin.write(payload);p.stdin.flush()
 ts=readto('DONE')
 dt=time.perf_counter()-start
 assert 0<len(ts)<=length
 print(json.dumps(dict(j=j,r=r,prompt=len(ids),dt=dt,ids=ts)),file=f,flush=True)
 print(name,r,j,len(ts),round(dt,4),flush=True)
with open(name+'.jsonl','w') as f,open(name+'.log','w') as log:
 p=sp.Popen(args,stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,pass_fds=(8,9),text=True)
 try:
  readto('READY')
  Path(name+'.info').write_text(''.join(info))
  assert 'expert_slots=10240 ' in ''.join(info) and 'lookup=0' in ''.join(info),info
  assert 'spill_experts=0 ' in ''.join(info)
  run(0,-1);run(1 if long else 18,-1)
  for r in range(reps):
   seq=list(range(len(prompts)))
   if not long:random.Random(20261228+r).shuffle(seq)
   elif (r+int(os.getenv("REV","0")))%2:seq.reverse()
   for j in seq:run(j,r)
 finally:
  p.stdin.close()
  p.wait(timeout=25)
 assert p.returncode==0,p.returncode
print(name,'COMPLETE')

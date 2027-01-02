from common import *
import threading,traceback,shutil
start=time.monotonic();deadline=start+23100
def heartbeat():
 while True:
  if not Path('/proc/'+os.environ['GUARD_PID']).exists() or time.monotonic()>deadline or (D/'STOP').exists():
   os._exit(2)
  time.sleep(1)
threading.Thread(target=heartbeat,daemon=True).start()
def event(*a):print(time.strftime('%FT%T%z'),*a,flush=True)
def phase(label,args,mode='',limit=2400):
 if time.monotonic()>=deadline-90:raise SystemExit('deadline')
 out=D/'runs'/label
 out.mkdir()
 cmd=[sys.executable,'-Bu',*map(str,args(out))]
 write(out/'invocation.json',dict(cmd=cmd,mode=mode))
 event('start',label,mode)
 t=time.monotonic()
 with open(out/'run.log','w') as log:
  p=sp.Popen(cmd,env=dict(os.environ,FOXFIRE_RECALL=mode),stdout=log,stderr=sp.STDOUT,start_new_session=True)
  try:rc=p.wait(timeout=limit)
  except sp.TimeoutExpired:
   os.killpg(p.pid,signal.SIGTERM)
   try:p.wait(10)
   except sp.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL)
   rc=124
 # Clear only server descendants of this campaign left by failed harnesses.
 mygroup=Path('/proc/self/cgroup').read_bytes()
 for path in Path('/proc').glob('[0-9]*/comm'):
  try:
   if path.read_text().strip()=='basalt' and (path.parent/'cgroup').read_bytes()==mygroup:
    os.kill(int(path.parent.name),signal.SIGTERM)
  except (OSError,ValueError):pass
 event('end',label,rc,round(time.monotonic()-t,1))
 with open('stages.jsonl','a') as f:print(json.dumps(dict(label=label,rc=rc,seconds=time.monotonic()-t)),file=f)
 return out
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert sha(B/'bin/basalt')=='14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b'
assert sha(pack)=='713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c'
from budget import previous,estimate,accepted
if 'foxfire64-worker.service' not in Path('/proc/self/cgroup').read_text() or 'foxfire64' not in os.environ.get('GPUQ_JOB','').lower():
 raise SystemExit('requires dedicated guarded queue worker')
if sp.check_output(['systemctl','show','foxfire-qwen4','-p','ActiveState','--value'],text=True).strip()!='inactive':raise SystemExit('production must be offline')
assert sha(D/'engine/bin/basalt')==Path('engine.sha256').read_text().split()[0]
arms=[('new',D/'enhanced','compact'),('raw',D/'raw','')]
def run(item,key,h,limit):
 arm,engine,mode=item
 label=f'{arm}-r{h}-mega-{key}'
 if deadline-time.monotonic()<limit+90:raise SystemExit('insufficient time for '+label)
 def args(o):
  if key=='tickets':return ['independent.py',o,engine,'large',h]
  return ['bench.py','mega-'+key,o,engine,h]
 out=phase(label,args,mode,limit)
 stage=json.loads(Path('stages.jsonl').read_text().splitlines()[-1])
 r=json.loads((out/'result.json').read_text()) if (out/'result.json').exists() else {}
 if stage['rc'] or not r:
  if key=='capacity' and r.get('status')=='boot_gate_failed' and len(r.get('boot_gate_failures',[]))==1 and r['boot_gate_failures'][0].startswith('engine boot accounting leaves '):return False
  raise SystemExit('failed '+label)
 if key=='probe':
  b=r.get('boot',{})
  event('measured',label,b.get('hot_cells'),b.get('expert_slots_boot'),b.get('vram_free_everything_mib'))
  if not r.get('loaded') or b.get('hot_cells')!=h or b.get('total_cells')!=1048576 or r.get('crash'):raise SystemExit('wrong profile '+label)
  return b.get('expert_slots_boot')==10240 and not r.get('boot_gate_failures')
 if key=='capacity' and not accepted(r,h):raise SystemExit('capacity rejected '+label)
 return True
for h in (24576,20480):
 plan=estimate(h)
 if plan['estimated_net_mib']<768:raise SystemExit('insufficient estimated headroom')
 event('estimate',plan)
 if all(run(item,'probe',h,240) for item in arms) and all(run(item,'capacity',h,3000) for item in arms):break
 event('expert gate failed',h)
else:raise SystemExit('no qualified profile')
write('qualified-capacity.json',plan)
for key,limit in [('speed',900),('tickets',720),('native',600),('conc',4200),('cancel',2000)]:
 for item in arms:run(item,key,h,limit)
event('completed')

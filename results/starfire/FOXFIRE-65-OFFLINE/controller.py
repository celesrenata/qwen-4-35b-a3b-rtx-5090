from common import *
import threading,traceback,shutil
start=time.monotonic();deadline=start+810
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
if 'foxfire65-worker.service' not in Path('/proc/self/cgroup').read_text() or 'foxfire65' not in os.environ.get('GPUQ_JOB','').lower():
 raise SystemExit('requires dedicated guarded queue worker')
if sp.check_output(['systemctl','show','foxfire-qwen4','-p','ActiveState','--value'],text=True).strip()!='inactive':raise SystemExit('production must be offline')
assert sha(D/'engine/bin/basalt')==Path('engine.sha256').read_text().split()[0]

errors=[]
for arm,key in [('raw','direct'),('new','direct'),('shared','d4')]:
 eng=D/('enhanced' if arm=='new' else 'raw')
 remaining=int(deadline-time.monotonic()-15)
 if remaining<60:raise SystemExit('deadline')
 out=phase(arm+'-'+key,lambda out:['bench.py',key,out,eng,40960],'compact' if arm=='new' else '',remaining)
 stage=json.loads(Path('stages.jsonl').read_text().splitlines()[-1])
 if stage['rc']:errors.append(stage['label'])
 sp.run([sys.executable,'-B','report.py'],timeout=12)
event('completed','failed harnesses',errors)
if errors:raise SystemExit(1)

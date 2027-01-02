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
if 'foxfire64c16headless-worker.service' not in Path('/proc/self/cgroup').read_text() or 'foxfire64' not in os.environ.get('GPUQ_JOB','').lower():
 raise SystemExit('requires dedicated guarded queue worker')
if sp.check_output(['systemctl','show','foxfire-qwen4','-p','ActiveState','--value'],text=True).strip()!='inactive':raise SystemExit('production must be offline')
assert sha(D/'engine/bin/basalt')==Path('engine.sha256').read_text().split()[0]
def accepted(r):
 return (r.get('status')=='pass' and r.get('ctxs')==[262144]*16 and
  r.get('boot',{}).get('hot_cells')==40960 and r['boot'].get('expert_slots_boot')==10240 and
  r.get('min_expert_slots')==10240 and r.get('exact')==[True]*16 and
  r.get('max_sessions_decoding_at_once')==16 and len(r.get('occupancy',[]))==16 and
  all(x and sum(x[:2])==262136 for x in r['occupancy']) and not r.get('crash') and
  not r.get('counters',{}).get('overflow_states') and not any(r.get('session_errors') or []))
errors=[]
labels=['capacity','corpus16-vision','spec','native','conc','tickets','screen','holdout','vision','direct','layer5','d3','d4','boundary','e4_32768_40_25500_0','e4_131072_30_123500_0','e4_32768_80_25500_2000','e4_131072_60_123500_2000','e4_262144_30_250000_2000']
for i,key in enumerate(labels):
 arms=['new','raw'] if i%2==0 else ['raw','new']
 if key=='d4':arms=['shared']
 for arm in arms:
  eng=D/('enhanced' if arm=='new' else 'raw')
  def args(out):
   if key=='tickets':return ['independent.py',out,eng,'normal']
   if key in ('screen','holdout'):return ['needles.py',out,eng,key]
   return ['bench.py',key,out,eng,40960]
  limit=min(3300 if key=='conc' else 2100,int(deadline-time.monotonic()-100))
  if limit<420:raise SystemExit('insufficient remaining time')
  out=phase(arm+'-'+key,args,'compact' if arm=='new' else '',limit)
  stage=json.loads(Path('stages.jsonl').read_text().splitlines()[-1])
  r=json.loads((out/'result.json').read_text()) if (out/'result.json').exists() else {}
  if stage['rc']:errors.append(stage['label'])
  if key=='capacity':
   if not accepted(r):raise SystemExit('capacity rejected '+arm)
   event('capacity passed',arm,r['decode_tokps_overlap_total'])
  if r.get('crash') or r.get('counters',{}).get('overflow_states'):raise SystemExit('engine failure')
  sp.run([sys.executable,'report.py'],stdout=sp.DEVNULL,timeout=45)
event('completed','failed stages',errors)
if errors:raise SystemExit(1)

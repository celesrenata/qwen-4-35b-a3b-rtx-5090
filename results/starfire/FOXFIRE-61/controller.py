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
def trial(name,mode,hold=False):
 out=phase(name,lambda o:['needles.py',o,D/'updated' if mode else B,'holdout' if hold else 'screen'],mode,1500)
 if (out/'result.json').exists():
  v=json.load(open(out/'result.json'));event(name,v);return v
 event('trial failure',name,(out/'run.log').read_text()[-420:])
 return {}
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert sha(B/'bin/basalt')=='14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b'
assert sha(pack)=='713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c'
event('identity verified')
selected=None
for mode in ('focused','compact','context'):
 s=trial('screen-'+mode,mode)
 if not s or s['historical']!=10 or s['correct']<56 or s['indexed']<19:continue
 h=trial('check-'+mode,mode,True)
 if h and h['correct']==54 and h['indexed']>=18:
  selected=mode;break
if selected:
 write('selected.json',dict(mode=selected,patch=sha(D/'update.patch')))
 event('passed initial gates',selected)
else:event('screen incomplete or unqualified')
for i in range(240):
 if Path('next.ready').exists():break
 time.sleep(5)
else:raise SystemExit('missing next phase')
from campaign import proceed
proceed(phase,selected,event,deadline)
event('completed')

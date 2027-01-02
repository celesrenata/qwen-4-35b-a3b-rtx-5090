import time,sys,os,json,subprocess as sp,concurrent.futures as cf,threading,gzip,hashlib,socket,urllib.request as ur,urllib.error as ue
from pathlib import Path
clock=time.perf_counter
base='http://127.0.0.1:18657'
cases=json.load(open('cases.json'))
assert len(cases)==98
def get(path):return json.load(ur.urlopen(base+path,timeout=6))
def prepare(c,arm,trial):
 raw=gzip.open(c['name']+'.gz','rb').read()
 assert hashlib.sha256(raw).hexdigest()==c['sha']
 b=json.loads(raw)
 b["reasoning_effort"]=trial.split("-")[1]
 if b.get("tools"):
  order=["inspect_shipment","schedule_pickup","cancel_pickup"]
  b["tools"].sort(key=lambda t:order.index(t["function"]["name"]))
 if arm=='on' and c['fmt']:b['response_format']=c['fmt']
 return ur.Request(base+'/v1/chat/completions',data=json.dumps(b).encode(),headers={'Content-Type':'application/json'})
def stream(c,arm,trial,gate,req):
 gate.wait(timeout=30)
 t=clock()
 r=dict(name=c['name'],arm=arm,trial=trial,start=t,first=None,last=None,content='',tools={},done=False,finish=None,usage=None)
 try:
  with ur.urlopen(req,timeout=600) as f:
   r['http']=f.status
   for line in f:
    if not line.startswith(b'data:'):continue
    data=line[5:].strip()
    if data==b'[DONE]':r['done']=True;break
    x=json.loads(data)
    if 'error' in x:raise RuntimeError(str(x['error'])[:250])
    if x.get('usage'):r['usage']=x['usage']
    for choice in x.get('choices',[]):
     d=choice['delta']
     if d.get('content') or d.get('tool_calls') or d.get('reasoning_content'):
      tick=clock()
      if r['first'] is None:r['first']=tick
      r['last']=tick
     r['content']+=d.get('content') or ''
     for u in d.get('tool_calls',[]):
      a=r['tools'].setdefault(u['index'],['',''])
      a[0]+=u['function'].get('name') or ''
      a[1]+=u['function'].get('arguments') or ''
     if choice.get('finish_reason'):r['finish']=choice['finish_reason']
    if x.get('timings'):r['timings']=x['timings']
 except ue.HTTPError as e:r.update(http=e.code,error=e.read(350).decode(errors='replace'))
 except Exception as e:r['error']=str(e)[:250]
 r['end']=clock()
 return r
def wave(arm,w,k,group,trial,out,pool):
 assert not Path('STOP').exists() and p.poll() is None
 Path('mode').write_text(trial)
 gate=threading.Barrier(w)
 reqs=[prepare(c,arm,trial) for c in group]
 print('begin',arm,k,w,trial,group[0]['name'])
 futures=[pool.submit(stream,c,arm,trial,gate,r) for c,r in zip(group,reqs,strict=True)]
 rows=[f.result() for f in futures]
 for r in rows:print(json.dumps(r),file=out,flush=True)
 errors=[r.get('error','incomplete') for r in rows if not r['done'] or not r['usage']]
 cached=sum((r['usage'] or {}).get('prompt_tokens_details',{}).get('cached_tokens',0) for r in rows)
 print('end',arm,k,w,trial,round(max(r['end'] for r in rows)-min(r['start'] for r in rows),3),'cached',cached,'errors',len(errors),errors[:1])
 if errors:raise RuntimeError(errors[0])
 trace=list(map(json.loads,open('trace.jsonl')))[-w:]
 assert len(trace)==w and all(t['mode']==trial for t in trace)
 expected_holds=(sum(not c['fmt'] for c in group) if trial.startswith(('B','C')) and '-off-' not in trial else 0)
 print('trace',trial,'held',sum(t['held'] for t in trace),'second passes',sum(len(t['passes'])>1 for t in trace),'max encode',round(max([d for t in trace for d in t['reencode']] or [0]),3))
sp.run(['sha256sum','--quiet','-c','inputs.sha256'],check=True)
for arm in ['on']:
 args=json.load(open('server.json'))+['--grammar' if arm=='on' else '--no-grammar']
 assert args[args.index('--host')+1]=='127.0.0.1'
 with socket.socket() as s:s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.bind(('127.0.0.1',18657))
 for _ in range(90):
  free=int(sp.check_output(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits']))
  if free>=28268:break
  time.sleep(1)
 else:raise RuntimeError('VRAM')
 with open(arm+'.log','x') as log,open(arm+'.jsonl','x') as out:
  p=sp.Popen(args,stdout=log,stderr=sp.STDOUT,env=dict(os.environ,FOXFIRE_TOOL_CONTINUATION='1',FOXFIRE_NATIVE_OPENING='1',FOXFIRE_MIXED_JSON='1',FF58_MODE=str(Path('mode').resolve()),FF58_TRACE=str(Path('trace.jsonl').resolve()),PYTHONPATH=str(Path('profile').resolve())+':'+os.environ['PYTHONPATH'],XDG_CACHE_HOME=str(Path(arm+'-cache').resolve()),PYTHONUNBUFFERED='1',PYTHONDONTWRITEBYTECODE='1'))
  try:
   for _ in range(180):
    if p.poll() is not None:raise RuntimeError('server exited')
    try:
     if get('/health')['loaded'] and get('/v1/models')['data'][0]['meta']['n_ctx']==262144:break
    except Exception:pass
    time.sleep(1)
   else:raise RuntimeError('load')
   time.sleep(2)
   def engine():
    child=sp.check_output(['pgrep','-P',str(p.pid),'-x','basalt'],text=True).strip()
    return Path('/proc/'+child+'/cmdline').read_bytes().decode().split('\0')
   argv=engine()
   Path(arm+'.args').write_text(json.dumps(argv))
   assert '262144x16' in argv
   with cf.ThreadPoolExecutor(16) as pool:
    cs={c['name']:c for c in cases}
    for trial,names in json.load(open('resume.json')):
     wave(arm,len(names),int(trial.split('-')[2]),[cs[n] for n in names],trial,out,pool)
  finally:
   p.terminate()
   try:p.wait(35)
   except sp.TimeoutExpired:p.kill();p.wait(10)
 print('complete',arm)
print('PASS campaign')

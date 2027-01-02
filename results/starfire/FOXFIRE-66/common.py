from pathlib import Path
import time,json,gzip,subprocess as sp,sys,os,urllib.request as ur,contextlib,signal,hashlib,collections
D=Path(__file__).resolve().parent
T=D.parents[2]/'tools'
B=Path(os.environ['B']); SP=Path(os.environ['py']).parent.parent
orig=json.load(open(D/'server.json'));pack=orig[orig.index('--model')+1];prof=orig[orig.index('--expert-profile')+1]
port=18657
def shape(mega=False):
 return (1048576,12,70000) if mega else (262144,16,49152)
def extra(mega=False,res=40960):
 n,w,p=shape(mega)
 return f'--max-running {w} --prefill 8192 --indexer-fp8 --expert-profile {prof} --kv-resident {res} --kv-ram-pool-mib {p} --slot-contexts {n}x{w} --vram-reserve-mib 128'
def flags(mega=False,spec=True,res=40960):
 return f'--max-context {shape(mega)[0]} --greedy --gpu 0 --kv nvfp4 --health-loading 503 '+extra(mega,res)+(' --spec 8 --drafter dflash2' if spec else ' --spec 0')
def write(p,obj):
 p=Path(p);temp=p.with_suffix('.tmp');temp.write_text(json.dumps(obj,indent=1,default=str));temp.replace(p)
def req(path,body=None,timeout=1200):
 q=ur.Request('http://127.0.0.1:'+str(port)+path,data=json.dumps(body).encode() if body else None,headers={'Content-Type':'application/json'})
 with ur.urlopen(q,timeout=timeout) as f:return json.load(f)
def chat(body):
 return req('/v1/chat/completions',body)
@contextlib.contextmanager
def server(out,engine,mega=False,vision=False,res=40960):
 home=out/'home';home.mkdir(exist_ok=True)
 cmd=[str(engine/'bin/basalt'),'serve',pack,'--python',str(SP/'bin/python3'),'--port',str(port)]+flags(mega,True,res).split()+(['--vision','dynamic'] if vision else [])
 write(out/'cmd.json',cmd)
 with open(out/'server.out','w') as log:
  p=sp.Popen(cmd,env=dict(os.environ,HOME=str(home)),stdout=log,stderr=sp.STDOUT,start_new_session=True)
  try:
   for _ in range(160):
    if p.poll()!=None:raise RuntimeError('server exited')
    try:
     if req('/v1/models',timeout=3)['data'][0]['status']['value']=='loaded':break
    except Exception:pass
    time.sleep(1)
   else:raise TimeoutError('load')
   model=req('/v1/models')['data'][0];assert model['meta']['n_ctx']==shape(mega)[0],model
   yield
  finally:
   if p.poll()==None:
    os.killpg(p.pid,signal.SIGTERM)
    try:p.wait(25)
    except sp.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
def corpus():
 return list(map(json.loads,gzip.open(D/'inputs/ink/work/work-qwen4.jsonl.gz')))

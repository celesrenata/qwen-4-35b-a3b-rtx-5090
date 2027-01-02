import json,os,hashlib,gzip,subprocess as sp,time,random
from pathlib import Path
from common21 import tok
from policy import parse,tiers
from serve.api.grammar import engine_key
sp.run(['sha256sum','--quiet','-c','inputs.sha256'],check=True)
assert os.fstat(8).st_size==34384262390
cases=json.load(open('manifest.json'))
by={c['name']:c for c in cases}
assert len(by)==128
args=json.load(open('args.json'))
for _ in range(90):
 free=int(sp.check_output(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits']))
 if free>=28268:break
 time.sleep(1)
else:raise RuntimeError('VRAM')
with open('output.jsonl','x') as out,open('engine.log','x') as log:
 p=sp.Popen(args,stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,text=True,pass_fds=(8,))
 def read():
  line=p.stdout.readline()
  if not line or line.startswith(('ERR','BWAIT','YIELDED')):raise RuntimeError((p.poll(),line))
  return line.strip()
 def attempt(c,mode,index):
  assert not Path('STOP').exists()
  raw=gzip.open(c['name']+'.gz','rt').read()
  assert hashlib.sha256(raw.encode()).hexdigest()==c['sha'] and raw.count(',')+1==c['n']
  key=c['grammar']
  if mode=='probe':key=engine_key(dict(kind='json_schema',think=False,schema=dict(type='object',properties={'probe':dict(type='string',enum=['FF56'])},required=['probe'],additionalProperties=False)))
  print('begin',index,c['name'],mode)
  request='GEN 1504'+key+' '+raw+'\n'
  start=time.monotonic()
  p.stdin.write(request);p.stdin.flush()
  ids=[]
  while True:
   line=read()
   if line.startswith('T '):
    if not ids:first=time.monotonic()-start
    ids.extend(map(int,line.split()[1:]))
   if line.startswith('DONE '):break
  engine=time.monotonic()-start
  assert int(line.split()[2])==c['n'] and ids
  valid,reliable,value=parse(tok,c,ids)
  elapsed=time.monotonic()-start
  print(json.dumps(dict(index=index,name=c['name'],mode=mode,ids=ids,done=line,engine=engine,elapsed=elapsed,first=first,valid=valid,reliable=reliable,value=value,grammar=key)),file=out,flush=True)
  print('end',index,c['name'],mode,len(ids),round(elapsed,3),valid,reliable)
  if mode=='probe':assert value=={'probe':'FF56'},value
  return reliable and line.split()[5]=='stop'
 try:
  info=''
  while True:
   line=read()
   if line.startswith('READY'):break
   info+=line+'\n'
  Path('engine.info').write_text(info)
  assert all(s in info for s in ('context=262144','batch_slots=16','kv=nvfp4','spec=8','spill_experts=0','kv_resident=40960'))
  assert 'decode/verify selection budget 4096 cells' in Path('engine.log').read_text()
  attempt(by['4-multi-56231-off'],'probe',0)
  jobs=[('fixed',n) for n in by]+[('adaptive',n.rsplit('-',1)[0]) for n in by if n.endswith('-off')]
  random.Random(562).shuffle(jobs)
  for i,(mode,n) in enumerate(jobs,1):
   if mode=='fixed':attempt(by[n],mode,i)
   else:
    for e in tiers(n.split('-')[1]):
     if attempt(by[n+'-'+e],mode,i):break
 finally:
  p.stdin.close()
  try:p.wait(timeout=25)
  except sp.TimeoutExpired:p.terminate();p.wait(timeout=10)
 assert p.returncode==0
print('PASS campaign')

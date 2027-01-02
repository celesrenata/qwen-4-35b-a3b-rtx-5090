import gzip,hashlib,json,os,subprocess as sp,time
from pathlib import Path
sp.run(['sha256sum','-c','inputs.sha256'],check=True)
assert os.fstat(8).st_size==34384262390
cases=json.load(open('manifest.json'))
import sys
label=sys.argv[1]
assert len(cases)==64
if label=="stock":cases=[r for r in cases if r["seed"]==55193 and r["k"] in (4,256) and r["effort"]=="off"]
args=json.load(open('args.json'))
if label!="stock":args[0]=Path("build.path").read_text().strip()+"/basalt"
os.environ["FF55_HALF"]="1" if label=="half" else "0"
Path(label+".args").write_text(json.dumps(args))
for _ in range(90):
 free=int(sp.check_output(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits']))
 if free>=28268:break
 time.sleep(1)
else:raise RuntimeError('free VRAM')
with open(label+'.jsonl','x') as out,open(label+'.log','x') as log:
 p=sp.Popen(args,stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,text=True,pass_fds=(8,))
 def read():
  line=p.stdout.readline()
  if not line or line.startswith(('ERR','BWAIT','YIELDED')):raise RuntimeError((p.poll(),line))
  return line.strip()
 try:
  info=''
  while True:
   line=read()
   if line.startswith('READY'):break
   info+=line+'\n'
  Path(label+'.info').write_text(info)
  assert all(s in info for s in ('context=262144','batch_slots=16','kv=nvfp4','spec=8','spill_experts=0')),info
  width=2048 if label=="half" else 4096
  assert f"decode/verify selection budget {width} cells (pack 2048), prompt 2048" in Path(label+".log").read_text()
  assert "kv_resident=40960" in info
  print(label,width,len(cases))
  for i,r in enumerate(cases):
   assert not Path('STOP').exists()
   raw=gzip.open(r['name']+'.gz','rt').read()
   assert hashlib.sha256(raw.encode()).hexdigest()==r['sha'] and raw.count(',')+1==r['n']
   print('begin',i+1,r['name'])
   t=time.monotonic()
   p.stdin.write('GEN 480 '+raw+'\n');p.stdin.flush()
   ids=[]
   while True:
    line=read()
    if line.startswith('T '):ids.extend(map(int,line.split()[1:]))
    if line.startswith('DONE '):break
   elapsed=time.monotonic()-t
   print('end',r['name'],round(elapsed,2),line[:155])
   print(json.dumps(dict(name=r['name'],ids=ids,done=line,elapsed=elapsed)),file=out,flush=True)
   assert int(line.split()[2])==r['n'] and ids
 finally:
  p.stdin.close()
  try:p.wait(timeout=20)
  except sp.TimeoutExpired:p.terminate();p.wait(timeout=10)
 assert p.returncode==0
print('PASS arm')

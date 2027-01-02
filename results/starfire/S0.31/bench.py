import json,os,sys,subprocess as sp,time,gzip,threading,hashlib
from pathlib import Path
clock=time.perf_counter
label,kind,phase=sys.argv[1:4]
W=Path('/tmp/sf31-celes')
assert os.fstat(8).st_size==34384262390
stock='/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt'
pack=W/'target.basalt'
if not pack.is_symlink():pack.symlink_to('/proc/self/fd/8')
bin=stock if kind=='stock' else str(W/'engine/bin/basalt')
args=[bin,'--serve','--model',str(pack),'--max-context','263168','--max-running','16','--slot-contexts','263168x16','--kv-resident',os.getenv('RESIDENT','35260'),'--kv-ram-pool-mib','49152','--kv','nvfp4','--spec','8','--drafter','dflash2','--greedy','--gpu','0','--vram-reserve-mib','128','--prefill',os.getenv('PF','8192'),'--indexer-fp8','--expert-profile','/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof','--expert-cache','10240','--prompt-cache','0','--short-read','0','--suffix-draft','0']
if phase=='profile':args+=['--profile','--decode-timing']
if phase=='timing':args+=['--decode-timing']
cases=json.load(gzip.open('ladder.gz'))
levels=[1,4,16,32,64,128,256]
def wave(c,k,r,limit,warm=False):
 assert not Path('STOP').exists()
 n=1024*k
 prompts=[]
 for i in range(c):
  j=(i+r)%3
  ids=cases[levels.index(k)*3+j].copy()
  assert len(ids)==n
  # Same task mix and slot identity across builds. Vary digits in the filler.
  ids[100:104]=[15+i//10,15+i%10,15+r%10,15+int(warm)]
  prompts.append('BGEN %d %d%s '%(i,limit,' more=1' if i<c-1 else '')+','.join(map(str,ids))+'\n')
 payload=''.join(prompts)
 digest=hashlib.sha256(payload.encode()).hexdigest()[:20]
 gen=[[] for i in range(c)]
 adm=[];end={};pre=[];first={};last={};events=[];beg=clock()
 print('begin',label,k,c,r,limit,flush=True)
 def send():
  p.stdin.write(payload);p.stdin.flush()
 th=threading.Thread(target=send,daemon=True);th.start()
 while len(end)<c:
  line=p.stdout.readline();now=clock()
  if not line or line.startswith(('ERR','BWAIT','YIELDED')):raise RuntimeError((line,p.poll(),len(adm),len(end)))
  f=line.split()
  if not f:continue
  if f[0]=='T':gen[len(adm)].extend(map(int,f[1:]))
  elif f[0]=='DONE':
   assert int(f[2])==n and int(f[8])==0 and int(f[14])==n,(line,n)
   pre.append(float(f[3]))
  elif f[0]=='BADM':
   assert int(f[1])==len(adm) and int(f[2]) in (1,2),line
   adm.append(len(gen[len(adm)]));start=now
  elif f[0]=='BT':
   assert len(adm)==c,('premature',line,len(adm))
   s=int(f[1]);vals=list(map(int,f[2:]))
   first.setdefault(s,now-start);last[s]=now-start
   events.append((s,round((now-start)*1000,3),len(vals)))
   gen[s].extend(vals)
  elif f[0]=='BDONE':
   s=int(f[1]);assert f[3] in ('length','stop') and len(gen[s])==int(f[2]),(line,len(gen[s]))
   end[s]=list(map(int,f[5:]))
 th.join(3)
 assert len(adm)==len(pre)==len(first)==len(last)==c and not th.is_alive()
 dt=max(last.values());total=sum(map(len,gen))-sum(adm)
 assert min(last.values())>=max(first.values()),(first,last)
 data=dict(label=label,c=c,k=k,r=r,limit=limit,warm=warm,prompt_hash=digest,ids=gen,admission_tokens=adm,pp=pre,wall=now-beg,sec=dt,count=total,tps=total/dt,first=first,last=last,events=events,done=end)
 print(json.dumps(data),file=out,flush=True)
 print('end',label,k,c,r,round(total/dt,2),total,round(now-beg,3),flush=True)
with open(label+'.jsonl','x') as out,open(label+'.log','x') as log:
 Path(label+'.args').write_text(json.dumps(args))
 p=sp.Popen(args,stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,text=True,pass_fds=(8,))
 try:
  launch=clock()
  Path(label+'.env').write_text(json.dumps({k:v for k,v in os.environ.items() if k.startswith(('SF31_','BASALT_QWEN4_'))}))
  info=''
  while True:
   l=p.stdout.readline()
   if not l or l.startswith('ERR'):raise RuntimeError((p.poll(),l))
   if l.startswith('INFO'):info+=l
   if l.startswith('READY'):break
  Path(label+'.load').write_text(str(clock()-launch))
  Path(label+'.info').write_text(info)
  assert all(x in info for x in ['batch_slots=16 ', 'expert_slots=10240 ','lookup=0','spill_experts=0','context=263168']),info
  cs=[1,4,8,16]
  if phase=='pilot':
   for r in [1,2]:
    for c in cs:wave(c,4,r,128)
  elif phase=='repeat':
   for _ in range(3):wave(16,1,0,192)
  elif phase=='pressure':
   for k,c in [(1,16),(4,8),(16,4),(32,8),(32,16),(32,16)]:wave(c,k,0,192)
  elif phase=='pair':
   for r in [0,1,2]:
    for c in list(reversed(cs)):wave(c,1,r,192)
  elif phase=='smoke':
   for c in cs:wave(c,1,0,48)
  elif phase in ('profile','timing'):
   for c in cs:wave(c,4,2,160)
  elif phase=='screen':
   wave(16,1,0,48,True)
   for r in range(3):
    for c in cs[::(-1 if r%2 else 1)]:wave(c,1,r,160)
  else:
   if phase!='cold':wave(16,1,0,64,True)
   order=[(k,c,r) for k in levels for c in cs for r in range(3 if c==1 else 1)]
   if phase in ('reverse','cold'):order.reverse()
   for k,c,r in order:
    if k>=int(os.getenv('LOW','1')) and k<=int(os.getenv('HIGH','256')) and c<=int(os.getenv('MAXC','16')) and c>=int(os.getenv('MINC','1')):wave(c,k,r,192)
 finally:
  p.stdin.close()
  try:p.wait(timeout=25)
  except sp.TimeoutExpired:p.terminate();p.wait(timeout=10)
 assert p.returncode==0,p.returncode
print(label,'COMPLETE')


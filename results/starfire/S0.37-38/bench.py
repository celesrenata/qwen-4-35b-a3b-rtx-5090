import json,os,sys,subprocess as sp,time,gzip,threading,hashlib
from pathlib import Path
clock=time.perf_counter
label,kind,phase=sys.argv[1:4]
W=Path('/tmp/sf37-celes')
assert os.fstat(8).st_size==34384262390
stock='/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt'
pack=W/'target.basalt'
if not pack.is_symlink():pack.symlink_to('/proc/self/fd/8')
bin=stock if kind=='stock' else '/tmp/sf32-celes/engine/bin/basalt' if kind=='s32' else os.getenv('ALT',str(W/'engine/bin/basalt'))
args=[bin,'--serve','--model',str(pack),'--max-context','263168','--max-running','16','--slot-contexts','263168x16','--kv-resident',os.getenv('RESIDENT','35260'),'--kv-ram-pool-mib','49152','--kv','nvfp4','--spec','8','--drafter','dflash2','--greedy','--gpu','0','--vram-reserve-mib','128','--prefill',os.getenv('PF','8192'),'--indexer-fp8','--expert-profile','/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof','--expert-cache','10240','--prompt-cache','0','--short-read','0','--suffix-draft','0']
if os.getenv('MATCHED'):
 slots=max(4,int(sys.argv[5])) if phase=='full' else 16
 args[args.index('--max-running')+1]=str(slots)
 args[args.index('--slot-contexts')+1]='263168x'+str(slots)
 if slots==16:args[args.index('--expert-cache')+1]=os.getenv('E16','9728')
if os.getenv('SHORT_CTX'):
 ctx=os.environ['SHORT_CTX']
 args[args.index('--max-context')+1]=ctx
 args[args.index('--slot-contexts')+1]=ctx+'x'+args[args.index('--max-running')+1]
if os.getenv('TUNE'):args+=['--exp',os.getenv('TUNE')]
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
  ids[100:104]=[15+i//10,15+i%10,15+r%10,15]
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
 data=dict(rep=rep,label=label,c=c,k=k,r=r,limit=limit,warm=warm,prompt_hash=digest,ids=gen,admission_tokens=adm,pp=pre,wall=now-beg,sec=dt,count=total,tps=total/dt,first=first,last=last,events=events,done=end)
 print(json.dumps(data),file=out,flush=True)
 print('end',label,k,c,r,round(total/dt,2),total,round(now-beg,3),flush=True)
with open(label+'.jsonl','x') as out,open(label+'.log','x') as log:
 Path(label+'.args').write_text(json.dumps(args))
 p=sp.Popen(args,stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,text=True,pass_fds=(8,))
 try:
  launch=clock()
  Path(label+'.env').write_text(json.dumps({k:v for k,v in os.environ.items() if k.startswith(('ALT','BASALT_EXP_','SF33_','SF34_','SF35_','SF32_','SF31_','BASALT_QWEN4_'))}))
  info=''
  while True:
   l=p.stdout.readline()
   if not l or l.startswith('ERR'):raise RuntimeError((p.poll(),l))
   if l.startswith('INFO'):info+=l
   if l.startswith('READY'):break
  Path(label+'.load').write_text(str(clock()-launch))
  Path(label+'.info').write_text(info)
  assert all(x in info for x in ['batch_slots='+args[args.index('--max-running')+1]+' ', 'expert_slots='+args[args.index('--expert-cache')+1]+' ','lookup=0','spill_experts=0','context='+args[args.index('--max-context')+1]]),info
  if os.getenv('MIN_FREE'):
   free=int(info.split('vram_free_mib=')[1].split()[0]);assert free>=int(os.environ['MIN_FREE']),free
  k,c=map(int,sys.argv[4:6])
  if phase=='stat':
   rep=0;wave(c,k,0,192)
  elif phase=='matrix':
   for c in (1,4):
    for rep in range(2):wave(c,1,rep,192,True)
    for k in ([1,16,64,128,256] if c==1 else [1,16,64,128]):
     for rep in range(2):wave(c,k,rep,192)
  elif phase=='quick':
   for rep,c in enumerate((1,4,8,16)):wave(c,1,0,192)
  elif phase=='cold':
   rep=0;wave(4,64,0,192)
  elif phase in ('profile','timing','screen','probe','check4'):
   cs=[1,4,8,16] if phase!='check4' else [4]
   for rep in range(5 if phase=='screen' else 8 if phase=='check4' else 3):
    for c in cs:
     wave(c,k,0 if phase!='screen' else [0,1,0,1,2][rep],192 if phase!='probe' else 128,rep<2)
  elif phase=='full':
   for rep in range(3):wave(c,1,rep%2,192,True)
   for k in map(int,os.getenv('LEVELS','1,4,16,32,64,128,256').split(',')):
    for rep in range(int(os.getenv('REPS','2'))):wave(c,k,0,192)
  else:
   for rep in range(int(os.getenv('REPS','5'))):wave(c,k,0,192,rep<2)
 finally:
  p.stdin.close()
  try:p.wait(timeout=25)
  except sp.TimeoutExpired:p.terminate();p.wait(timeout=10)
 assert p.returncode==0,p.returncode
print(label,'COMPLETE')

# Additional diagnostics after the last measured engine exits, outside timed waves.
if label=='matrixA2':
 sp.run([sys.executable,'-Bu','supplement.py'],pass_fds=(8,),check=True)

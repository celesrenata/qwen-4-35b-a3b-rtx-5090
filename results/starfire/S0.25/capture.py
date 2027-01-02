import subprocess as sp,os,json,sys,shutil,time
from pathlib import Path
W=Path(os.environ['W']);out=W/'captures';out.mkdir(exist_ok=True)
tmp=W/'current';tmp.mkdir(exist_ok=True)
pack=W/'target.basalt'
if not pack.is_symlink():pack.symlink_to('/proc/self/fd/8')
assert pack.stat().st_size==34384262390
os.environ.update(SF25_CAPTURE=str(tmp),BASALT_QWEN4_OWN_MIN_RING='1',BASALT_QWEN4_PROMPT_WHOLE='1')
args=[str(W/'engine/bin/basalt'),'--serve','--model',str(pack),'--max-context','4096','--kv','nvfp4','--spec','1','--greedy','--gpu','0','--prefill','2048','--indexer-fp8','--expert-profile','/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof','--expert-cache','10240','--prompt-cache','0','--max-running','1']
def readto(mark):
 ids=[]
 while True:
  l=p.stdout.readline()
  if not l or l.startswith('ERR'):raise RuntimeError((p.poll(),l))
  if l.startswith('T '):ids.append(int(l.split()[1]))
  elif l.startswith('INFO'):print(l[:350],flush=True)
  if l.startswith(mark):return ids
if __name__=='__main__':
 p=sp.Popen(args,stdin=sp.PIPE,stdout=sp.PIPE,pass_fds=(8,),text=True)
 try:
  readto('READY')
  for j,ids in enumerate(json.load(open('prompts.json'))):
   for f in tmp.glob('*.f32'):f.unlink()
   p.stdin.write('GEN 8 '+','.join(map(str,ids))+'\n');p.stdin.flush()
   tokens=readto('DONE')
   n=(tmp/'key23.f32').stat().st_size//2048
   assert n in (len(ids),len(ids)-1),(n,len(ids))
   anchor,*truth=(ids+tokens)[n:]
   print(j,n,len(ids),anchor,truth[:7],flush=True)
   assert len(truth)>=7 and len(list(tmp.glob('*.f32')))==20
   (tmp/'case.json').write_text(json.dumps([anchor,n,truth[:7]]))
   dest=out/str(j)
   if dest.exists():shutil.rmtree(dest)
   shutil.copytree(tmp,dest)
 finally:
  p.stdin.close();p.wait(timeout=30)

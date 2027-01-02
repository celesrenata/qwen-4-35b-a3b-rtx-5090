import capture as c
import json,os,subprocess as sp,time
from pathlib import Path
c.args.extend(["--short-read","0"])
prompts=json.load(open('prompts.json'))+json.load(open('short.json'))
native='/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt'
def gen(ids,n):
 c.p.stdin.write('GEN '+str(n)+' '+','.join(map(str,ids))+'\n')
 c.p.stdin.flush()
def start(args,extra=(),**env):
 c.p=sp.Popen(args,stdin=sp.PIPE,stdout=sp.PIPE,pass_fds=(8,*extra),text=True,env=dict(os.environ,**env))
 c.readto('READY')
def stop():
 c.p.stdin.close()
 c.p.wait(timeout=30)
 assert c.p.returncode==0
if __name__=='__main__':
 start([native]+c.args[1:],SF25_CAPTURE='')
 try:
  refs=[]
  for j,ids in enumerate(prompts):
   gen(ids,32);tokens=c.readto('DONE')
   if j<16:
    old=json.load(open(c.out/str(j)/'case.json'))
    assert old==[ids[-1],len(ids)-1,tokens[:7]],j
   refs.append(tokens)
   print(j,len(tokens))
  Path('oracle.json').write_text(json.dumps(refs))
 finally:stop()

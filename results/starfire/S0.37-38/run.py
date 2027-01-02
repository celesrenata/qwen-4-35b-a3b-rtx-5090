import json,os,subprocess as sp,sys,hashlib,re
from pathlib import Path
W=Path('/tmp/sf37-celes')
base=json.load(open("guard35.env"))
for key in ['SF35_FEASIBLE','BASALT_EXP_DRAFT_COST']:base.pop(key)
def run(name,phase,over=False,k=1,c=4,ref=None):
 env=os.environ.copy()
 env.update(base)
 env.update(PF='4096',MIN_FREE="1150",SF33_SLIM='1',SF33_DIRECT='1',ALT=str(W/('instrumented' if phase=='stat' else 'plain')))
 if phase=='stat':env['BASALT_QWEN4_BASIN_STATS']='1'
 if over:env['TUNE']='sf38_overlap=1'
 prefix=[]
 if name.startswith('trace'):
  prefix=[(W/'nsys.path').read_text().strip(),'profile','--sample=none','--cpuctxsw=none','--trace=cuda','--cuda-graph-trace=node','--output='+str(W/name)]
 sp.run(prefix+[sys.executable,'-u','bench.py',name,'slim',phase,str(k),str(c)],env=env,pass_fds=(8,),check=True)
 log=Path(name+'.log').read_text()
 if over:assert 'sf38: recording KV fork' in log,name
 assert 'overflow=1' not in log and 'overflowed its slot' not in log
 def seq(a):
  rows=[json.loads(l) for l in open(a+'.jsonl')]
  assert rows and all(len(r['ids'])==r['c'] and r['count']==sum(map(len,r['ids']))-sum(r['admission_tokens'])>0 for r in rows)
  return [(r['prompt_hash'],r['ids']) for r in rows]
 out=seq(name)
 if ref:assert out==seq(ref),name
 Path(name+'.ok').write_text(str(sum(len(ids) for _,ids in out)))
sp.run(['sha256sum','-c','binaries.txt'],cwd=W,check=True)
with open('parity.log','w') as f:sp.run([W/'obj/kv_stream_parity'],stdout=f,stderr=sp.STDOUT,check=True)
for k,c in [(1,4),(16,4),(64,4),(128,4),(256,1)]:run(f'p{k}x{c}','stat',False,k,c)
run('quickA','quick')
run('quickB','quick',True,ref='quickA')
for phase in ['cold','matrix']:
 for tag in ['A1','B1','B2','A2']:run(phase+tag,phase,tag[0]=='B',ref=phase+'A1')
for label in ['traceA','traceB']:
 run(label,'cold',label=='traceB',ref='coldA1')
print("COMPLETE")

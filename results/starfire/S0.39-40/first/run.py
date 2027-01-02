import os,sys,json,hashlib,subprocess as sp,re,shutil
from pathlib import Path
W=Path('/tmp/sf39-celes')
base=json.load(open('guard35.env'))
for k in ('SF35_FEASIBLE','BASALT_EXP_DRAFT_COST'):base.pop(k)
base.update(SF33_DIRECT='1',SF33_SLIM='1',PF='4096',RESIDENT='40960')
sp.run(['sha256sum','-c','binaries.txt'],check=True,cwd=W)
gold={}
def run(n,mode,phase,k=1,c=4):
 env=dict(os.environ,**base,ALT=str(W/mode),MIN_FREE='1024')
 if phase=='stat':env.pop('SF31_WARM',None);env.update(MATCHED='1',BASALT_QWEN4_BASIN_STATS='1')
 cmd=[sys.executable,'-Bu','bench.py',n,'slim',phase,str(k),str(c)]
 assert not list(Path('.').glob('s*-l*.pages'))
 sp.run(cmd,env=env,pass_fds=(8,),check=True)
 log=Path(n+'.log').read_text()
 assert 'overflow=1' not in log and 'overflowed its slot' not in log
 info=Path(n+'.info').read_text()
 assert 'kv_resident=40960 ' in info and 'expert_slots=10240 ' in info
 rows=list(map(json.loads,open(n+'.jsonl')))
 assert rows and all(x['count']==sum(map(len,x['ids']))-sum(x['admission_tokens'])>0 for x in rows)
 for r in rows:
  assert gold.setdefault(r['prompt_hash'],r['ids'])==r['ids'],(n,r['k'],r['c'],r['rep'])
 if phase=='stat':
  print('snapshot',n,log.count('sf37trim:'),flush=True)
 if mode=='trace':
  p=Path(n);p.mkdir()
  for f in Path('.').glob('s*-l*.pages'):f.rename(p/f.name)
  print('maps',n,len(list(p.glob('*.pages'))))
 Path(n+'.ok').write_text(str(sum(r['c'] for r in rows)))
for mode in ('clock','recent','freq'):
 with open(mode+'.parity','w') as f:sp.run([W/(mode+'.test')],check=True,stdout=f,stderr=sp.STDOUT)
 print(mode,'GPU parity passed')
for k,c in [(64,4),(128,4),(256,1),(16,4)]:
 run(f'trace{k}','trace','stat',k,c)
for mode in ('clock','recent','freq'):
 run('quick'+mode,mode,'quick')
for k,c in [(64,4),(128,4),(256,1)]:
 for mode in ('clock','recent','freq'):
  run(mode+str(k),mode,'stat',k,c)
for prefix,kind in [('c','cold'),('m','matrix')]:
 for i,mode in enumerate(['clock','recent','recent','clock','clock','freq','freq','clock']):
  run(prefix+str(i)+mode,mode,kind)
print('FINAL SUCCESS')

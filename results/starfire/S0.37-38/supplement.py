import sys,json,subprocess as sp,os
from pathlib import Path
W=Path('/tmp/sf37-celes')
sp.run(['sha256sum','-c',str(Path('trim.txt').resolve())],cwd=W,check=True)
def sig(n):
 return [(r['prompt_hash'],r['ids']) for r in map(json.loads,open(n+'.jsonl'))]
for k,c in [(256,1),(1,4),(16,4),(64,4),(128,4)]:
 name=f't{k}x{c}'
 env=dict(os.environ,ALT=str(W/'trim'),BASALT_QWEN4_BASIN_STATS='1')
 sp.run([sys.executable,'-Bu','initial-bench.py',name,'slim','stat',str(k),str(c)],env=env,pass_fds=(8,),check=True)
 assert sig(name)==sig('p'+name[1:])
 Path(name+'.ok').write_text(str(c))
 print('trim snapshots',name,Path(name+'.log').read_text().count('sf37trim:'))

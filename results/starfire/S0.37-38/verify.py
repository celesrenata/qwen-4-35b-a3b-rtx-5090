from pathlib import Path
import json,hashlib
def read(n):
 a=list(map(json.loads,open(n+'.jsonl')))
 assert sum(r['c'] for r in a)==int(Path(n+'.ok').read_text())
 for r in a:
  assert len(r['ids'])==r['c'] and r['count']==sum(map(len,r['ids']))-sum(r['admission_tokens'])==sum(z[2] for z in r['events'])
  sig=json.dumps(r['ids'])
  assert pool.setdefault(r['prompt_hash'],sig)==sig,n
 return sum(r['c'] for r in a)
pool={}
files=sorted(x.stem for x in Path('.').glob('*.ok'))
assert len(files)==22
print(len(files),'runs',sum(map(read,files)),'sequences',len(pool),'prompt batches')

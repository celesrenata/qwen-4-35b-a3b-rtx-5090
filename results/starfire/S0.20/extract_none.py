import json,gzip,glob,hashlib
from pathlib import Path
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
for s,l,h in [('a','work-qwen4','chimera/work-effort-none'),('b','chimera/heldout-b/work','chimera/heldout-b/work-high')]:
 if s=='b':continue
 def bodies(path,eff):
  f=Path('/root/integ/ink/work/'+path+'.jsonl.gz')
  print(json.dumps(dict(file=path,sha=hashlib.sha256(f.read_bytes()).hexdigest())))
  result={}
  for r in map(json.loads,gzip.open(f)):
   if r['test']!='toolcall':continue
   b=r['body']
   assert b.pop('reasoning_effort')==eff
   result[r['id']]=digest(b)
  return result
 a=bodies(l,'low');assert len(a)==145 and a==bodies(h,'none')
 print(json.dumps(dict(seed=s,hashes=a)))
 for arm in (['none'] if s=='a' else []):
  f,=glob.glob('/var/lib/foxfire/release/runs/corpus6-*-cx-'+('eff' if s=='a' else 'hob')+'-r0mkv-'+arm+'-c6/L6-full/responses.jsonl')
  for r in map(json.loads,open(f)):
   if r['test']=='toolcall':
    assert r['http_status']==200 and not r.get('error')
    print(json.dumps(dict(seed=s,arm=arm,**{k:r[k] for k in ['id','usage','finish_reason','tool_calls']})))

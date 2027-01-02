import gzip,json,hashlib,glob
for seed,work,job in [('a','work-qwen4','*eff-r0mkv-high-c6'),('b','chimera/heldout-b/work','*hob-r0mkv-high-c6')]:
 f='/root/integ/ink/work/'+work+'.jsonl.gz'
 if seed=='b':assert hashlib.sha256(open(f,'rb').read()).hexdigest()==json.load(open('/root/integ/ink/work/chimera/heldout-b/manifest.json'))['files']['work.jsonl.gz']
 for l in gzip.open(f):
  r=json.loads(l)
  if r['test']=='toolcall':print(json.dumps([seed,r['id'],r['body']]))

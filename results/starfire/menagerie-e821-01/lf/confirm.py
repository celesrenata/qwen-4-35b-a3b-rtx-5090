from review import *
from pathlib import Path
j=Path(Path('job.id').read_text().strip())
for h in ['short','long']:
 a,b=j/(h+'-fp32'),j/(h+'-fixed')
 for x in ['raw.jsonl','observations.json','replay.json']:
  assert (a/x).read_bytes()==(b/x).read_bytes(),(h,x)
 print(h,'generated ID streams including warmup, observation counts and patch replay identical')
for f in ['before.json','after.json']:
 a=json.load(open(f));assert a['smoke'] and a['ready']['ready']
 if f=='before.json':before=a
 else:assert all(a[k]==before[k] for k in ['engine','argv_sha256','context','model'])
print('FOXFIRE restoration and both smoke checks passed')

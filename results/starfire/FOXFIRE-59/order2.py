from serve.models.qwen4 import Qwen4Template
import gzip,json,hashlib,itertools
b=json.load(gzip.open('4-16-1.gz'))
for run,p in [('resume','')]:
 t=next(t for t in map(json.loads,open(p+'trace.jsonl')) if '-high-' in t['mode'] and t['ledger']=='4-16-1')
 for perm in itertools.permutations(b['tools']):
  s=Qwen4Template().render(b['messages'],tools=list(perm),reasoning_effort='high')
  if hashlib.sha256(s.encode()).hexdigest()==t['key']:
   print(run,[t['function']['name'] for t in perm])
   break
 else:raise AssertionError(run)

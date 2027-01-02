from common21 import *
from evidence import focus,needle
import hashlib
seen={hashlib.sha256(json.dumps(b['messages'],sort_keys=True,ensure_ascii=False).encode()).hexdigest() for s,i,b in map(json.loads,gzip.open('../S0.19/inputs.gz'))}
cost={r[0]:list(map(int,r[1:5])) for r in map(str.split,open('cost.txt'))}
assert len(cost)==155
for tag in 'CD':
 a=list(map(json.loads,gzip.open(tag+'-inputs.gz')))
 assert len(a)==len({r['id'] for r in a})==155
 for x in a:
  b=x['body'];d=hashlib.sha256(json.dumps(b['messages'],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
  assert d==x['messages_sha256'] and d not in seen
  seen.add(d)
  assert len(encode(b))==x['tokens']
  if tag=='C':
   g=focus(b) if 'tools' in b else needle(b)
   assert [x['tokens'],len(encode(g))]==cost[x['id']][:2]
 print(tag,'155 saved prompt lengths and message hashes OK',flush=True)

import json,gzip,hashlib,re,collections,types
from iq.tests import toolcall,needle
from evidence import needle as enrich
from evidence import focus as ground
def rows(f):return list(map(json.loads,gzip.open(f)))
a=rows('C-inputs.gz');t=rows('C-truth.gz')
assert len(a)==len(t)==len(set(x['id'] for x in a))==155
counts=collections.Counter()
for x,y in zip(a,t):
 assert x['id']==y['id']
 b=x['body'];m=b['messages']
 assert hashlib.sha256(json.dumps(m,sort_keys=True,ensure_ascii=False).encode()).hexdigest()==x['messages_sha256']
 c=types.SimpleNamespace(case_id=x['id'],truth=y['truth'],meta={'variant':y['variant']})
 mod=toolcall if 'tools' in b else needle
 items=mod.score(c,mod.oracle(c))['items']
 assert len(items)==(1 if mod==toolcall else 3) and all(z['score']==1 for z in items)
 if mod==toolcall:
  g=ground(b);q=m[-1]['content'];v=g['messages'][-1]['content']
  counts['tool_changed']+=g!=b
  counts['tool_all_literals']+=all((str(z).lower() if type(z)==bool else str(z)) in v for z in c.truth['args'].values())
  hint=v.removesuffix(q)
  counts['tool_wrong_project']+=any(re.search(r'(?<![\w-])'+p+r'(?![\w-])',hint) for p in re.findall(r'\bproject ([\w-]+)',hint) if p not in q)
 else:
  g=enrich(b);v=g['messages'][0]['content']
  excerpt=v[len(m[0]['content'].rpartition('\n\n')[0]):]
  counts['needle_changed']+=g!=b
  counts['needle_hits']+=sum(n['code'] in excerpt for n in c.truth['needles'])
  counts['needle_decoys']+=sum(n['distractor_code'] in excerpt for n in c.truth['needles'])
print('155 oracle tasks passed',counts)

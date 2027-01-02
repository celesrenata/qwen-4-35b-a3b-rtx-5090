from common21 import *
from iq.tests import toolcall,needle
from iq.corpus import Corpus
from functools import lru_cache
import hashlib,random
class Counter:
 approx=False
 @lru_cache(maxsize=8192)
 def count(self,text):return len(tok.encode(text,parse_special=False))
def digest(m):return hashlib.sha256(json.dumps(m,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
seed=638517
seen={digest(b['messages']) for s,i,b in map(json.loads,gzip.open('../S0.19/inputs.gz'))}
assert len(seen)==290
seen.update(x["messages_sha256"] for x in map(json.loads,gzip.open("C-inputs.gz")))
counter=Counter()
print('verified corpus files',Corpus().verify(),flush=True)
cases=[]
for mod,counts,opts in [(toolcall,[125,20],dict(variant='v3')),(needle,[6,4],dict(needles_per_prompt=3))]:
 for ctx,n in zip([32768,131072],counts):
  for c in mod.build(ctx,seed,n,counter,**opts):
   m=digest(c.messages);assert m not in seen;seen.add(m)
   b=dict(messages=c.messages,temperature=0,seed=seed,max_tokens=12288,stream=False,reasoning_effort='low')
   if mod==toolcall:b['tools']=c.meta['tools']
   assert all(z['score']==1 for z in mod.score(c,mod.oracle(c))['items'])
   length=len(encode(json.loads(json.dumps(b,sort_keys=True))));assert length+12288+8<=262144
   cases.append((c,b,length,m))
  print(mod.__name__,ctx,len(cases),flush=True)
random.Random(seed).shuffle(cases)
assert len(cases)==len(set(c.case_id for c,*_ in cases))==155
with gzip.GzipFile('D-inputs.gz','wb',mtime=0) as x,gzip.GzipFile('D-truth.gz','wb',mtime=0) as y:
 for c,b,length,m in cases:
  printrow=lambda f,r:f.write((json.dumps(r,sort_keys=True)+'\n').encode())
  printrow(x,dict(id=c.case_id,body=b,tokens=length,messages_sha256=m))
  printrow(y,dict(id=c.case_id,truth=c.truth,variant=c.meta.get('variant')))

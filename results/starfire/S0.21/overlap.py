from common21 import *
from router import suspicious
from ground import ground
from collections import Counter
from os.path import commonprefix
rows={r['id']:r for r in map(json.loads,open('../S0.19/archived.jsonl')) if r['arm']=='low'}
rows.update({r['id']:r for r in map(json.loads,open('../../release/raw/corpus_c6/responses.jsonl')) if r['test']=='toolcall'})
n=Counter()
for s,i,b in map(json.loads,gzip.open('../S0.19/inputs.gz')):
 if not suspicious(b,rows[i]):continue
 a=encode(b);h=encode(dict(b,reasoning_effort='high'));g=encode(ground(b))
 assert len(a)==rows[i]['usage']['prompt_tokens'],(i,len(a),rows[i]['usage'])
 diff=[j for j,(x,y) in enumerate(zip(a,h)) if x!=y]
 assert len(a)==len(h) and diff==[9],(i,diff[:5])
 k=len(commonprefix([a,g]))
 print(s,i,len(a),9,len(g),k,len(g)-k,flush=True);n[s]+=1
assert n=={'a':28,'b':32}

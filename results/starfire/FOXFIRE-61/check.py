from candidate.serve.recall import augment
import sys,json,gzip
sys.path.insert(0,'../../../tools/leviathan')
import lv05_ctxprobe as p
assert augment([], 'focused')==[]
for mode in ['focused','context','compact']:
 n=hit=0
 for i in range(100):
  s,slots=p.build(550,75000+i,32768,5)
  z=augment([dict(role='user',content=s)],mode)[0]['content'][len(s)-len(s.splitlines()[-1])-20:]
  n+=len(slots);hit+=sum(t['code'] in z for t in slots)
 print(mode,n,hit)
v=[x for x in map(json.loads,gzip.open('inputs/ink/work/work-qwen4.jsonl.gz')) if x['test']=='needle']
for x in v[:2]:
 m=x['body']['messages'];z=augment(m,'focused');print(x['id'],len(z[0]['content'])-len(m[0]['content']))

import re,subprocess,json,statistics as st,sys
from pathlib import Path
rows=[json.loads(line) for f in ['C.jsonl','D.jsonl'] if Path(f).exists() for line in open(f)]
lines=subprocess.check_output(['journalctl','-u','foxfire-qwen4','-b','--since','@'+str(int(rows[0]['start'])),'-o','cat','--no-pager'],text=True)
done=[l for l in lines.splitlines() if ' done ' in l and 'pp=' in l][:len(rows)]
assert len(done)==len(rows)
for r,l in zip(rows,done):
 p,c,t=map(int,re.search(r'pp=(\d+)/(\d+)c .*?tg=(\d+)',l).groups())
 u=r['usage']
 assert (p,c,t)==(u['prompt_tokens'],u['prompt_tokens_details']['cached_tokens'],u['completion_tokens']),(r['id'],p,c,t,u)
 r['ctx']='long' if p>=65536 else 'short'
 m=re.search(r'tg=\d+ ([.\d]+)t/s acc=(\d+)% dl=([.\d]+)',l)
 r['stats']=list(map(float,m.groups())) if m else None
print('matched',len(rows),'with draft data',sum(bool(r['stats']) for r in rows))
for ctx in ['short','long','all']:
 for arm in ['low','focus']:
  s=[r['stats'] for r in rows if r['stats'] and r['arm']==arm and ctx in ('all',r['ctx'])]
  if s:print(ctx,arm,len(s),'median rate, acceptance %, tokens/window',*[round(st.median(v),3) for v in zip(*s)])
if len(rows)==620:
 with open('draft.jsonl','w') as f:
  for n,r in enumerate(rows):print(json.dumps([n,r['id'],r['arm'],r['stats']]),file=f)

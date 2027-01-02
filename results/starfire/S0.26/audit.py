import json,re,statistics,subprocess as sp
from pathlib import Path
t0=int(float(open('candidate0.monitor').readline().split()[0]))
log=sp.check_output(['journalctl','-u','sf26-http','--since','@'+str(t0),'-o','cat','--no-pager'],text=True)
lines=[l for l in log.splitlines() if ' done ' in l and 'pp=' in l]
Path('server.txt').write_text('\n'.join(lines)+'\n')
it=iter(lines)
for name in ["candidate0"]:
 m=[list(map(float,l.split())) for l in open(name+'.monitor')]
 rows=list(map(json.loads,open(name+'.jsonl')))
 hits=p=c=late=completed=initial=0
 drain=[]
 for x in rows:
  line=next(it)
  ma=re.search(r's(\d+) done +pp=(\d+)/(\d+)c .*?tg=(\d+).*?end=(\w+)',line)
  slot,pp,cache,tg=map(int,ma.groups()[:4])
  if x['late']:
   late+=1
   completed+=int(ma[5]!='cancelled')
   drain.append(x['cost']-x['cap'])
  else:
   u=x['usage']
   assert (pp,cache,tg)==(u['prompt_tokens'],u['prompt_tokens_details']['cached_tokens'],u['completion_tokens']),line
   assert ma[5]!='cancelled'
  if x['arm']=='focus':
   p+=pp;c+=cache;hits+=int(cache>0)
  else:initial+=cache
 print(name,len(rows),"initial cached",initial,"hits",hits,'reuse',round(c/p,6),'late',late,'late but finished',completed,'max overshoot',round(max(drain,default=0),4),'min free FB/BAR',min(v[1] for v in m),min(v[2] for v in m),'max queue',max(v[4] for v in m))
assert next(it,None)==None

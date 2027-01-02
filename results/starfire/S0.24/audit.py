import json,subprocess as sp,re,sys,collections,statistics as st
from pathlib import Path
def fetch(mode):
 rows=list(map(json.loads,open(mode+'.jsonl')))
 service='foxfire-qwen4' if mode=='control' else 'sf24-exact'
 j=sp.check_output(['journalctl','-b','-u',service,'--since','@'+str(int(rows[0]['start'])),'-o','cat','--no-pager'],text=True)
 done=[l for l in j.splitlines() if ' done ' in l and 'pp=' in l][:len(rows)]
 assert len(rows)==len(done)
 for r,l in zip(rows,done):
  slot,p,c,t=map(int,re.search(r's(\d+) done +pp=(\d+)/(\d+)c .*?tg=(\d+)',l).groups())
  u=r['usage']
  assert (p,c,t)==(u['prompt_tokens'],u['prompt_tokens_details']['cached_tokens'],u['completion_tokens']),(r['id'],l)
  r.update(slot=slot,pp=p,cache=c,dt=r['end']-r['start'])
 return rows
if __name__=='__main__':
 for name in sys.argv[1:]:
  rows=fetch(name)
  for x,y in zip(rows[:16:2],rows[1:16:2]):
   assert x['id']==y['id']
   print(name,x['id'],x['pin'],x['slot'],y['slot'],x['cache'],y['cache'],x['pp'],round(y['dt'],3))
  print('total',len(rows))

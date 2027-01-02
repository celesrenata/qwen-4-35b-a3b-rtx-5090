import re,json,sys,statistics as st
from pathlib import Path
def read(name):
 rows=list(map(json.loads,open(name+'.jsonl')))
 log=Path(name+'.log').read_text()
 matches=re.findall(r'prompt (\d+) tokens = (\d+) reused \+ (\d+) read in ([\d.]+) ms .*?(\d+) generated in ([\d.]+) ms .*?drafts accepted (\d+) of (\d+)',log)
 assert len(rows)==len(matches),(name,len(rows),len(matches))
 info=Path(name+'.info').read_text()
 assert all(k in info for k in ['spill_experts=0 ','expert_slots=10240 ','lookup=0','context=263168'])
 for x,m in zip(rows,matches):
  pp,cache,r,ppms,n,ms,a,d=map(float,m)
  assert cache==0 and pp==x['prompt']==r and n==len(x['ids']) and a<=d and ms>0,(x['j'],m)
  x.update(ms=ms,ppms=ppms,keep=a,offered=d,n=n)
 out=[x for x in rows if x['r']>=0]
 for rep in set(x['r'] for x in out):
  assert sorted(x['j'] for x in out if x['r']==rep)==list(range(21))
 return out
def stats(rows):
 s=lambda k:sum(x[k] for x in rows)
 return [round(s('n')*1000/s('ms'),2),round(s('n')/s('dt'),3),round(100*s('keep')/max(s('offered'),1),2),round(s('prompt')*1000/s('ppms'),1),int(s('n'))]
if __name__=='__main__':
 ref={x['j']:x['ids'] for x in read(sys.argv[1])}
 for name in sys.argv[1:]:
  rows=read(name)
  print(name,'decode request accept% prefill n')
  for k in range(7):
   subset=[x for x in rows if x['j']//3==k]
   diffs=[(x['j'],x['r'],next((i for i,(a,b) in enumerate(zip(x['ids'],ref[x['j']])) if a!=b),-1)) for x in subset if x['ids']!=ref[x['j']]]
   print(subset[0]['prompt'],*stats(subset),'mismatches',diffs)
  print('total',*stats(rows))
  for k in range(3):print('workload',k,*stats([x for x in rows if x['j']%3==k]))


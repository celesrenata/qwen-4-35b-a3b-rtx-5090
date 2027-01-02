from pathlib import Path
import json,statistics as st,re,sys,collections
def read(name):
 rows=list(map(json.loads,open(name+'.jsonl')))
 l=Path(name+'.log').read_text()
 matches=re.findall(r'prompt (\d+) tokens = (\d+) reused .*?(\d+) generated in ([\d.]+) ms .*?drafts accepted (\d+) of (\d+)',l)
 assert len(rows)==len(matches),(name,len(rows),len(matches))
 assert '100%' in l and 'expert_slots=10240 ' in Path(name+'.info').read_text()
 for x,m in zip(rows,matches):
  pp,cache,n,ms,a,d=map(float,m)
  assert cache==0 and n==len(x['ids']) and a<=d and ms>0,(name,x['j'],m)
  x.update(ms=ms,keep=a,offered=d,n=n)
 out=[x for x in rows if x['r']>=0]
 for rep in set(x['r'] for x in out):
  assert sorted(x['j'] for x in out if x['r']==rep)==list(range(28))
 return out
ref={x['j']:x['ids'] for x in read('oracle')}
def summarize(name,rows):
 def s(k):return sum(x[k] for x in rows)
 diffs=[(x['j'],next((k for k,(a,b) in enumerate(zip(x['ids'],ref[x['j']])) if a!=b),-1)) for x in rows if x['ids']!=ref[x['j']]]
 n=s('n')
 print(name,len(rows),'tokens',int(n),'decode',round(n*1000/s('ms'),2),'e2e',round(n/s('dt'),2),'accepted',int(s('keep')),int(s('offered')),round(s('keep')/max(1,s('offered')),4),'mismatch',len(diffs),sorted(set(diffs))[:8])
for name in (sys.argv[1:] if __name__=="__main__" else []):
 data=read(name)
 summarize(name,data)
 summarize('pattern/code',[x for x in data if x['j']<16])
 summarize('varied',[x for x in data if x['j']>=16])

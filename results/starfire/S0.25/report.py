import json,sys,types,gzip,statistics,collections
from pathlib import Path
sys.path.insert(0,str(Path('../../../../inkling-2-mini-rtx-5090/tools/inkling2-quality').resolve()))
from iq.tests import toolcall,needle
truth={(tag,x['id']):types.SimpleNamespace(case_id=x['id'],truth=x['truth'],meta={'variant':x['variant']}) for tag in 'CD' for x in map(json.loads,gzip.open('../S0.21/'+tag+'-truth.gz'))}
def score(r):
 c=truth[r['tag'],r['id']]
 v=(toolcall.score(c,r) if 'toolcall' in r['id'] else needle.score(c,r['content'] or ''))['items']
 return int(all(z['score']==1 for z in v))
def load(name):
 rows={}
 for row in map(json.loads,open(name+'.jsonl')):
  k=row['tag'],row['id']
  v=rows.setdefault(k,{})
  assert row['arm'] not in v
  v[row['arm']]=row
 assert len(rows)==64
 out={}
 for j,(k,v) in enumerate(rows.items()):
  cap=3+2*((j+int(name[-1]))%2)
  a=v['low']; b=v.get('focus')
  assert not b or b['cap']==cap
  ok=b and not b['late']
  u=b['usage'] if ok else {}
  out[k]=dict(k=k,cap=cap,low=score(a),final=score(b) if ok else score(a),used=int(bool(b)),late=int(bool(b and b['late'])),cold=a['cost'],extra=b['cost'] if b else 0,cache=u.get('prompt_tokens_details',{}).get('cached_tokens',0),prompt=u.get('prompt_tokens',0),initial=a['usage']['prompt_tokens_details']['cached_tokens'])
 return out
def report(name,data):
 v=list(data.values())
 def s(k):return sum(x[k] for x in v)
 print(name,'low/final',s('low'),s('final'),'wins/losses',sum(x['final']>x['low'] for x in v),sum(x['final']<x['low'] for x in v),'used/late',s('used'),s('late'),'cold+extra',round(s('cold'),2),round(s('extra'),2),'valid/h',round(s('final')*3600/(s('cold')+s('extra')),1),'initial cache',s('initial'),'hits',sum(x['cache']>0 for x in v),'reuse',round(s('cache')/max(1,s('prompt')),5),'max extra',round(max(x['extra'] for x in v),3))
def paired(a,b):
 assert a.keys()==b.keys()
 for metric in ('low','final'):
  print(metric,'second better/worse',sum(b[k][metric]>x[metric] for k,x in a.items()),sum(b[k][metric]<x[metric] for k,x in a.items()))
c=load('control0')
report('control',c)
if len(sys.argv)<2:
 a,b=map(load,['candidate0','candidate1'])
 report('candidate0',a);report('candidate1',b)
 paired(c,a)
 assert list(c)==list(a)==list(b)
 d,e=[{k:(a[k] if a[k]['cap']==cap else b[k]) for k in a} for cap in [3,5]]
 report('3s',d);report('5s',e);paired(d,e)
 Path('paired.json').write_text(json.dumps([list(x.values()) for x in (c,d,e)],indent=1))


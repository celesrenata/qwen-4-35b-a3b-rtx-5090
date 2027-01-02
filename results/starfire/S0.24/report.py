from audit import *
import sys,gzip,types,math
sys.path[:0]=['../S0.22-replay','../S0.20',str(Path('../../../../inkling-2-mini-rtx-5090/tools/inkling2-quality').resolve())]
from policy import flag
from iq.tests import toolcall,needle
def score(c,r):
 v=(toolcall.score(c,r) if 'toolcall' in r['id'] else needle.score(c,r['content'] or ''))['items']
 return int(all(z['score']==1 for z in v))
def metrics(tag,rows):
 truth={x['id']:types.SimpleNamespace(case_id=x['id'],truth=x['truth'],meta={'variant':x['variant']}) for x in map(json.loads,gzip.open('../S0.21/'+tag+'-truth.gz'))}
 prev={x['id']:x for x in map(json.loads,open('../S023-paired/'+tag+'.jsonl')) if x['arm']=='low'}
 pairs=[]
 data=iter(rows)
 for x in map(json.loads,gzip.open('../S0.21/'+tag+'-inputs.gz')):
  i=x['id'];a=next(data)
  assert a['id']==i and a['arm']=='low' and a['pp']==x['tokens']
  use=flag(x['body'],a) in ('original','overflow','multiple')
  b=next(data) if use else a
  assert b['id']==i and (not use or b['arm']=='focus')
  c=truth[i]
  p=prev[i]
  pairs.append(dict(tag=tag,i=i,tool='toolcall' in i,low=score(c,a),final=score(c,b),old=score(c,p),used=use,cold=a['dt'],extra=b['dt'] if use else 0,cache=b['cache'] if use else 0,prompt=b['pp'] if use else 0,gen=b['usage']['completion_tokens'] if use else 0,initial_cache=a['cache'],same_slot=use and a['slot']==b['slot']))
 assert next(data,None) is None and len(pairs)==155
 return pairs
def summary(pairs):
 def total(k):return sum(r[k] for r in pairs)
 w=sum(r['final']>r['low'] for r in pairs);l=sum(r['final']<r['low'] for r in pairs)
 p=min(1,2*sum(math.comb(w+l,i) for i in range(min(w,l)+1))/2**(w+l))
 print('n',len(pairs),'previous',total('old'),'low',total('low'),'final',total('final'),'wins/losses',w,l,'p',p)
 print('used',total('used'),'hits',sum(r['cache']>0 for r in pairs),'same slot',total('same_slot'),'cache',total('cache'),'prompt',total('prompt'),'initial cache',total('initial_cache'),'gen',total('gen'))
 print('seconds low,extra',round(total('cold'),3),round(total('extra'),3),'valid/h',round(total('low')*3600/total('cold'),1),round(total('final')*3600/(total('cold')+total('extra')),1))
 print('tools',sum(r['tool'] for r in pairs),sum(r['low'] for r in pairs if r['tool']),sum(r['final'] for r in pairs if r['tool']))
 print('vs previous baseline gains/losses',sum(r['low']>r['old'] for r in pairs),sum(r['low']<r['old'] for r in pairs))
if __name__=='__main__':
 rows=(list(map(json.loads,open('verified.jsonl'))) if Path('verified.jsonl').exists() else fetch('candidate'))[16:];allrows=[]
 for t in sys.argv[1]:
  pairs=metrics(t,[x for x in rows if x['tag']==t])
  print(t);summary(pairs);allrows+=pairs
 if len(sys.argv[1])==2:
  print('combined');summary(allrows)
  Path('pairs.json').write_text(json.dumps(allrows,indent=1))

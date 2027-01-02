import gzip,json,sys,types,math,statistics as st,collections
from pathlib import Path
sys.path.insert(0,str(Path('../../../../inkling-2-mini-rtx-5090/tools/inkling2-quality').resolve()))
from iq.tests import toolcall,needle

def load(tag):
 rows=list(map(json.loads,open(tag+'.jsonl')))
 assert len(rows)==310 or (tag=='C' and '--partial' in sys.argv)
 truth={x['id']:x for x in map(json.loads,gzip.open('../S0.21/'+tag+'-truth.gz'))}
 assert len(truth)==155
 seen=set()
 for r in rows:
  i=r['id'];y=truth[i];k=i,r['arm']
  assert k not in seen and r['arm'] in ('low','focus')
  seen.add(k)
  c=types.SimpleNamespace(case_id=i,truth=y['truth'],meta={'variant':y['variant']})
  mod=toolcall if r['kind']=='tool' else needle
  v=mod.score(c,r if mod==toolcall else r['content'] or '')['items']
  assert len(v)==(1 if mod==toolcall else 3)
  r['correct']=sum(int(z['score']) for z in v)
  r['ok']=int(r['correct']==len(v))
  r['strict']=int(toolcall.score(c,r,'strict')['items'][0]['score']) if mod==toolcall else r['ok']
  r['decoy']=sum(int(z['metrics'].get('decoy_arg',z['metrics'].get('confused',0))) for z in v)
  r['seconds']=r['end']-r['start']
  r['cached']=r['usage']['prompt_tokens_details']['cached_tokens']
  r['long']=r['usage']['prompt_tokens']>=65536
  r['tag']=tag
 for j in range(0,len(rows)-1,2):
  a,b=rows[j:j+2]
  assert a['id']==b['id'] and a['arm']!=b['arm'] and (a['pos'],b['pos'])==(0,1)
 return rows[:len(rows)//2*2]
def report(rows):
 for k,subset in [('all',rows),('tool',[r for r in rows if r['kind']=='tool']),('needle',[r for r in rows if r['kind']=='needle']),('short',[r for r in rows if not r['long']]),('long',[r for r in rows if r['long']])]:
  if not subset:continue
  arms=[[r for r in subset if r['arm']==a] for a in ['low','focus']]
  for group in arms:
   t=sorted(r['seconds'] for r in group);n=len(t)
   total=lambda key:sum(r[key] for r in group)
   print(k,group[0]['arm'],n,'pass',total('ok'),'strict',total('strict'),'items',total('correct'),'decoy',total('decoy'),'sec',round(sum(t),2),'valid/h',round(total('ok')*3600/sum(t),1),'p50/p95',round(st.median(t),3),round(t[math.ceil(.95*n)-1],3),'cached',total('cached'),'prompt/gen',*(sum(r['usage'][q] for r in group) for q in ['prompt_tokens','completion_tokens']))
  d=[b['ok']-a['ok'] for a,b in zip(*arms)]
  w,l=d.count(1),d.count(-1)
  print(k,'wins/losses',w,l,'paired p',min(1,2*sum(math.comb(w+l,j) for j in range(min(w,l)+1))/2**(w+l)))
if __name__=='__main__':
 report(sum([load(t) for t in sys.argv[1] if t in 'CD'],[]))

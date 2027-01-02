from pathlib import Path
import json,sys,collections,csv,statistics,re
final='--final' in sys.argv
cs={c['name']:c for c in json.load(open('manifest.json'))}
def unique(pairs):
 if len(dict(pairs))!=len(pairs):raise ValueError()
 return dict(pairs)
def score(r):
 c=cs[r['name']]
 w=c['width']
 answer=c['expected']
 tool=bool(not c['fmt'])
 valid=correct=False;value=None
 try:
  if tool:
   assert len(r['tools'])==1 and not r['content'].strip() and r['finish']=='tool_calls'
   name,raw=r['tools']['0']
   obj=json.loads(raw,object_pairs_hook=unique)
   assert name in ['cancel_pickup','schedule_pickup','inspect_shipment']
   value=[name,obj]
   schema=answer[1]
  else:
   assert not r['tools'] and r['finish']=='stop'
   obj=json.loads(r['content'],object_pairs_hook=unique)
   value=obj;schema=answer
  valid=isinstance(obj,dict) and obj.keys()==schema.keys() and all(isinstance(x,str) for x in obj.values())
  correct=valid and value==answer
 except (AssertionError,KeyError,ValueError,TypeError):pass
 u=r['usage'] or {}
 n=u.get('prompt_tokens',0);cached=u.get('prompt_tokens_details',{}).get('cached_tokens',0)
 success=r.get('http')==200 and r['done'] and bool(u) and not r.get('error')
 if success:
  assert 0<=cached<=n
  if 'timings' in r:assert r['timings']['cache_n']==cached
 return dict(arm=r['arm'],trial=r['trial'],k=c['k'],w=w,task=c['task'],kind='tool' if tool else 'json',name=r['name'],ok=int(success),valid=int(success and valid),correct=int(success and correct),n=n,cached=cached,output=u.get('completion_tokens',0),latency=r['end']-r['start'],ttft=(r['first'] or r['end'])-r['start'],value=value,expected=answer,error=r.get('error',''),start=r['start'],first=r['first'],last=r['last'],end=r['end'])
rows=[];waves=collections.defaultdict(list)
for a in ('on','off'):
 path=Path(a+'.jsonl')
 if not path.exists():continue
 for raw in map(json.loads,open(path)):
  r=score(raw)
  rows.append(r)
  waves[a,r['trial'],r['k'],r['w'],r['name'] if r['w']==1 else '*'].append(r)
def peak(v,start,end):
 return max([sum(1 for r in v if r[start] and r[start]<=s<=r[end]) for s in [r[start] for r in v if r[start]]]+[0])
def stats(v):
 def total(k):return sum(r[k] for r in v)
 return dict(requests=len(v),ok=total('ok'),correct=total('correct'),valid=total('valid'),prompt=total('n'),reused=total('cached'),pct=round(100*total('cached')/max(1,total('n')),3),out=total('output'),mean_s=round(total('latency')/len(v),4),ttft=round(total('ttft')/len(v),4))
summ=[]
for (arm,trial,k,w,tag),v in waves.items():
 if len(v)!=w:continue
 wall=max(r['end'] for r in v)-min(r['start'] for r in v)
 summ.append(dict(arm=arm,trial=trial,k=k,w=w,tag=tag,**stats(v),wall=round(wall,4),peak_http=peak(v,'start','end'),peak_output=peak(v,'first','last')))
for a in ('on','off'):
 for t in ('first','repeat'):
  v=[r for r in rows if r['arm']==a and r['trial']==t]
  if v:print(a,t,stats(v))
if '--tail' in sys.argv:
 for x in summ[-4:]:print(x['arm'],x['trial'],x['k'],x['w'],x['pct'],x['correct'],x['wall'],x['peak_output'])
if final:
 assert len(rows)==len({(r['arm'],r['trial'],r['name']) for r in rows})==360 and len(summ)==60
 for name,v in [('requests',rows),('waves',summ)]:
  with open(name+'.csv','w') as f:
   writer=csv.DictWriter(f,fieldnames=list(v[0]));writer.writeheader();writer.writerows(v)

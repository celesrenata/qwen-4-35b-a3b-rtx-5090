from pathlib import Path
import json,sys,collections,csv,statistics,re
final='--final' in sys.argv
cs={c['name']:c for c in json.load(open('cases.json'))}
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

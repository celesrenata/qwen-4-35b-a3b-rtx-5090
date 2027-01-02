import json,re
from serve.models.qwen4 import Qwen4Parser,MARK
from serve.util.text import Detokenizer
def parse(tok,c,ids):
 marks={tok.encode(k,parse_special=True)[0]:v for k,v in MARK.items()}
 d=Detokenizer(tok,marks)
 p=Qwen4Parser(thinking=c['effort']!='off',tools=[t['function'] for t in c['tools'] or []],stream_tools=False)
 events=[]
 for t in ids:
  if t not in (248044,248046):events.extend(p.feed(d.push(t)))
 events.extend(p.finish())
 calls=[[e.call.name,e.call.arguments] for e in events if e.call is not None]
 s=''.join(e.text for e in events if e.kind=='content').strip()
 if c['tools']:
  if s or len(calls)!=1 or calls[0][0] not in [t['function']['name'] for t in c['tools']]:return False,False,calls
  obj=calls[0][1]
  keys=['lot','bin','zone']
  value=calls[0]
 else:
  def unique(pairs):
   if len(dict(pairs))!=len(pairs):raise ValueError()
   return dict(pairs)
  try:obj=json.loads(s,object_pairs_hook=unique)
  except ValueError:return False,False,s
  if calls:return False,False,s
  keys=['first','second','third'] if c['task']=='multi' else ['hub','bay','bin']
  value=obj
 valid=isinstance(obj,dict) and set(obj)==set(keys) and all(isinstance(v,str) for v in obj.values())
 plausible=valid and all(re.fullmatch({'lot':'L[0-9]{4}','hub':'H[0-9]{4}','bay':'B[0-9]{4}','zone':'Z[0-9]{4}'}.get(k,'[0-9]{6}'),v) for k,v in obj.items())
 if plausible and c['tools']:plausible=obj['lot'] in c['query']
 if plausible and c['task']=='multi':plausible=len(set(obj.values()))==3
 return valid,plausible,value
def tiers(task):
 return ['off','low','high','xhigh'] if task=='tool' else ['low','high','xhigh']

from common21 import tok
from serve.models.qwen4 import Qwen4Parser,MARK
from serve.util.text import Detokenizer
from pathlib import Path
import re,json,sys,collections
marks={}
for tag,v in MARK.items():
 ids=tok.encode(tag,parse_special=True)
 assert len(ids)==1
 marks[ids[0]]=v
cases={c['name']:c for c in json.load(open('manifest.json'))}
rows=[]
for arm in ('stock','wide','half'):
 path=Path(arm+'.jsonl')
 if not path.exists():continue
 for o in map(json.loads,open(path)):
  c=cases[o['name']]
  d=Detokenizer(tok,marks)
  parser=Qwen4Parser(thinking=c['effort']=='low',tools=[t['function'] for t in c['tools'] or []],stream_tools=False)
  events=[]
  for t in o['ids']:
   if t not in (248044,248046):events.extend(parser.feed(d.push(t)))
  events.extend(parser.finish())
  calls=[[e.call.name,e.call.arguments] for e in events if e.call is not None]
  s=''.join(e.text for e in events if e.kind=='content').strip()
  a=c['answer'];task=c['task']
  nums=re.findall(r'(?<!\d)\d{6}(?!\d)',s)
  if task=='tool':
   ok=calls==[a]
   strict=ok and not s
   hits=int(ok)
  elif task=='multi':
   hits=len(set(nums)&set(a))
   ok=nums==a
   try:strict=json.loads(s)==a and not calls
   except ValueError:strict=False
  else:
   ok=set(nums)==set(a)
   strict=s==a[0] and not calls
   hits=int(ok)
  r=dict(arm=arm,name=o['name'],task=task,k=c['k'],effort=c['effort'],correct=ok,strict=strict,hits=hits,answer=s,calls=calls,tokens=len(o['ids']),stop=o['done'].split()[5])
  rows.append(r)
  if not ok:print(arm,r['name'],repr(s[:600]),calls,a)
 v=[r for r in rows if r['arm']==arm]
 print(arm,len(v),sum(r['correct'] for r in v),sum(r['strict'] for r in v))
if '--final' in sys.argv:
 assert len(rows)==136
 Path('scored.json').write_text(json.dumps(rows,indent=1))
if '--progress' in sys.argv:
 for arm in ('wide','half'):
  for t in ('multi','hop2','hop3','tool'):
   a=[r for r in rows if r['arm']==arm and r['task']==t]
   if a:print(arm,t,len(a),sum(r['correct'] for r in a),sum(r['strict'] for r in a))

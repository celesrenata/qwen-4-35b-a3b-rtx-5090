from common21 import tok,encode
import random,json,gzip,hashlib
from pathlib import Path
cases=json.load(open('../FOXFIRE-56/manifest.json'))
templates={c['task']:c for c in cases if c['effort']=='low'}
r=random.Random(57291)
enc=lambda s:tok.encode(s,parse_special=False)
filler=enc(''.join(f"event {i} node {r.randrange(900)} item {r.randrange(10000)} in {r.randrange(500)} ms status {r.choice(['ok','ready','retry'])}\n" for i in range(16000)))
manifest=[]
for k in (4,64,256):
 for width in (1,4,8,16):
  for i in range(max(2,width)):
   task=['multi','route','chain','tool'][(i+2*(k==64))%4]
   ts=templates[task]['tools']
   lots,hubs,bays,zones=[[p+str(x) for x in r.sample(range(1000,9999),9)] for p in 'LHBZ']
   bins=list(map(str,r.sample(range(100000,999999),9)))
   pick=r.sample(range(9),3)
   t=pick[0]
   facts=[]
   for l,h,b,z,n in zip(lots,hubs,bays,zones,bins):
    if task in ('multi','tool'):facts.append(f"Lot {l} uses bin {n} in zone {z}.")
    else:facts.extend([f"Lot {l} uses hub {h}.",f"Hub {h} uses bay {b}.",f"Bay {b} uses bin {n} in zone {z}."])
   r.shuffle(facts)
   if task=='multi':
    q="Find the bins of lots "+', '.join(lots[j] for j in pick)+" in order. Return only a JSON object with string fields first, second and third for those bin codes."
    answer=dict(zip(('first','second','third'),[bins[j] for j in pick]))
   elif task=='chain':
    q=f"Follow lot {lots[t]} through hub and bay to its bin. Return only a JSON object with string fields hub, bay and bin."
    answer=dict(hub=hubs[t],bay=bays[t],bin=bins[t])
   else:
    action=r.choice(['schedule_pickup','inspect_shipment','cancel_pickup'])
    q={'schedule_pickup':'Schedule pickup','inspect_shipment':'Arrange a damage inspection','cancel_pickup':'Cancel pickup'}[action]+f" for lot {lots[t]}. "+("Follow its hub and bay records. " if task=='route' else "")+"Call exactly one tool with lot, bin and zone. No prose."
    answer=[action,dict(lot=lots[t],bin=bins[t],zone=zones[t])]
   name=f'{k}-{width}-{i}'
   intro=f'Ledger {name}. Read these service records.\n'
   n=k*1024-768
   def message(s):return [dict(role='user',content=intro+s+'\n'+q)]
   def count(s):return len(encode(dict(messages=message(s),tools=ts,reasoning_effort='low')))
   body=filler[:n-count('')]
   for j,f in enumerate(facts):
    at=int(len(body)*(j+r.uniform(.25,.75))/len(facts))
    note=enc('\nRecord: '+f+'\n')
    assert at+len(note)<len(body)
    body[at:at+len(note)]=note
   s=tok.decode(body)
   assert all(s.count(f)==1 for f in facts)
   payload=dict(model='qwen4-35b-a3b',messages=message(s),stream=True,stream_options=dict(include_usage=True),temperature=0,max_tokens=704,reasoning_effort='low')
   if ts:payload.update(tools=ts,tool_choice='required')
   fmt=None if ts else dict(type='json_schema',json_schema=dict(name='ledger',schema=dict(type='object',properties={x:dict(type='string') for x in answer},required=list(answer),additionalProperties=False)))
   raw=json.dumps(payload).encode()
   with gzip.open(name+'.gz','wb',compresslevel=1) as z:z.write(raw)
   manifest.append(dict(name=name,k=k,width=width,i=i,task=task,expected=answer,facts=facts,query=q,fmt=fmt,sha=hashlib.sha256(raw).hexdigest()))
json.dump(manifest,open('manifest.json','w'),indent=1)
print(len(manifest))

from common21 import tok,encode
import random,hashlib,json,gzip
def enc(s):return tok.encode(s,parse_special=False)
def schema(name,desc):
 return dict(type='function',function=dict(name=name,description=desc,parameters=dict(type='object',properties={x:dict(type='string') for x in ('lot','bin','zone')},required=['lot','bin','zone'],additionalProperties=False)))
tools=[schema('schedule_pickup','Schedule pickup of a shipment'),schema('inspect_shipment','Inspect a shipment for damage'),schema('cancel_pickup','Cancel a shipment pickup')]
def chat(q,e,ts):
 a=encode(dict(messages=[dict(role='user',content='Read the service ledger.\nQQQQ\n'+q)],tools=ts,reasoning_effort=e))
 marker=enc('QQQQ')
 i=next(i for i in range(len(a)) if a[i:i+len(marker)]==marker)
 return a[:i],a[i+len(marker):]
from serve.api.grammar import grammar_spec,engine_key
cases=[]
for seed in (56231,56903):
 rng=random.Random(seed)
 filler=enc(''.join(f"event {i} node {rng.randrange(900)} item {rng.randrange(10000)} in {rng.randrange(500)} ms outcome {rng.choice(['ready','ok','retry','pending'])}\n" for i in range(17000)))
 for k in (4,64,128,256):
  for task in ('multi','chain','tool','route'):
   def values(p):return [p+str(v) for v in rng.sample(range(1000,9999),9)]
   lots,hubs,bays,zones=map(values,['L','H','B','Z'])
   bins=list(map(str,rng.sample(range(100000,999999),9)))
   target=rng.sample(range(9),3)
   t=target[0]
   facts=[]
   for l,h,b,z,n in zip(lots,hubs,bays,zones,bins):
    if task in ('multi','tool'):facts.append(f"Lot {l} uses bin {n} in zone {z}.")
    else:facts.extend([f"Lot {l} uses hub {h}.",f"Hub {h} uses bay {b}.",f"Bay {b} uses bin {n} in zone {z}."])
   ts=None;fmt=None
   if task in ('multi','chain'):
    if task=='multi':
     q="Find the bins of lots "+', '.join(lots[i] for i in target)+" in order. Return a JSON object with string fields first, second and third for those bin codes."
     answer=dict(zip(('first','second','third'),[bins[i] for i in target]))
    else:
     q=f"Follow lot {lots[t]} through hub and bay to its bin. Return the hub, bay and bin as strings in a JSON object with keys hub, bay and bin."
     answer=dict(hub=hubs[t],bay=bays[t],bin=bins[t])
    fmt=dict(type='json_schema',json_schema=dict(name='ledger',strict=True,schema=dict(type='object',properties={x:dict(type='string') for x in answer},required=list(answer),additionalProperties=False)))
   else:
    ts=tools.copy();rng.shuffle(ts)
    name=['schedule_pickup','inspect_shipment','cancel_pickup'][(int(seed==56903)+[4,64,128,256].index(k)+int(task=='route'))%3]
    q={'schedule_pickup':'Schedule pickup','inspect_shipment':'Arrange a damage inspection','cancel_pickup':'Cancel pickup'}[name]+f" for lot {lots[t]}. "+("Follow its hub and bay records. " if task=='route' else "")+"Use exactly one tool with lot, bin and zone from the ledger. No prose."
    answer=[name,dict(lot=lots[t],bin=bins[t],zone=zones[t])]
   n=k*1024-1536
   pos=[int(420+(n-570)*(i+rng.uniform(.22,.78))/len(facts)) for i in range(len(facts))]
   rng.shuffle(pos)
   for e in ('off','low','high','xhigh'):
    spec=grammar_spec(True,ts,'required' if ts else None,ts,fmt)
    if e=='off':spec['think']=False
    h,b=chat(q,e,ts)
    ids=h+filler[:n-len(h)-len(b)]+b
    for j,f in zip(pos,facts):
     note=enc('\nRecord: '+f+'\n')
     assert j>len(h) and j+len(note)<n-len(b)
     ids[j:j+len(note)]=note
    s=tok.decode(ids)
    assert len(ids)==n and all(s.count(f)==1 for f in facts) and q in s and 'set to '+e+'.' in s[:200],s[:160]
    raw=','.join(map(str,ids))
    label=f"{k}-{task}-{seed}-{e}"
    with gzip.open(label+'.gz','wt',compresslevel=1) as z:z.write(raw)
    cases.append(dict(name=label,k=k,task=task,seed=seed,effort=e,n=n,query=q,answer=answer,tools=ts,facts=facts,positions=pos,grammar=engine_key(spec),sha=hashlib.sha256(raw.encode()).hexdigest()))
random.Random(5600).shuffle(cases)
json.dump(cases,open('manifest.json','w'),indent=1)
print(len(cases))

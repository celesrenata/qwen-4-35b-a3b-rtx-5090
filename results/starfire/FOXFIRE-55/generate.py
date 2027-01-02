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
cases=[]
for seed in (55193,55817):
 rng=random.Random(seed)
 filler=enc(''.join(f"event {i} node {rng.randrange(900)} item {rng.randrange(10000)} in {rng.randrange(500)} ms outcome {rng.choice(['ready','ok','retry','pending'])}\n" for i in range(17000)))
 for k in (4,64,128,256):
  for task in ['multi','hop2','hop3','tool']:
   def values(p):return [p+str(v) for v in rng.sample(range(1000,9999),9)]
   lots,hubs,bays,zones=map(values,['L','H','B','Z'])
   bins=list(map(str,rng.sample(range(100000,999999),9)))
   target=rng.sample(range(9),3)
   t=target[0]
   facts=[]
   for l,h,b,z,n in zip(lots,hubs,bays,zones,bins):
    if task in ('multi','tool'):facts.append(f"Lot {l} uses bin {n} in zone {z}.")
    elif task=='hop2':facts.extend([f"Lot {l} uses hub {h}.",f"Hub {h} uses bin {n}."])
    else:facts.extend([f"Lot {l} uses hub {h}.",f"Hub {h} uses bay {b}.",f"Bay {b} uses bin {n}."])
   ts=None
   if task=='multi':
    q="List the bin codes for lots "+', '.join(lots[i] for i in target)+" in this order. Return only a JSON array of three strings."
    answer=[bins[i] for i in target]
   elif task=='tool':
    ts=tools.copy();rng.shuffle(ts)
    name=['schedule_pickup','inspect_shipment','cancel_pickup'][(int(seed==55817)+[4,64,128,256].index(k))%3]
    q={'schedule_pickup':'Schedule pickup','inspect_shipment':'Arrange a damage inspection','cancel_pickup':'Cancel pickup'}[name]+f" for lot {lots[t]}. Use the correct tool exactly once with lot, bin and zone from the ledger. No prose."
    answer=[name,dict(lot=lots[t],bin=bins[t],zone=zones[t])]
   else:
    q=f"Which bin does lot {lots[t]} use via its hub"+(" and bay" if task=='hop3' else "")+"? Return only the six digits."
    answer=[bins[t]]
   n=k*1024-512
   positions=[int(420+(n-600)*(i+rng.uniform(.22,.78))/len(facts)) for i in range(len(facts))]
   rng.shuffle(positions)
   for pos,f in zip(positions,facts):
    note=enc('\nRecord: '+f+'\n')
    assert pos+len(note)<n-160
   for e in ('off','low'):
    h,b=chat(q,e,ts)
    ids=h+filler[:n-len(h)-len(b)]+b
    for pos,f in zip(positions,facts):
     note=enc('\nRecord: '+f+'\n')
     assert pos>len(h) and pos+len(note)<n-len(b),(k,pos,len(h))
     ids[pos:pos+len(note)]=note
    s=tok.decode(ids)
    assert len(ids)==n and all(s.count(f)==1 for f in facts) and q in s
    raw=','.join(map(str,ids))
    label=f"{k}-{task}-{seed}-{e}"
    with gzip.open(label+'.gz','wt',compresslevel=1) as z:z.write(raw)
    cases.append(dict(name=label,k=k,task=task,seed=seed,effort=e,n=n,query=q,answer=answer,tools=ts,facts=facts,positions=positions,sha=hashlib.sha256(raw.encode()).hexdigest()))
random.Random(5500).shuffle(cases)
json.dump(cases,open('manifest.json','w'),indent=1)
print(len(cases))

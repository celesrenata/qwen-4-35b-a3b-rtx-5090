from common21 import tok,encode
import random,hashlib,json,gzip
rng=random.Random(54029)
def enc(s):return tok.encode(s,parse_special=False)
def chat(s,e):return encode(dict(messages=[dict(role="user",content=s)],reasoning_effort=e))
filler=enc(''.join(f"event {i} node {rng.randrange(900)} processed item {rng.randrange(10000)} in {rng.randrange(500)} ms outcome {rng.choice(['ready','ok','retry','pending'])}\n" for i in range(16000)))
assert len(filler)>300000
marker=enc('QQQQ')
cases=[]
for task in ['single','binding','chain']:
 for d in [10,50,90]:
  lots=rng.sample(range(1000,9999),9)
  bins=rng.sample(range(100000,999999),9)
  hubs=rng.sample(range(1000,9999),9)
  pos=[10,20,30,40,50,60,70,80,90]
  t=pos.index(d)
  facts={}
  for i,x in enumerate(pos):
   if task=='single' and i!=t:continue
   if task=='chain':
    facts[x]=f"Shipment LOT-{lots[i]} is assigned to hub H-{hubs[i]}."
    facts[(x+40)%90+5]=f"Hub H-{hubs[i]} uses bin {bins[i]}."
   else:facts[x]=f"Shipment LOT-{lots[i]} uses bin {bins[i]}."
  q=f"Which bin does shipment LOT-{lots[t]} use"+(" via its assigned hub" if task=='chain' else "")+"? Return only the six digits."
  for k in [4,64,128,192,256]:
   for effort in (['off','low'] if k==256 else ['off']):
    head=chat("Read this service ledger.\nQQQQ\n"+q,effort)
    i=next(i for i in range(len(head)) if head[i:i+len(marker)]==marker)
    a,b=head[:i],head[i+len(marker):]
    n=k*1024-512
    ids=a+filler[:n-len(a)-len(b)]+b
    for x,f in sorted(facts.items()):
     j=n*x//100
     note=enc("\nInventory record: "+f+"\n")
     ids[j:j+len(note)]=note
    s=tok.decode(ids)
    assert len(ids)==n and all(s.count(f)==1 for f in facts.values()) and s.count(str(bins[t]))==1 and q in s
    raw=','.join(map(str,ids))
    name=f"{k}-{task}-{d}-{effort}"
    with gzip.open(name+'.gz','wt',compresslevel=1) as z:z.write(raw)
    cases.append(dict(name=name,k=k,n=n,task=task,depth=d,effort=effort,expected=str(bins[t]),others=[str(v) for v in bins if v!=bins[t]],facts=facts,query=q,sha=hashlib.sha256(raw.encode()).hexdigest()))
cases.sort(key=lambda x:(x['k'],x['effort']=='low',x['depth'],x['task']))
json.dump(cases,open('manifest.json','w'),indent=1)
print(len(cases),sum(x['n'] for x in cases))

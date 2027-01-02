import json,re,gzip,hashlib
cs=json.load(open('manifest.json'))
for c in cs:
 raw=gzip.open(c['name']+'.gz','rb').read()
 assert hashlib.sha256(raw).hexdigest()==c['sha']
 request=json.loads(raw)
 text=request['messages'][0]['content']
 assert text.endswith(c['query']) and all(text.count(f)==1 for f in c['facts'])
 lots=re.findall(r'L\d{4}',c['query'])
 def lookup(lot):
  node=lot;hub=None
  if c['task'] in ('chain','route'):
   hub,=re.findall(lot+r' uses hub (H\d+)',text)
   node,=re.findall(hub+r' uses bay (B\d+)',text)
  (b,z),=re.findall(node+r' uses bin (\d+) in zone (Z\d+)',text)
  return hub,node,b,z
 h,b,n,z=lookup(lots[0])
 if c['task']=='multi':answer=dict(zip(('first','second','third'),[lookup(l)[2] for l in lots],strict=True))
 elif c['task']=='chain':answer=dict(hub=h,bay=b,bin=n)
 else:
  op={'Schedule':'schedule_pickup','Cancel':'cancel_pickup','Arrange':'inspect_shipment'}[c['query'].split()[0]]
  answer=[op,dict(lot=lots[0],bin=n,zone=z)]
  assert request['tool_choice']=='required' and all(not t['function'].get('strict') for t in request['tools'])
 assert c['expected']==answer
print('all',len(cs),'ledger answers verified')

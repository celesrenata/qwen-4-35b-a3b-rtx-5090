import json,gzip,re,hashlib,collections
cases=json.load(open('manifest.json'))
groups=collections.defaultdict(list)
for c in cases:
 raw=gzip.open(c['name']+'.gz','rt').read()
 assert len(raw.split(','))==c['n'] and hashlib.sha256(raw.encode()).hexdigest()==c['sha']
 groups[c['name'].rsplit('-',1)[0]].append(c)
 facts=' '.join(c['facts'])
 query=c['query']
 lots=re.findall('L[0-9]{4}',query)
 def resolve(lot):
  node=lot
  if c['task'] in ('route','chain'):
   hub,=re.findall(lot+r' uses hub (H\d+)',facts)
   node,=re.findall(hub+r' uses bay (B\d+)',facts)
  else:hub=None
  (b,z),=re.findall(node+r' uses bin (\d+) in zone (Z\d+)',facts)
  return hub,node,b,z
 h,b,n,z=resolve(lots[0])
 if c['task']=='multi':expected=dict(zip(('first','second','third'),[resolve(l)[2] for l in lots],strict=True))
 elif c['task']=='chain':expected=dict(hub=h,bay=b,bin=n)
 else:
  op={'Schedule':'schedule_pickup','Cancel':'cancel_pickup','Arrange':'inspect_shipment'}[query.split()[0]]
  expected=[op,dict(lot=lots[0],bin=n,zone=z)]
 assert expected==c['answer']
 spec=json.loads(c['grammar'].split('=',1)[1])
 assert spec.get('think',True)==(c['effort']!='off')
 if c['tools']:assert spec['tool_choice']=='required' and spec['tools']==c['tools']
 else:assert spec['kind']=='json_schema' and set(spec['schema']['required'])==set(expected)
for g in groups.values():
 assert len(g)==4 and {r['effort'] for r in g}=={'off','low','high','xhigh'}
 assert all(r[k]==g[0][k] for r in g for k in ('facts','positions','query','answer','tools','n'))
assert len(groups)==32
print('All 128 inputs and 32 independent answer reconstructions verified')

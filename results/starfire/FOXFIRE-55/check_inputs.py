import json,re,gzip,hashlib,collections
cases=json.load(open('manifest.json'))
assert len({c['sha'] for c in cases})==64
groups=collections.defaultdict(list)
for c in cases:
 raw=gzip.open(c['name']+'.gz','rt').read()
 assert raw.count(',')+1==c['n'] and hashlib.sha256(raw.encode()).hexdigest()==c['sha']
 groups[c['name'].rsplit('-',1)[0]].append(c)
 table={}
 for f in c['facts']:
  a,b=re.findall(r'\b(?:[LHB]\d{4}|\d{6})\b',f)
  assert a not in table
  table[a]=b
 query=c['query']
 lots=re.findall('L[0-9]{4}',query)
 if c['task']=='tool':
  action={'Schedule':'schedule_pickup','Arrange':'inspect_shipment','Cancel':'cancel_pickup'}[query.split()[0]]
  lot,=lots
  zone,=re.findall(lot+r' uses bin \d+ in zone (Z\d+)', ' '.join(c['facts']))
  assert [action,dict(lot=lot,bin=table[lot],zone=zone)]==c['answer']
 else:
  for _ in range({'multi':1,'hop2':2,'hop3':3}[c['task']]):lots=[table[x] for x in lots]
  assert lots==c['answer']
for g in groups.values():
 a,b=g
 assert {a['effort'],b['effort']}=={'off','low'}
 assert all(a[k]==b[k] for k in ('facts','positions','tools','query','answer','n'))
print('Verified',len(groups),'paired inputs')

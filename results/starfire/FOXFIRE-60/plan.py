import json,gzip,hashlib
v=[]
cs={c['name']:c for c in json.load(open('cases.json'))}
for effort in ['off','low','high','xhigh']:
 for k in [4,64,256]:
  for w in [16,8,4,1]:
   for kind in (['mixed'] if w>1 else ['json','tool']):
    ids=[f'{k}-16-{i}' for i in (range(w) if w>1 else [int(kind=='tool')])]
    arms='BDF' if effort=='off' else 'BCF'
    if w==16:
     order='P'+arms+arms[::-1]
     if k==256 and effort=='low':order+='CFBBFC'
    elif w==8:order=arms+arms[::-1]
    else:order=arms if effort=='off' and kind!='json' else 'BF'
    if w<=4 and (effort in ('off','high')):order=order[::-1]
    for j,a in enumerate(order):v.append([f'{a}-{effort}-{k}-{w}-{kind}-{j}',ids])
  if k==256 and effort=='low':
   for i,a in enumerate('PBFFBFB'):
    v.append([f'{a}-low-256-16-tools-{i}',[('all-' if j%2==0 else '')+f'256-16-{j}' for j in range(16)]])
for name in {x for _,ids in v for x in ids}:
 b=gzip.open(name+'.gz').read()
 assert hashlib.sha256(b).hexdigest()==cs[name]['sha']
 assert json.loads(b)['messages'][0]['content'].startswith('Ledger '+name.removeprefix('all-')+'.')
json.dump(v,open('resume.json','w'))
print(len(v),sum(len(ids) for m,ids in v))

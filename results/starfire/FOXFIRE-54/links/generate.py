from common21 import tok,encode
import json,gzip,re,hashlib
def chat(q,e):return encode(dict(messages=[dict(role='user',content='Read this service ledger.\nQQQQ\n'+q)],reasoning_effort=e))
cases=[]
for c in json.load(open('../manifest.json')):
 if c['task']!='chain' or c['effort']!='off' or not (c['k']==256 or c['k'] in (128,192) and c['depth']==50):continue
 orig=list(map(int,gzip.open('../'+c['name']+'.gz','rt').read().split(',')))
 f=' '.join(c['facts'].values())
 lot=re.search('LOT-[0-9]+',c['query'])[0]
 hub=re.search(lot+' is assigned to hub H-([0-9]+)',f)[1]
 query=[('hub',f'Which hub is shipment {lot} assigned to? Return only the four digits.',hub,'off'),('bin',f'Which bin does hub H-{hub} use? Return only the six digits.',c['expected'],'off')]
 if c['k']!=256:query.append(('chain',c['query'],c['expected'],'low'))
 def split(q,e):
  a=chat(q,e)
  return next((a[:j],a[j+len(marker):]) for j in range(len(a)) if a[j:j+len(marker)]==marker)
 marker=tok.encode('QQQQ',parse_special=False)
 a,b=split(c['query'],'off')
 assert orig[:len(a)]==a and orig[-len(b):]==b
 body=orig[len(a):-len(b)]
 for task,q,expected,effort in query:
  h,t=split(q,effort)
  ids=h+body+t
  assert len(ids)+480<=262144 and q in tok.decode(ids)
  name=f"{c['k']}-{task}-{c['depth']}-{effort}"
  raw=','.join(map(str,ids))
  with gzip.open(name+'.gz','wt',compresslevel=1) as z:z.write(raw)
  cases.append(dict(name=name,n=len(ids),source=c['name'],query=q,expected=expected,sha=hashlib.sha256(raw.encode()).hexdigest()))
assert len(cases)==12
json.dump(cases,open('manifest.json','w'),indent=1)
print([(c['name'],c['n']) for c in cases])

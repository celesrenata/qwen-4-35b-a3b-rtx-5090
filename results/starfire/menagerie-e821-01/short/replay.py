from runner import *
from review import load
data=load(sys.argv[1])
out=[]
assert len(data)==len(set((x['arm'],x['route'],x['case']) for x in data))==4*len(cases)
for x in data:
 case=next(c for c in cases if c[0]==x['case'])
 k,kind,desc,files,allowed,public,private=case
 assert packet(case,x['base'])==Path(sys.argv[1],k+'.packet').read_text()
 reports=iter(x['reports'])
 scope=True
 for e in x['events']:
  for c in e['calls']:
   a=json.loads(c['arguments'])
   if c['name']=='write_to_file' and a['path'] not in allowed:scope=False
   assert ''.join(c['chunks'])==c['arguments']
   assert js(op='parse',call={z:c[z] for z in ('id','name','arguments')})==c['native']
   if c['name']=='write_to_file':assert a['content']==c['native']['content']
   if c['name']!='attempt_completion' or len(e['calls'])!=1:continue
   r=next(reports)
   raw=c['native']['result']
   assert raw==a['result']
   strict=js(op='strict',raw=raw)
   patch=r['patch'].encode()
   checks=r['checks'].copy()
   with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)/'parent'
    prepare(p,case)
    if patch:git(p,'apply','--index','-',stdin=patch)
    changed=git(p,'diff','--cached','--name-only').splitlines()
    assert changed==r['changed']
    checks['scope']=scope and sorted(changed)==sorted(allowed)
    if kind=='change':
     checks['parent check']=runtest(p)[0]==0
     checks['independent behavior']=judge(p,k,public,private)
    elif kind=='failed':assert runtest(p)[0]==1
    assert checks==r['checks'],(k,x['id'],checks,r['checks'],patch[:500],runtest(p))
    for key,v in js(op='grade',raw=raw,checks=checks).items():assert r[key]==v,key
    out.append(dict(id=x['id'],turn=r['turn'],strict=strict,sha256=hashlib.sha256(patch).hexdigest() if patch else None,checks=checks))
 assert next(reports,None) is None
 assert scope==x['scope']
Path(sys.argv[1],'replay.json').write_text(json.dumps(out,indent=2))
print(len(out),sum(r['strict'] for r in out),sum(bool(r['sha256']) for r in out))

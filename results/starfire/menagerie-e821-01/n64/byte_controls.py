"""Offline positive and negative controls. No inference requests."""
from runner import *
out=[]
for case in cases:
 k,kind,desc,files,allowed,target,private=case
 if not k.startswith('lf') and k!='no-lf':continue
 with tempfile.TemporaryDirectory() as tmp:
  p=Path(tmp)/'repo'
  prepare(p,case)
  body=target.rstrip('\n')
  for suffix in ('','\n','\r\n','\n\n','\\n'):
   v=body+suffix
   raw=json.dumps(dict(path='settings.json',content=v))
   a=js(op='parse',call=dict(id='control',name='write_to_file',arguments=raw))
   assert a['content']==v
   path=p/a['path']
   path.write_text(a['content'])
   assert path.read_bytes()==v.encode()
   rc,log=runtest(p)
   assert rc in [0,1] and (rc==0)==judge(p,k,target,private)==(v==target)
   assert 'PASS' in log if not rc else 'AssertionError' in log
   out.append(dict(case=k,suffix=suffix,rc=rc,preserved=True))
Path(sys.argv[1],'byte_controls.json').write_text(json.dumps(out,indent=2))
print(len(out),'byte controls passed')

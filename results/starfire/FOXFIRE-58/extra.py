import json,gzip,hashlib,re
cases=json.load(open('manifest.json'))
tool=next(c for c in cases if c['name']=='256-16-1')
schema=json.load(gzip.open(tool['name']+'.gz'))['tools']
new=[]
for c in cases:
 if c['k']!=256 or c['width']!=16 or not c['fmt']:continue
 b=json.load(gzip.open(c['name']+'.gz'))
 lot=re.findall('L[0-9]{4}',c['query'])[0]
 facts=' '.join(c['facts'])
 key=lot
 if c['task']=='chain':
  h,=re.findall(lot+r' uses hub (H\d+)',facts)
  key,=re.findall(h+r' uses bay (B\d+)',facts)
 (n,z),=re.findall(key+r' uses bin (\d+) in zone (Z\d+)',facts)
 prompt=b['messages'][0]['content']
 assert prompt.endswith(c['query'])
 q=f"Arrange a damage inspection for lot {lot}. "+("Follow its hub and bay records. " if key!=lot else "")+"Call exactly one tool with lot, bin and zone. No prose."
 b['messages'][0]['content']=prompt[:-len(c['query'])]+q
 b.update(tools=schema,tool_choice='required',max_tokens=384)
 raw=json.dumps(b).encode()
 name='all-'+c['name']
 with gzip.open(name+'.gz','wb',compresslevel=1) as f:f.write(raw)
 new.append(dict(c,name=name,query=q,task='route' if key!=lot else 'tool',fmt=None,expected=['inspect_shipment',dict(lot=lot,bin=n,zone=z)],sha=hashlib.sha256(raw).hexdigest()))
assert len(new)==8
json.dump(cases+new,open('cases.json','w'))

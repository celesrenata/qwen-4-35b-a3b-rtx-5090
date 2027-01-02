from score import *
from fixtures import cases
from collections import Counter
def build(d):
 out={}
 for p in sorted(d.glob('*-*')):
  if not p.is_dir():continue
  records=load(p)
  assert len(records)==17
  t={c[0]:c[5].encode() for c in cases if c[0].startswith('lf') or c[0]=='no-lf'}
  row={}
  for x in records:
   k=x['case']
   if k not in t:continue
   w=[c for e in x['events'] for c in e['calls'] if c['name']=='write_to_file' and c.get('response')=='Saved settings.json']
   row[k]=dict(n=len(w),exact=sum(c['native']['content'].encode()==t[k] for c in w),
     exact_final=bool(w and w[-1]['native']['content'].encode()==t[k]),
     tested=x['checks'][-1:] == [0],submitted=bool(x['reports']),accepted=grade(x)['accepted'],ended=x['ended'])
  lf=[v for k,v in row.items() if k.startswith('lf')]
  print(d.name,p.name,{k:sum(v[k] for v in lf) for k in lf[0] if k!='ended'},'without LF',row['no-lf']['accepted'])
  out[p.name]=row
 return out
base=Path('../n64')
data=dict(original=build(base/(base/'job.id').read_text().strip()),patched=build(Path(Path('job.id').read_text().strip())))
Path('bytes.json').write_text(json.dumps(data,indent=2))

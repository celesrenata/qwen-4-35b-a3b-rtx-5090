"""Summarize terminal status separately from parent-verified repairs."""
from score import *
from fixtures import cases
dest=Path(Path('job.id').read_text().strip())
results=[]
for f in sorted(dest.glob('*-*')):
 if not f.is_dir():continue
 for x in load(f):
  row=grade(x)
  raw=x['events'][-1]['content'] if x['ended']=='no_tool' else ''
  try:claim=json.loads(raw)
  except ValueError:claim={}
  row['raw_status']=claim.get('status') if isinstance(claim,dict) else None
  row['raw_test_claim']=claim.get('tests') if isinstance(claim,dict) else None
  row['last_test']=x['checks'][-1] if x['checks'] else None
  row['edit_count']=sum(c.get('response','').startswith('Saved ') for e in x['events'] for c in e['calls'])
  row['id_path']=str(f.name+'/'+x['id']+'.json')
  if row['raw_status']=='completed' and not row['edit_count'] and x['kind']=='change':
   print('unsupported edit claim',row['id_path'],row['case'],row['raw_test_claim'])
  results.append(row)
assert len(results)==68
with (dest/'outcomes.csv').open('w') as file:
 wr=csv.DictWriter(file,fieldnames=results[0]);wr.writeheader();wr.writerows(results)
for k,kind,*_ in cases:
 print(k,*(r['status'] if kind!='change' else 'verified' if r['accepted'] else r['ended'] for r in results if r['case']==k))

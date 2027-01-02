from score import *
from pathlib import Path
import json
dest=Path(Path('job.id').read_text().strip())
for d in sorted(dest.glob('*-*')):
 if not d.is_dir():continue
 for x in load(d):
  g=grade(x)
  if x['ended']=='no_tool':
   text=x['events'][-1]['content']
   print(d.name,x['case'],len(x['events']),x['checks'],text[:125].replace('\n',' '))
  for r in x['reports']:
   if r['result']['status']=='completed' and x['kind']=='change' and (not all(r['checks'].values()) or not g['accepted']):
    print('reject',d.name,x['case'],r['workerTests'],r['result']['tests'],g['unsupported_commands'])

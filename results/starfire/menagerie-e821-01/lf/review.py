from pathlib import Path
import json,sys
def load(d):return sorted([json.loads(f.read_text()) for f in Path(d).glob('????????????.json') if all(c in '0123456789abcdef' for c in f.stem)],key=lambda x:(x['case'],x['route'],x['arm']))
if __name__=='__main__':
 for x in load(sys.argv[1]):
  print(x['case'],x['arm'],x['route'],x['id'],x['ended'])
  for e in x['events']:
   for c in e['calls']:
    if c['name']=='execute_command':print(c.get('native',{}).get('command'),str(c.get('response'))[:15])
  for r in x['reports']:
   y=r['result']
   print(y['status'],y['tests'],[(z['reference'],str(z.get('result',''))[:45]) for z in y['evidence']],y['blockers'],r['checks'])

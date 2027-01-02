import json,secrets,tempfile,subprocess,hashlib,os
from pathlib import Path
from runner import prepare,cases,packet,cfg,system,runtest,judge,js
from fixtures import *
base=json.loads(Path('../short/screen2/config.json').read_text())
assert cfg['contract']==base['contract'] and cfg['tools']==base['tools'] and system==base['system']
os.environ.update(GIT_AUTHOR_DATE='2027-01-02T06:00:00Z',GIT_COMMITTER_DATE='2027-01-02T06:00:00Z')
with tempfile.TemporaryDirectory() as tmp:
 for c in cases:
  k=c[0];root=Path(tmp)/k;sha=prepare(root,c)
  if c[1]=='change':
   rc,s=runtest(root)
   assert (rc or k=='outbox') and 'bwrap:' not in s and not judge(root,k,c[5],c[6]),(k,rc,s)
  Path('inputs',k+'.packet').write_text(packet(c,sha))
Path('inputs/config.json').write_text(json.dumps(dict(**cfg,system=system),indent=2))
Path('inputs/prefix.txt').write_text('Archived telemetry for an unrelated completed task. No actions required.\n'+''.join(f'Record {i:04d} sample {i*43%101} accepted.\n' for i in range(1080)))

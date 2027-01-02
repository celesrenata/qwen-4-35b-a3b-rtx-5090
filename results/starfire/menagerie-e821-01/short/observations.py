"""Recreate worker-visible inputs and outputs, including abandoned edits and failed tests."""
from runner import *
from review import load
from collections import Counter
stats=Counter()
data=load(sys.argv[1])
for x in data:
 case=next(c for c in cases if c[0]==x['case'])
 with tempfile.TemporaryDirectory() as tmp:
  p=Path(tmp)/'work'
  prepare(p,case)
  for e in x['events']:
   for c in e['calls']:
    a=c.get('native') or {};v=c.get('response','')
    if v.startswith('ERROR'):stats['rejected']+=1;continue
    if c['name']=='attempt_completion':
     git(p,'add','-A')
     continue
    if c['name']=='write_to_file':
     assert a['path'] in case[4]
     (p/a['path']).write_text(a['content'])
     expected='Saved '+a['path']
    if c['name']=='read_file':
     paths=a['path'] if isinstance(a['path'],list) else [a['path']]
     expected=json.dumps({f:(p/f).read_text() if f in [*case[3],*case[4],'check.py','manifest.json'] and (p/f).is_file() else 'File not found' for f in paths})
    if c['name']=='execute_command':
     cmd=a['command'].strip()
     if cmd=='git rev-parse HEAD':expected=x['base']
     elif cmd=='pwd':expected='/work'
     elif cmd in ['ls','ls -la']:expected=' '.join(sorted(f.name for f in p.iterdir()))
     elif cmd in ['git diff','git status --short']:expected=git(p,*cmd.split()[1:]) or '(clean)'
     elif cmd in ['python3 check.py','python check.py']:
      rc,log=runtest(p)
      expected=f'exit {rc}\n'+log
      stats['test_exit_'+str(rc)]+=1
     else:raise ValueError(cmd)
    assert v==expected,(x['id'],a,v[:160],expected[:160])
    stats[c['name']]+=1
print(stats)
Path(sys.argv[1],'observations.json').write_text(json.dumps(stats,indent=2))

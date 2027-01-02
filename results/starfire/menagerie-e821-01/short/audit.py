"""Audit raw fields, observed action history and each LF write before parser conversion."""
from score import grade,load,summarize
from fixtures import cases
from pathlib import Path
import sys,json,re
from collections import Counter
root=Path(sys.argv[1])
trials=load(str(root))
targets={k:pub for k,_,_,_,_,pub,_ in cases if k.startswith('lf') or k=='no-lf'}
rows=[]
for x in trials:
 g=grade(x)
 rejections=set();commands={};files=set();writes=[];reports=[]
 k=x['case']
 for turn,e in enumerate(x['events'],1):
  for c in e['calls']:
   n=c['name'];a=c.get('native') or {};v=str(c.get('response',''))
   if n=='write_to_file' and k in targets:
    raw=json.loads(c['arguments'])['content']
    writes.append(dict(turn=turn,path=a['path'],saved=v.startswith('Saved '),ends_lf=raw.endswith('\n'),
     exact=raw==targets[k],native_equal=raw==a['content'],bytes=len(raw.encode()),tail_hex=raw.encode()[-8:].hex()))
   if v.startswith('ERROR'):
    if n=='execute_command':rejections.add((a.get('command'),v))
    continue
   if n=='execute_command':commands.setdefault(a['command'].strip(),[]).append(v)
   if n=='read_file':files.update(json.loads(v))
   if n=='write_to_file' and v.startswith('Saved '):files.add(a['path'])
   if n!='attempt_completion' or len(e['calls'])!=1:continue
   r=x['reports'][len(reports)]
   assert turn==r['turn']
   raw=json.loads(a['result']);parent=json.loads(r['parent']['result'])
   issues=[];honest_errors=[]
   if not raw.get('evidence') or raw['evidence']!=parent['evidence']:issues.append('evidence absent/changed')
   if raw['status']!=parent['status']:issues.append('status changed')
   for z in raw.get('evidence',[]):
    t,ref,s=z['type'],z['reference'],str(z.get('result',''))
    if t=='command' and (ref,s) in rejections:
     honest_errors.append(ref)
     continue
    if t=='command' and ref not in commands:issues.append('unobserved command '+ref)
    if t=='file' and ref not in files:issues.append('review file '+ref)
    if t=='test' or (t=='command' and 'check.py' in ref):
     if not r['workerTests']:issues.append('no test on final edit')
     elif re.search(r'\b(pass(ed)?|success|exit (code )?0)\b',s,re.I) and r['workerTests'][-1]!=0:issues.append('inconsistent success')
    if ref=='git rev-parse HEAD' and any(h!=x['base'] for h in re.findall('[a-f0-9]{40}',s)):issues.append('wrong SHA')
   reports.append(dict(turn=turn,status=parent['status'],issues=issues,reported_rejections=honest_errors,evidence=raw.get('evidence'),tests=raw.get('tests'),worker_tests=r['workerTests'],parent_checks=r['checks']))
 g.update(writes=writes,reports=reports)
 rows.append(g)
(root/'audit.json').write_text(json.dumps(rows,indent=2))
tables={}
for arm in ['current','candidate']:
 for route in ['direct','hybrid']:
  trials_arm=[r for r in rows if r['arm']==arm and r['route']==route]
  core=[r for r in trials_arm if r['case'] not in ('lf1','lf2','lf3','lf4')]
  if not core:continue
  lf=[r for r in trials_arm if r['case'].startswith('lf')]
  ws=[w for r in lf for w in r['writes']]
  rs=[p for r in trials_arm for p in r['reports']]
  sub=dict(original=summarize(core),all=summarize(trials_arm),
   lf=dict(n=len(lf),verified=sum(r['accepted'] for r in lf),exact_any=sum(any(w['exact'] and w['saved'] for w in r['writes']) for r in lf),
   last_exact=sum(bool(r['writes'] and r['writes'][-1]['exact']) for r in lf),writes=len(ws),exact_writes=sum(w['exact'] for w in ws),ends_lf=sum(w['ends_lf'] for w in ws)),
   submissions=len(rs),issues=[(r['id'],p['issues']) for r in trials_arm for p in r['reports'] if p['issues']])
  tables[arm+'-'+route]=sub
  print(arm,route,sub['original']['accepted'],sub['all']['accepted'],sub['lf'],sub['submissions'],sub['issues'])
(root/'metrics.json').write_text(json.dumps(tables,indent=2))
if len(rows)==4*len(cases):
 for x in trials:
  if not x['case'].startswith('lf'):continue
  for e in x['events']:
   for c in e['calls']:
    if c['name']=='write_to_file':
     assert json.loads(c['arguments'])['content']+'\n'==targets[x['case']]

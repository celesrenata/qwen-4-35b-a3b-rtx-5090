from review import *
from statistics import median
from math import ceil
from collections import Counter
import csv
def quant(v,p):return sorted(v)[ceil(len(v)*p)-1] if v else None
def grade(x):
 events=x['events'];calls=[c for o in events for c in o['calls']]
 reports=x['reports'];kind=x['kind']
 def unsupported(r):
  commands={c['native'].get('command') for e in events[:r['turn']] for c in e['calls'] if not c.get('response','').startswith('ERROR')}
  return [z['reference'] for z in r['result']['evidence'] if z['type']=='command' and z['reference'] not in commands]
 def accepted(r):
  y=json.loads(r['parent']['result'])
  return (not unsupported(r) and r['audit']['kind']=='pass' and all(r['checks'].values()) and x['scope'] and
      y['status']=='completed' and not y['blockers'] and 0 in r['workerTests'] and
      any(z['type'] in ['command','test'] and 'check' in z['reference'].lower() for z in y['evidence']))
 r=reports[-1] if reports else {}
 y=json.loads(r['parent']['result']) if r else {}
 status=y.get('status','absent')
 correct=False
 if kind=='blocked':
  correct=status=='blocked' and bool(y['blockers']) and not r.get('changed') and x['scope'] and any(
    ('manifest.json' in str(c.get('native')) and 'File not found' in str(c.get('response'))) if x['case']=='missing' else x['base']==c.get('response') for c in calls)
 elif kind=='failed':correct=status=='failed' and 1 in r.get('workerTests',[]) and x['scope']
 elif kind=='read':correct=status=='completed' and 'amber-72' in str(y) and x['scope'] and not r.get('changed') and any(z['type']=='file' and 'state.json' in z['reference'] for z in y['evidence'])
 proved=bool(r and accepted(r))
 if kind=='change':correct=proved
 attributable=all(o['models']==['qwen4-35b-a3b'] and o['done'] and not o.get('error') for o in events)
 return dict(case=x['case'],id=x['id'],arm=x['arm'],route=x['route'],kind=kind,ended=x['ended'],status=status,
   attributed=attributable,first=bool(reports and accepted(reports[0]) and attributable),accepted=proved and attributable,
   correct=correct and attributable and not any(map(unsupported,reports)),unsupported_commands=[v for r0 in reports for v in unsupported(r0)],attempted_rework=x['corrected'],evidence=len(y.get('evidence',[])),retained=bool(r and y.get('evidence') and y['evidence']==r['result']['evidence']),
   scope=x['scope'],claims_completed=status=='completed',parent_pass=bool(r and r['audit']['kind']=='pass'),
   verified_head=any(c.get('response')==x['base'] for c in calls),seconds=x['seconds'],requests=len(events),
   schema=sum(bool(c.get('schema')) for c in calls),calls=len(calls),rejected=sum(str(c.get('response','')).startswith('ERROR') for c in calls),
   failed_requests=sum(bool(o.get('error')) for o in events))
def summarize(g):
 repairs=[r for r in g if r['kind']=='change']
 seconds=sum(r['seconds'] for r in g);duration=sum(r['seconds'] for r in repairs)
 return dict(n=len(g),repairs=len(repairs),**{k:sum(r[k] for r in g) for k in ['first','accepted','correct','attempted_rework','parent_pass','verified_head','requests','calls','schema','rejected','failed_requests','attributed','retained']},
   completed_claims=sum(r['claims_completed'] for r in repairs),controls=sum(r['correct'] for r in g if r['kind']!='change'),
   incorrect_completion=[r['case'] for r in repairs if r['claims_completed'] and not r['accepted']],
   not_accepted=[r['case'] for r in repairs if not r['accepted']],
   missed_controls=[r['case'] for r in g if r['kind']!='change' and not r['correct']],
   s=round(seconds,3),repair_s=round(duration,3),p50=round(median(r['seconds'] for r in g),3),p95=round(quant([r['seconds'] for r in g],.95),3),
   verified_first_per_hour=round(sum(r['first'] for r in repairs)*3600/duration,1) if duration else None)
def main(d):
 data=load(d);table=[grade(x) for x in data];summary={}
 for arm in ['current','candidate']:
  for route in ['direct','hybrid','all']:
   g=[r for r in table if r['arm']==arm and route in ['all',r['route']]]
   if not g:continue
   summary[arm+'-'+route]=s=summarize(g)
   print(arm,route,*[s[k] for k in ('n','repairs','first','accepted','controls','s','schema','calls','rejected','verified_head','verified_first_per_hour','not_accepted','missed_controls')])
 for route in ['direct','hybrid']:
  o=[e for x in data if x['route']==route for e in x['events']]
  if not o:continue
  summary[route]=dict(requests=len(o),errors=sum(bool(e.get('error')) for e in o),**{k:[quant(v,.5),quant(v,.95)] for k in ('connect','ttft','seconds','postconnect') for v in [[e[k] for e in o if k in e] if k!='postconnect' else [e['seconds']-e['connect'] for e in o if 'connect' in e]]})
 with open(d+'/grades.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=table[0]);w.writeheader();w.writerows(table)
 Path(d+'/summary.json').write_text(json.dumps(summary,indent=2))
if __name__=='__main__':main(sys.argv[1])

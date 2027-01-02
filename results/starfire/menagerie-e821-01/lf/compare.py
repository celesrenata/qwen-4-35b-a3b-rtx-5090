import sys,json,subprocess as sp
from pathlib import Path
from review import load
from score import grade,summarize
from statistics import median
dest=Path(sys.argv[1])
summary={}
def signature(x):
 return [(e.get('content'),[(c['name'],c['arguments'],c['response']) for c in e['calls']]) for e in x['events']]
for history in ['short','long']:
 runs={}
 for arm in ['fp32','fixed']:
  f=dest/(history+'-'+arm)
  for script in ['score','audit','observations','replay']:
   sp.run([sys.executable,'-B',script+'.py',str(f)],check=True)
  xs=load(str(f))
  assert len(xs)==17 and all(x['arm']==arm and x['route']==history for x in xs)
  runs[arm]=xs
  events=[e for x in xs for e in x['events']]
  grades=[grade(x) for x in xs]
  assert all(g['attributed'] for g in grades)
  reports=json.loads((f/'replay.json').read_text())
  audited=json.loads((f/'audit.json').read_text())
  rates={k:median(e['timings'][k] for e in events if e['timings'].get(k)) for k in ['prompt_per_second','predicted_per_second']}
  ns=[e['usage']['prompt_tokens'] for e in events]
  mib=[x['mib'] for x in xs]
  summary[f.name]=dict(**summarize(grades),**rates,prompt_tokens=[min(ns),max(ns)],process_mib=[min(mib),median(mib),max(mib)],
    reports=len(reports),strict=sum(p['strict'] for p in reports),unsupported=[(x['case'],r['issues']) for x in audited for r in x['reports'] if r['issues']],
    lf_verified=sum(r['accepted'] for r in grades if r['case'].startswith('lf')),
    reported_rejections=sum(len(p['reported_rejections']) for x in audited for p in x['reports']))
 paired=[]
 for x,y in zip(runs['fp32'],runs['fixed'],strict=True):
  assert (x['id'],x['case'],x['base'])==(y['id'],y['case'],y['base'])
  paired.append(dict(case=x['case'],actions_equal=signature(x)==signature(y),fp32=grade(x)['accepted'],fixed=grade(y)['accepted']))
 summary[history]=paired
(dest/'comparison.json').write_text(json.dumps(summary,indent=2))

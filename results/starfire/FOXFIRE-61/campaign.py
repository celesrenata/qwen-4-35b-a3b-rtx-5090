from common import *
import traceback
def proceed(phase,mode,event,deadline):
 if not mode:raise RuntimeError('holdout did not qualify')
 def run(label,arm,engine,lim=1800,res=40960,tag=''):
  name=arm+'-'+label+tag
  out=phase(name,lambda o:['bench.py',label,o,engine,res],mode if engine!=B else '',lim)
  if (out/'result.json').exists():
   r=json.load(open(out/'result.json'))
   event('metrics',name,{k:r[k] for k in ('correct','slots','n_ok','graded','indexed','status','wall_s') if k in r})
   return r
  return {}
 # Concurrent historical requests have separate answer traces from the synthetic gates.
 base=run('corpus6','og',B)
 core=run('corpus6','core',D/'updated')
 hist=run('corpus6','history',D/'enhanced')
 def accepted(v):
  return v.get('n_ok')==185 and v.get('graded',{}).get('needle')==10 and v['correct']>=max(148,base.get('correct',148))
 engine=D/'updated'
 if accepted(hist) and hist['correct']>core.get('correct',0) and hist['graded']['codeedit']>=base.get('graded',{}).get('codeedit',29):
  engine=D/'enhanced'
 chosen=core if engine.name=='updated' else hist
 write('decision.json',dict(candidate=engine.name,mode=mode,og=base,core=core,history=hist,corpus_pass=accepted(chosen)))
 event('selection',engine,accepted(chosen))
 for i in range(120):
  if Path('suite.ready').exists():break
  time.sleep(5)
 else:raise SystemExit('release plan absent')
 from release import execute
 execute(run,engine,phase,mode,event,deadline)

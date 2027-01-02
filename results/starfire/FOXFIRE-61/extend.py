from common import *
def more(go,engine,phase,mode,event,deadline):
 if deadline-time.monotonic()<7900:return
 for arm,e in [('og',B),('new',engine)]:
  phase(arm+'-tickets',lambda o:['independent.py',o,e,'normal'],mode if e!=B else '',800)
 # If recall was imperfect, evaluate the two pre-existing alternate excerpt lengths on a common,
 # disjoint set. Do not change the paired release candidate based on post-hoc data.
 results=[json.load(open(p)) for p in Path('runs').glob('new-e4_*[0-9]/result.json')]
 if len(results)!=5 or sum(x.get('slots',0) for x in results)!=720:return
 if sum(x.get('correct',0) for x in results)==720:return
 if deadline-time.monotonic()<10800:return
 for alt in (mode,'focused','context'):
  for cfg in ('e4_32768_12_25500_97281','e4_131072_12_123500_97281','e4_262144_12_250000_97281'):
   if deadline-time.monotonic()<8500:return
   out=phase('followup-'+alt+'-'+cfg,lambda o:['bench.py',cfg,o,engine,40960],alt,600)
   if (out/'result.json').exists():event('followup',alt,cfg,json.load(open(out/'result.json')))

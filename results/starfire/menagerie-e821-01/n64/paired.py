"""Pair by case and turn, excluding divergent suffixes from the matched timing analysis."""
from score import *
from pathlib import Path
import json,sys
dest=Path(sys.argv[1])
def action(e):
 return [e['content'],e.get('finish'),[(c['name'],c['arguments'],c.get('response')) for c in e['calls']]]
def stats(events):
 t=[e['timings'] for e in events]
 return dict(n=len(t),prompt=sum(e['prompt_n'] for e in t),cached=sum(e['cache_n'] for e in t),
  generated=sum(e['predicted_n'] for e in t),prefill=sum(e['prompt_n'] for e in t)*1000/sum(e['prompt_ms'] for e in t),
  decode=sum(e['predicted_n'] for e in t)*1000/sum(e['predicted_ms'] for e in t))
out={}
for history in ['short','long']:
 a,b=[load(dest/(history+'-'+k)) for k in ['fp32','fixed']]
 left=[];right=[];diff={}
 for x,y in zip(a,b,strict=True):
  assert x['case']==y['case'] and x['base']==y['base'] and x['id']==y['id']
  for i,(u,v) in enumerate(zip(x['events'],y['events'])):
   if action(u)!=action(v) or u['usage']!=v['usage']:
    diff[x['case']]=i+1
    break
   left.append(u);right.append(v)
  else:
   if len(x['events'])!=len(y['events']):diff[x['case']]=min(len(x['events']),len(y['events']))+1
 paired={}
 for event in ('prompt_per_second','predicted_per_second'):
  ratios=[v['timings'][event]/u['timings'][event]-1 for u,v in zip(left,right) if u['timings'][event] and v['timings'][event]]
  paired[event]=median(ratios)*100
 out[history]=dict(first_difference=diff,fp32=stats(left),packed=stats(right),paired_percent=paired)
 print(history,out[history])
for arm in ['fp32','fixed']:
 xs=sum([load(dest/(history+'-'+arm)) for history in ('short','long')],[])
 grades=[grade(x) for x in xs]
 s=summarize(grades)
 out[arm]=dict(summary=s,all_events=stats([e for x in xs for e in x['events']]),endings=Counter(x['ended'] for x in xs),
     verified_per_hour=s['accepted']*3600/s['repair_s'],all_task_hour=s['accepted']*3600/s['s'])
 print(arm,out[arm])
(dest/'paired.json').write_text(json.dumps(out,indent=2))

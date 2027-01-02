import json,csv
from collections import Counter
waves=list(csv.DictReader(open('waves.csv')))
items=list(map(json.loads,open('on.jsonl')))
ts=list(map(json.loads,open('trace.jsonl')))
assert len(waves)==21 and len(items)==len(ts)==336
assert all(w['peak']==w['correct']==w['parity']=='16' for w in waves)
assert sum(len(t['passes'])==2 for t in ts)==240 and all(len(t['passes'])==2 for t in ts if t['held'])
assert all(t['key']!='other' for t in ts)
print('timings available',sum('timings' in r for r in items))
print('scored finishes',Counter((r['trial'][0],r['finish']) for r in items if 'smoke' not in r['trial'] and not r['trial'].endswith('-0')))
for g in ('mixed','tools'):
 for a in 'AB':
  w=[float(r['wall']) for r in waves if r['mode'].startswith(a+'-'+g) and not r['mode'].endswith('-0')]
  print(g,a,'range',min(w),max(w))

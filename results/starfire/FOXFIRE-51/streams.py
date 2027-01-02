import json,statistics as st
for c in [4,8]:
 for arm in 'AB':
  rs=[x for i in '12' for x in map(json.loads,open(arm+i+'.jsonl')) if x['c']==c]
  first=[x for x in rs if x['warm']]
  timed=[x for x in rs if not x['warm']]
  print(c,arm,'first wave wall',st.mean(x['wall'] for x in first),'first post admission batch s',st.mean(min(x['first'].values()) for x in first),'timed',sum(x['count'] for x in timed)/sum(x['sec'] for x in timed),'wall',sum(x['wall'] for x in timed))

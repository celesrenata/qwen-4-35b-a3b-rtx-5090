import json,statistics
rows=json.load(open('scored.json'))
for arm in ('wide','half'):
 for e in ('off','low'):
  a=[r for r in rows if r['arm']==arm and r['effort']==e]
  print(arm,e,'correct / strict / hits / tokens')
  def count(v):return [sum(r[k] for r in v) for k in ('correct','strict','hits','tokens')]
  print('all',count(a))
  for t in ('multi','hop2','hop3','tool'):print(t,count([r for r in a if r['task']==t]))
  for k in (4,64,128,256):print(k,count([r for r in a if r['k']==k]))
  print('wrong',[r['name'] for r in a if not r['correct']])
for arm in ('wide','half'):
 a={r['name']:r for r in rows if r['arm']==arm}
 for metric in ('correct','strict'):
  for k in ('off','low'):
   print(arm,metric,k,'wins',[n for n in a if n.endswith(k) and a[n][metric] and not a[n.rsplit('-',1)[0]+('-off' if k=='low' else '-low')][metric]])

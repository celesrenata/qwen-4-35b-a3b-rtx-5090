import csv,statistics,json,collections
from pathlib import Path
def read(p):
 with open(p) as f:return list(csv.DictReader(f))
s=read('waves.csv')
r=read('requests.csv')
def total(v,k):return sum(float(x[k]) for x in v)
def pct(a,b):return round(100*(a/b-1),2)
for a in ('on','off'):
 for t in ('first','repeat'):
  v=[x for x in r if x['arm']==a and x['trial']==t]
  for kind in ('json','tool'):
   z=[x for x in v if x['kind']==kind]
   print(a,t,kind,len(z),int(total(z,'valid')),int(total(z,'correct')))
  print('misses',[(x['name'],x['value'][:70]) for x in v if x['correct']=='0'][:8])
  if t=='repeat':
   print('cache shortfall range',min(int(x['n'])-int(x['cached']) for x in v),max(int(x['n'])-int(x['cached']) for x in v))
 for k in ('4','64','256'):
  z=[x for x in r if x['arm']==a and x['k']==k]
  print(a,k,'input range',min(int(x['n']) for x in z),max(int(x['n']) for x in z),'accuracy',int(total(z,'correct')),len(z))
  for w in ('1','4','8','16'):
   q=[x for x in s if x['arm']==a and x['w']==w and x['k']==k]
   times=[statistics.mean(float(x['wall']) for x in q if x['trial']==t) for t in ('first','repeat')]
   print(w,*[round(y,3) for y in times],round(times[0]/times[1],2),'peaks',sorted({x['peak_output'] for x in q}))
for t in ('first','repeat'):
 v=[[x for x in s if x['arm']==a and x['trial']==t] for a in ('on','off')]
 for field in ('wall','out'):
  vals=[total(z,field) for z in v]
  print(t,field,vals,pct(*vals))
pairs=collections.defaultdict(dict)
for x in r:pairs[x['name']][x['arm'],x['trial']]=x
for a in ('on','off'):
 print(a,'value changes on repeat',sum(p[a,'first']['value']!=p[a,'repeat']['value'] for p in pairs.values()))
print('differing prompt counts',sum(p['on','first']['n']!=p['off','first']['n'] for p in pairs.values()))

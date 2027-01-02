from score import score,peak
from pathlib import Path
import statistics,json,collections,csv
v=[]
for arm in ['off','on']:
 data=[score(r) for r in map(json.loads,open('repeat/'+arm+'.jsonl'))]
 assert len(data)==120 and all(r['ok'] for r in data)
 probe=json.load(open('repeat/'+arm+'.probe'))
 print(arm,probe)
 print(arm,'correct',sum(r['correct'] for r in data),'of',len(data))
 for w in [1,4,8,16]:
  group=[r for r in data if r['w']==w]
  for trial in ('r1','r2','r3'):
   z=[r for r in group if r['trial']==trial]
   d=sum(r['latency'] for r in z)/2 if w==1 else max(r['end'] for r in z)-min(r['start'] for r in z)
   v.append(dict(arm=arm,w=w,trial=trial,wall=d,correct=sum(r['correct'] for r in z),output=sum(r['output'] for r in z),hit=sum(r['cached'] for r in z)/sum(r['n'] for r in z),peak=peak(z,'first','last')))
with open('warm.csv','w') as f:
 writer=csv.DictWriter(f,fieldnames=list(v[0]));writer.writeheader();writer.writerows(v)
for w in [1,4,8,16]:
 a,b=[[r['wall'] for r in v if r['w']==w and r['arm']==arm] for arm in ['on','off']]
 print(w,'median on/off',round(statistics.median(a),4),round(statistics.median(b),4),'delta%',round(100*(statistics.median(a)/statistics.median(b)-1),2),'paired',[round(100*(x/y-1),2) for x,y in zip(a,b)])
print('minimum cache fraction',min(r['hit'] for r in v))

"""Offline C exploration. D uses the fixed C choice. No cancellation or execution."""
import grade,sys,json,gzip
sys.path[:0]=['../S0.22-replay','../S0.20']
from policy import flag
def sweep(tag,limits):
 rows=grade.load(tag)
 inputs={x['id']:x['body'] for x in map(json.loads,gzip.open('../S0.21/'+tag+'-inputs.gz'))}
 low=[r for r in rows if r['arm']=='low']
 second={r['id']:r for r in rows if r['arm']=='focus'}
 selected=[r for r in low if flag(inputs[r['id']],r) in ('original','overflow','multiple')]
 for limit in limits:
  baseline=sum(r['ok'] for r in low)
  wall=sum(r['seconds'] for r in low)
  cost=win=loss=completed=0
  for r in selected:
   s=second[r['id']]
   cost+=min(s['seconds'],limit)
   if s['seconds']<=limit:
    completed+=1
    win+=s['ok']>r['ok'];loss+=s['ok']<r['ok']
  print(tag,limit,len(selected),completed,win,loss,baseline+win-loss,round(cost,2),round((baseline+win-loss)*3600/(wall+cost),1))
if __name__=='__main__':sweep('C',[0,1.75,2,2.5,3,4,5,5.5,6,7,8,10,30])

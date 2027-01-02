"""Predeclared before D. Grade reported second attempts at full observed cost."""
import grade,sys,json,gzip,collections,statistics as st,math
sys.path[:0]=['../S0.22-replay','../S0.20']
from policy import flag
def analyze(tag):
 rows=grade.load(tag)
 inputs={x['id']:x['body'] for x in map(json.loads,gzip.open('../S0.21/'+tag+'-inputs.gz'))}
 out=collections.defaultdict(list)
 errors=collections.Counter()
 for j in range(0,len(rows),2):
  a,b=sorted(rows[j:j+2],key=lambda r:r['arm'],reverse=True)
  assert a['arm']=='low' and b['arm']=='focus'
  reason=flag(inputs[a['id']],a) if a['kind']=='tool' else 'keep'
  if a['ok']!=b['ok']:errors['gain' if b['ok'] else 'loss',reason,a['kind'],a['finish_reason'],b['finish_reason']]+=1
  for name,use in [('low',False),('focus',True),('retry',reason in ('original','multiple','overflow'))]:
   r=b if use else a
   cost=r['seconds']+(a['seconds'] if name=='retry' and use else 0)
   out[name].append((r['ok'],cost,r['ok']-a['ok'],use))
 print(tag,errors)
 for name,data in out.items():
  passed,sec,diff,used=zip(*data)
  print(name,len(data),sum(passed),sum(used),diff.count(1),diff.count(-1),round(sum(sec),2),round(3600*sum(passed)/sum(sec),1))
 for pos in (0,1):
  for arm in ('low','focus'):
   group=[r for r in rows if r['arm']==arm and r['pos']==pos]
   print(pos,arm,len(group),sum(r['ok'] for r in group),sum(r['cached'] for r in group),round(st.mean(r['seconds'] for r in group),3))
if __name__=='__main__':analyze(sys.argv[1])

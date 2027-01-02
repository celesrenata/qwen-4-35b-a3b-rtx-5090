import json,statistics
runs=[[r for r in map(json.loads,open(n+'.jsonl')) if not r['warm']] for n in ('A1','B1','B2','A2')]
for c in (1,4):
 def speed(rows):
  w=[r for r in rows if r['c']==c]
  return sum(r['count'] for r in w)/sum(r['sec'] for r in w)
 a,b,d,e=runs
 print(c,speed(a+e),speed(b+d),100*(speed(b+d)/speed(a+e)-1),'pairs',100*(speed(b)/speed(a)-1),100*(speed(d)/speed(e)-1))

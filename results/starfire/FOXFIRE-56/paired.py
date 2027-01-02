import json,statistics
rows=list(map(json.loads,open('output.jsonl')))[1:]
a={r['name'].rsplit('-',1)[0]:r for r in rows if r['mode']=='adaptive'}
for effort in ('off','low','high','xhigh'):
 b={r['name'].rsplit('-',1)[0]:r for r in rows if r['mode']=='fixed' and r['name'].endswith('-'+effort)}
 keys=sorted(a.keys()&b.keys())
 if not keys:continue
 def pair(fn):
  x,y=[sum(fn(d[k]) for k in keys) for d in (a,b)]
  return round(100*(x/y-1),2)
 print(effort,len(keys),pair(lambda r:len(r['ids'])),pair(lambda r:r['elapsed']))

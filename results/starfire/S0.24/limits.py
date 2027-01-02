"""Retrospective, no actual cancellation. Timed-out response is graded as a miss."""
import json,statistics
rows=json.load(open('pairs.json'))
for tag in ('C','D','CD'):
 p=[r for r in rows if r['tag'] in tag]
 print(tag,'old vs final gain/loss',sum(r['final']>r['old'] for r in p),sum(r['final']<r['old'] for r in p))
 for limit in (1,2,3,5,10,30):
  sec=sum(r['cold']+min(r['extra'],limit) for r in p)
  ok=sum(r['final'] for r in p if r['extra']<=limit)
  print(tag,limit,ok,sum(r['extra']>limit for r in p),round(sec,2),round(ok*3600/sec,1))
print('retry median',statistics.median(r['extra'] for r in rows if r['used']),'longest four',sum(sorted(r['extra'] for r in rows)[-4:]))

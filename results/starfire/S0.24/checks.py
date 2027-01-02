from audit import *
import gzip
for mode in ['control','candidate']:
 rows=fetch(mode)
 assert len(rows)>=16
 assert all(a['end']<=b['start'] for a,b in zip(rows,rows[1:]))
 assert all(r['usage']['total_tokens']==r['pp']+r['usage']['completion_tokens']<=262144 for r in rows)
 samples=[list(map(float,l.split())) for l in open(mode+'.monitor')]
 assert samples[0][0]<=rows[0]['start'] and samples[-1][0]>=rows[-1]['end']-6
 assert max(s[3] for s in samples)<=1 and max(s[4] for s in samples)==0
 print(mode,len(rows),'elapsed',round(rows[-1]['end']-rows[0]['start'],2),'monitor',len(samples),'min free FB/BAR1',min(s[1] for s in samples),min(s[2] for s in samples))
 if mode=='candidate':
  for tag in 'CD':
   a=[r for r in rows if r['tag']==tag]
   assert len({r['id'] for r in a})==155
   calls=[r for r in a if r['arm']=='focus']
   print(tag,'elapsed',a[-1]['end']-a[0]['start'],'retries',len(calls),'median',st.median(r['dt'] for r in calls),'long retries',[(r['id'],round(r['dt'],2),r['usage']['completion_tokens']) for r in calls if r['dt']>5])
  with open('verified.jsonl','w') as f:
   for r in rows:print(json.dumps(r),file=f)

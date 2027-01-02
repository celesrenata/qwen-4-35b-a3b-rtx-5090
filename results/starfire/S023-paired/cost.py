"""Illustrative break-even for C. Exclude throughput claims on modeled rows."""
import grade,gzip,json,sys
sys.path[:0]=['../S0.22-replay','../S0.20']
from policy import flag
rows=grade.load('C')
meta={x['id']:x for x in map(json.loads,gzip.open('../S0.21/C-inputs.gz'))}
common={a[0]:int(a[5]) for a in [l.split() for l in list(open('boundaries.txt'))[1:]] if a[7]=='1'}
assert len(common)==145
seconds=extra=budget=0
base=wins=losses=selected=0
for i in range(0,len(rows),2):
 a,b=sorted(rows[i:i+2],key=lambda r:r['arm'],reverse=True)
 x=meta[a['id']]
 base+=a['ok']; seconds+=a['seconds']
 if flag(x['body'],a) not in ('original','overflow','multiple'):continue
 selected+=1
 wins+=b['ok']>a['ok'];losses+=b['ok']<a['ok']
 extra+=b['seconds']
 budget+=common[a['id']]
limit=seconds*(wins-losses)/base
print('baseline sec',seconds,'passes',base,'retry count',selected,'wins/losses',wins,losses,'extra seconds',extra)
print('break-even extra seconds',limit,'must save seconds',extra-limit,'eligible prompt tokens',budget)
for rate in (25000,29000,32000):
 print('assumed cold PP tok/s',rate,'seconds potentially avoidable',budget/rate,'max overhead/retry ms',round((budget/rate-extra+limit)*1000/selected,1))

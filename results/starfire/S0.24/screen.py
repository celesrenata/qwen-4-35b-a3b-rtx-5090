from audit import *
import gzip,types
sys.path.insert(0,'../S0.19')
from grader import case,t
ref=fetch('control')[:16];alt=fetch('candidate')[:16]
assert len(ref)==len(alt)==16
ids={x['id'] for x in ref}
cases={}
for s,i,b in map(json.loads,gzip.open('../S0.19/inputs.gz')):
 if s!='a' or i not in ids:continue
 m=b['messages'];notes=[l for a in m if a['role']=='tool' for l in a['content'].splitlines() if re.match('^# [A-Z_-]+: ',l)]
 c=case(i,m[-1]['content'],notes,(len(m)-2)//4,2000)
 c.truth['source']='\n'.join(x['content'] for x in m if x['role']=='tool')
 cases[i]=c
def exact(r):return r['finish_reason'],[z['function'] for z in r['tool_calls'] or []]
def good(r):return int(t.score(cases[r['id']],r)['items'][0]['score'])
for a,b in zip(ref,alt):
 assert all(a[k]==b[k] for k in ['id','arm','pin','pp'])
 print(a['id'],a['arm'],a['pin'],a['cache'],b['cache'],round(a['dt'],3),round(b['dt'],3),good(a),good(b),exact(a)==exact(b))
for pin in (False,True):
 for name,group in [('control',ref),('candidate',alt)]:
  items=[x for x in group if x['pin']==pin and x['arm']=='focus']
  print(name,pin,sum(x['cache'] for x in items),sum(x['pp'] for x in items),sum(map(good,items)),round(sum(x['dt'] for x in items),3))

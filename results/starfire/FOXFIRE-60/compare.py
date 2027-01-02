from observations import read
from collections import defaultdict,Counter
import statistics as st,csv,json
def records(f):return list(csv.DictReader(open(f+'.csv')))
v=records('requests');waves=records('waves')
m=records('matrix')
traces={(x['mode'],x['ledger']):x for x in read('trace.jsonl')}
def key(x):return tuple(x[k] for k in ['effort','k','w','group','kind'])
def src(x):return traces[x['mode'],x['name'].removeprefix('all-')]
def same(x,y):
 a,b=src(x),src(y)
 return (a['key'],a['n'],a['ids'])==(b['key'],b['n'],b['ids'])
def total(rows,k):return sum(int(x[k]) for x in rows)
by=defaultdict(list)
for r in v:by[key(r),r['arm'],r['name']].append(r)
for a in 'BCDF':
 for kind in ['json','tool']:
  z=[r for r in v if r['arm']==a and r['kind']==kind]
  eq=0
  for x in z:
   controls=by[key(x),'B',x['name']]
   assert controls
   eq+=all(same(x,y) for y in controls)
  print(a,kind,len(z),'valid',total(z,'valid'),'correct',total(z,'correct'),'parity vs B',eq,'tokens',total(z,'output'),'reuse',round(100*total(z,'cached')/total(z,'prompt'),6))
print('incorrect',Counter((r['name'],r['effort'],r['arm']) for r in v if r['correct']!='1'))
print('overlap shortfall',Counter((r['mode'].split('-')[0],r['mode'].split('-')[1]) for r in waves if int(r['peak'])!=int(r['mode'].split('-')[3])))
out=[]
for x in m:
 if x['arm']!='F':continue
 ref={r['arm']:r for r in m if key(r)==key(x)}
 assert 'B' in ref
 rec=dict(zip(['effort','k','w','group','kind'],key(x)))
 for a in 'BCDF':
  rec[a]=float(ref[a]['median']) if a in ref else None
 rec.update(n=x['n'],p95=x['p95'],wait=x['wait'],pctB=round(100*(rec['F']/rec['B']-1),2),reuse=x['reuse'])
 out.append(rec)
 if x['k']=='256' and x['w']=='16':print(*rec.values())
assert len(out)==97
with open('changes.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
for width in ['1','4','8','16']:
 for kind in ['json','tool']:
  sub=[x for x in out if x['w']==width and x['kind']==kind and x['group']!='tools']
  print(width,kind,'median delta vs B',round(st.median(x['pctB'] for x in sub),2),'lower',sum(x['pctB']<0 for x in sub),'of',len(sub))

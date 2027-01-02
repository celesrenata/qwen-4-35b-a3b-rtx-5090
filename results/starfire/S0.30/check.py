from analyze import *
import csv,math
levels=[1,4,16,32,64,128,256]
cs=[1,4,8,16]
keys=[(k,c,r) for k in levels for c in cs for r in range(3 if c==1 else 1)]
def validate(name):
 d=read(name)
 assert sorted(d)==keys
 for (k,c,r),a in d.items():
  assert a['limit']==192 and len(a['pp'])==len(a['ids'])==len(a['done'])==len(a['admission_tokens'])==c
  assert min(a['last'].values())>=max(a['first'].values())
  assert a['count']==sum(map(len,a['ids']))-sum(a['admission_tokens'])==sum(x[2] for x in a['events'])
  assert all(1<=len(x)<=192 for x in a['ids'])
  assert math.isclose(a['tps'],a['count']/a['sec'])
 return d
b,a=map(validate,sys.argv[1:3])
with open('matrix.csv','w') as out:
 w=csv.writer(out)
 w.writerow(['input','streams','waves','exact_sequences','sequences','stock_tps','index_tps','delta_pct','stock_wall_s','index_wall_s','stock_prefill_s','index_prefill_s','stock_generated','index_generated'])
 for k in levels:
  for c in cs:
   g=[i for i in keys if i[:2]==(k,c)]
   assert all(b[i]['prompt_hash']==a[i]['prompt_hash'] for i in g)
   n=sum(x==y for i in g for x,y in zip(b[i]['ids'],a[i]['ids']))
   u,v=([f[i] for i in g] for f in [b,a])
   x,y=speed(u),speed(v)
   w.writerow([1024*k,c,len(g),n,len(g)*c,*[round(t,4) for t in [x,y,100*(y/x-1),*[sum(z['wall'] for z in l) for l in [u,v]],*[sum(sum(z['pp']) for z in l)/1000 for l in [u,v]]]],*[sum(sum(map(len,z['ids'])) for z in l) for l in [u,v]]])
compare(*sys.argv[1:3])

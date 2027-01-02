from pathlib import Path
import json,csv,math,statistics as st,sys,re
arms=['stock','adapt']
labels=['cold','transition','warm']
sizes=[1,4,16,32,64,128,256]
streams=[1,4,8,16]
def get(k,c):
 data=[]
 for arm in arms:
  pre=f'{arm}_{k}_{c}'
  if not Path(pre+'.ok').exists():return []
  a=[json.loads(l) for l in open(pre+'.jsonl')]
  assert len(a)==3
  txt=Path(pre+'.log').read_text()
  if 'sf31: warm ' in txt:
   t,v=txt.split('sf31: warm ',1)
   txt=t.replace('captured the batch','preloaded the batch')+v
  blocks=txt.split('KV ledger: admitted 0 of 16 slots')[1:-1]
  assert len(blocks)==3,(pre,len(blocks))
  ready=float(Path(pre+'.load').read_text())
  for j,x in enumerate(a):
   assert x['rep']==j and x['c']==c and x['k']==k and len(x['ids'])==len(x['done'])==len(x['pp'])==c
   assert x['count']==sum(e[2] for e in x['events'])==sum(map(len,x['ids']))-sum(x['admission_tokens'])
   assert math.isclose(x['tps'],x['count']/x['sec'])
   assert x['prompt_hash']==a[0]['prompt_hash']
   x['batch']=blocks[j].count('captured the batch')
   x['captures']=blocks[j].count('captured')
   x['load']=ready
   x['pp_s']=sum(x['pp'])/1000
   x['total']=x['wall']+(ready if j==0 else 0)
   x['ttft']=x['wall']-x['sec']+max(x['first'].values())
   x['accepted']=sum(m[0] for m in x['done'].values())
   x['offered']=sum(m[1] for m in x['done'].values())
  data.append(a)
 assert data[0][0]['prompt_hash']==data[1][0]['prompt_hash']
 return data
def pool(a):
 return sum(v['count'] for v in a)/sum(v['sec'] for v in a)
def compare(a,b):return 100*(b/a-1)
if __name__=='__main__':
 d={(k,c):v for k in sizes for c in streams if (v:=get(k,c))}
 print('pairs',len(d))
 if not d:sys.exit()
 fields=['tps','count','sec','wall','load','total','pp_s','batch','captures','accepted','offered']
 with open('matrix.csv','w') as f:
  w=csv.writer(f)
  w.writerow(['input','streams','state','exact','delta_pct']+[arm+'_'+field for arm in arms for field in fields])
  for j,state in enumerate(labels):
   matches=0;cells=0
   for k in sizes:
    line=[]
    for c in streams:
     if (k,c) not in d:continue
     a,b=[z[j] for z in d[k,c]]
     eq=sum(x==y for x,y in zip(a['ids'],b['ids']))
     matches+=eq;cells+=c
     x=a['tps'];y=b['tps']
     w.writerow([k*1024,c,state,eq,round(compare(x,y),4)]+[round(z[field],5) for z in [a,b] for field in fields])
     line.append(f"{c}={x:.1f}/{y:.1f} {compare(x,y):+.1f}%")
    if line and j!=1:print(k,' | '.join(line))
   print(state,'exact',matches,'/',cells)
   for arm in range(2):
    rows=[z[arm][j] for z in d.values()]
    totals=[round(sum(x[t] for x in rows),3) for t in ['sec','wall','total','pp_s','batch','captures','count']]
    print(arms[arm],round(pool(rows),2),totals,'load avg',round(st.mean(x['load'] for x in rows),3),'by stream',*[round(pool(y),2) for c in streams if (y:=[x for x in rows if x['c']==c])])
 print('per-arm inputs',3*sum(k*1024*c for k,c in d),'repeat drift',*[sum(a[arm][0]['ids']!=a[arm][j]['ids'] for a in d.values() for j in (1,2)) for arm in range(2)])


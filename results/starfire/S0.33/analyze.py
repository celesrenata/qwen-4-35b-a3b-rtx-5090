from driver import *
import csv,statistics as st
sizes=[1,4,16,32,64,128,256]
cs=[1,4,8,16]
def read(n):
 a=rows(n)
 txt=Path(n+'.log').read_text()
 if 'sf31: warm' in txt:
  start,txt2=txt.split('sf31: warm',1)
  txt=start.replace('captured the batch','preloaded the batch')+txt2
 blocks=__import__('re').split(r'KV ledger: admitted 0 of [0-9]+ slots',txt)[1:-1]
 assert len(blocks)==len(a),(n,len(blocks),len(a))
 for x,s in zip(a,blocks):
  assert x['count']==sum(z[2] for z in x['events'])==sum(map(len,x['ids']))-sum(x['admission_tokens'])
  assert x['count']>0 and min(x['last'].values())>=max(x['first'].values())
  x['batch']=s.count('captured the batch')
  x['captures']=s.count('captured')
  x['pp_s']=sum(x['pp'])/1000
  x['accepted']=sum(z[0] for z in x['done'].values())
  x['offered']=sum(z[1] for z in x['done'].values())
  x['windows']=sum(z[2] for z in x['done'].values())
 return [x for x in a if not x['warm']]
def gain(x,y):return round(100*(y/x-1),2)
if __name__=='__main__':
 arms=sys.argv[1:] or ['stock','s32','s33']
 fields=['count','sec','wall','batch','captures','pp_s','accepted','offered','windows']
 d={};bad=0;matched=0
 for c in cs:
  if not all(Path(f'{n}_{c}.ok').exists() for n in arms):continue
  sets=[read(f'{n}_{c}') for n in arms]
  for k in sizes:
   cell=[[x for x in a if x['k']==k] for a in sets]
   if not cell[0]:continue
   assert all(len(x)==2 and x[0]['prompt_hash']==x[1]['prompt_hash'] and x[0]['c']==c for x in cell)
   matched+=2*c
   diff=[compare(cell[0],b) for b in cell]
   bad+=sum(diff)
   if any(diff):print('DIFFERENCE',k,c,diff)
   d[k,c]=cell
 if not d:sys.exit()
 with open('matrix.csv','w') as out:
  w=csv.writer(out)
  w.writerow(['input','streams','stock_delta_pct','s32_delta_pct']+[n+'_'+f for n in arms for f in ['tps','rep0','rep1']+fields])
  for k in sizes:
   line=[]
   for c in cs:
    if (k,c) not in d:continue
    cell=d[k,c]
    x=[speed(y) for y in cell]
    line.append(str(c)+'='+'/'.join(str(round(t,1)) for t in x))
    w.writerow([1024*k,c,gain(x[0],x[-1]),gain(x[1],x[-1])]+[round(t,5) for a in cell for t in [speed(a),a[0]['tps'],a[1]['tps']]+[sum(z[f] for z in a) for f in fields]])
   print(k,' '.join(line))
 print('sequences per arm',matched,'mismatches vs stock',bad)
 for i,n in enumerate(arms):
  a=[z for row in d.values() for z in row[i]]
  print(n,'aggregate',round(speed(a),2),'by stream',*[round(speed(y),2) for c in cs if (y:=[x for x in a if x['c']==c])])
  print('inputs',sum(x['k']*1024*x['c'] for x in a),*[(f,round(sum(z[f] for z in a),3)) for f in fields])
 for i in [0,1]:
  g=[gain(speed(x[i]),speed(x[-1])) for x in d.values()]
  print('vs',arms[i],'wins',sum(x>0 for x in g),'median',st.median(g),'min',min(g),'max',max(g))


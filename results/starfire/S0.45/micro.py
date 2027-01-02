import collections,statistics,math
def choose():
 d=collections.defaultdict(list)
 for line in open('moe.log'):
  if line.startswith('SF45 ') and 'exact' not in line:
   _,n,k,m,t=line.split()
   d[int(n),int(k),int(m)].append(float(t))
 assert len(d)==120 and all(len(x)==2 and min(x)>0 for x in d.values())
 modes=[]
 with open('micro.csv','x') as f:
  print('rows,clustered,base_us,twin_us,quad_us,tri_us',file=f)
  for low in (True,False):
   times=[]
   for n,k in sorted({(n,k) for n,k,m in d if (n<=8)==low}):
    v=[statistics.mean(d[n,k,m]) for m in range(4)]
    print(n,k,*v,file=f,sep=',')
    if n>=3 and n<=24:times.append(v)
   ratios=[statistics.geometric_mean(v[m]/v[0] for v in times) for m in range(4)]
   best=min(range(4),key=ratios.__getitem__)
   print('low' if low else 'mid',ratios,'best',best)
   modes.append(best)
 if modes==[0,0]:
  print('No microbench winner, screening Twin45 as negative control')
  modes=[1,1]
 return modes

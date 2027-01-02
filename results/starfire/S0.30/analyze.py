import json,sys,collections,statistics as st
def read(name):
 d={}
 for f in name.split('+'):
  for l in open(f+'.jsonl'):
   a=json.loads(l)
   if a['warm']:continue
   key=a['k'],a['c'],a['r']
   assert key not in d
   d[key]=a
 return d
def speed(rows):return sum(x['count'] for x in rows)/sum(x['sec'] for x in rows)
def compare(base,name):
 b=read(base);a=read(name)
 keys=sorted(set(a)&set(b))
 if not keys:return
 mism=[];n=0
 for key in keys:
  u,v=b[key],a[key]
  assert u['prompt_hash']==v['prompt_hash'] and len(u['ids'])==len(v['ids'])==key[1]
  for s,(t,w) in enumerate(zip(u['ids'],v['ids'])):
   n+=1
   if t!=w:mism.append((key,s,next((j for j,(i,h) in enumerate(zip(t,w)) if i!=h),min(len(t),len(w)))))
 print(name,len(keys),'waves',n-len(mism),'/',n,'exact',mism[:2])
 for k in sorted(set(i[0] for i in keys))+([0] if len(keys)>12 else []):
  line=[]
  for c in [1,4,8,16]:
   g=[i for i in keys if (not k or i[0]==k) and i[1]==c]
   if not g:continue
   x,y=[speed([f[i] for i in g]) for f in [b,a]]
   line.append(f'{x:.1f}/{y:.1f} {100*(y/x-1):+.2f}%')
  print(k,' | '.join(line))
 if len(keys)>12:
  for f in [b,a]:
   rows=[f[i] for i in keys]
   print('decode %.2f wall %.2f cold %.1f inputs %d tokens %d'%(speed(rows),sum(x['wall'] for x in rows),sum(x['k']*1024*x['c'] for x in rows)*1000/sum(sum(x['pp']) for x in rows),sum(x['k']*1024*x['c'] for x in rows),sum(x['count'] for x in rows)))
if __name__=='__main__':
 for name in sys.argv[2:]:compare(sys.argv[1],name)

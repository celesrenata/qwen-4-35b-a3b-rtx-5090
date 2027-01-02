from analyze import *
def summary(names):
 data=[read(n) for n in names]
 for n,x in zip(names,data):
  assert all(len(r['ids'])==r['c']==len(r['done']) for r in x)
  a=json.loads(Path(n+'.args').read_text())
  log=Path(n+'.log').read_text()
  print(n,'resident' if 'zero-doorbell graph' in log else 'fallback',a[a.index('--expert-cache')+1],a[a.index('--slot-contexts')+1],'diff',compare(data[0],x),'nseq',sum(r['c'] for r in x))
  print('by C',[(c,round(speed(p),1)) for c in cs if (p:=[r for r in x if r['c']==c])])
  print('by K',[(k,round(speed(p),1)) for k in sizes if (p:=[r for r in x if r['k']==k])])
  print('pooled',round(speed(x),2),'accepted/offered/windows',*[sum(r[q] for r in x) for q in ('accepted','offered','windows')],'captures',sum(r['captures'] for r in x))
if __name__=='__main__':
 if len(sys.argv)>1:summary(sys.argv[1:])
 else:
  for c in cs:
   arms=[n+'_'+str(c) for n in ['stock','s32','s33']]
   if all(Path(n+'.ok').exists() for n in arms):summary(arms)

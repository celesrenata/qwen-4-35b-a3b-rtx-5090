from analyze import *
base=rows('gbase')
for phase,cases in [('34',['gbase','chain','norm','both']),('35',['gbase','cost35','guard35'])]:
 with open('../S0.'+phase+'/results.txt','w') as f:
  print('variant C1 C4 C8 C16 pooled delta_pct mismatch_all mismatch_measured accepted offered windows',file=f)
  for n in cases:
   if not Path(n+'.ok').is_file():continue
   x=read(n)
   ref=read('gbase')
   assert len(x)==12 and sum(r['c'] for r in x)==87
   assert all(len(r['ids'])==r['c'] for r in rows(n))
   print(n,*[round(speed([r for r in x if r['c']==c]),2) for c in cs], round(speed(x),2),gain(speed(ref),speed(x)),compare(base,rows(n)),compare(ref,x),*[sum(r[k] for r in x) for k in ('accepted','offered','windows')],file=f)

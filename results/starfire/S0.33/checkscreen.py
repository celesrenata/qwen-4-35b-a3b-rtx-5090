from analyze import *
names=['screen_'+m for m in 's32 base direct group slim pf cut65 cut85 cut120 cut145 cost'.split()]
print('case mismatch C1 C4 C8 C16 pooled offered accepted windows captures')
for n in names:
 if not Path(n+'.ok').exists():continue
 a=read(n);b=read(names[0])
 print(n,compare(a,b),*[round(speed(r),1) for c in [1,4,8,16,0] if (r:=[x for x in a if not c or x['c']==c])],*[sum(x[key] for x in a) for key in ['offered','accepted','windows','captures']])

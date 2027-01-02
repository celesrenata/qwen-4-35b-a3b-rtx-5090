from driver import *
names=sys.argv[1:] or ['screen_'+m for m in ['s32','base','direct','group','slim','pf']]
for n in names:
 if not Path(n+'.ok').exists():continue
 a=rows(n);b=rows(names[0])
 d=[v for v in a if not v['warm']]
 print(n,compare(a,b),*[round(speed(r),1) for c in [1,4,8,16,0] if (r:=[x for x in d if not c or x['c']==c])])


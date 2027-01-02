from compare import read,ref
import glob,os
from pathlib import Path
def rate(r):
 return round(sum(x['n'] for x in r)*1000/sum(x['ms'] for x in r),2)
for k in ['stock','off','fusion','capture','w8','dmshort','bfshort']+['w'+str(i) for i in range(2,8)]+['s0.65','s1.35','s1.75','best','control','verifycap']:
 if not Path(k+'.jsonl').exists():continue
 try:r=read(k)
 except Exception:continue
 if not r:continue
 print(k,len(r),rate(r),rate([x for x in r if x['j']<16]),rate([x for x in r if x['j']>=16]),int(sum(x['keep'] for x in r)),int(sum(x['offered'] for x in r)),sum(x['ids']!=ref[x['j']] for x in r))


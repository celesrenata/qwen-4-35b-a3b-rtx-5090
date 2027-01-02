"""Offline attribution. Each row is a full-vocabulary, teacher-forced next-token distribution."""
import csv, hashlib, sys
from pathlib import Path
import numpy as np
from collect import cases
data,fixtures=map(Path,sys.argv[1:3])
dtype=np.dtype([('pos','<i8'),('target','<i4'),('lp','<f4',(248320,))])
names=['fp1','round1','byte1','fp2','round2','byte2']
pairs=[('fp1','byte1'),('round1','byte1'),('fp2','byte2'),('round2','byte2'),('fp1','fp2'),('fp1','byte2')]
watch='watch' in sys.argv[3:]
prefix='watch-' if watch else ''
plan=list(cases(fixtures,watch))
pos=np.array([p+i for _,p,_ in plan for i in range(64)])
target=np.array([x for _,_,tokens in plan for x in tokens[-64:]])
raw={}
with open(prefix+'scores.sha256','w') as hashes:
    for name in names:
        f=data/(prefix+name+'.bin')
        with f.open('rb') as stream:
            print(hashlib.file_digest(stream,'sha256').hexdigest(),f.name,file=hashes)
        r=np.memmap(f,dtype=dtype,mode='r')
        if not (np.array_equal(r['pos'],pos) and np.array_equal(r['target'],target)):
            raise ValueError(f)
        raw[name]=r['lp']
with open(prefix+'rows.csv','w',newline='') as out:
    w=csv.writer(out)
    w.writerow('fixture start pos target reference candidate exact ref_pick cand_pick kl delta_nll'.split())
    for i,t in enumerate(target):
        label,start,_=plan[i//64]
        lp={k:v[i].astype(np.float64) for k,v in raw.items()}
        prob={k:np.exp(v) for k,v in lp.items()}
        mass={k:v.sum() for k,v in prob.items()}
        if not all(np.isfinite(x).all() and abs(mass[k]-1)<1e-4 for k,x in lp.items()):
            raise ValueError(i)
        picks={k:v.argmax() for k,v in lp.items()}
        for a,b in pairs:
            exact=np.array_equal(raw[a][i].view('u4'),raw[b][i].view('u4'))
            kl=0 if exact else ((prob[a]*(lp[a]-lp[b])).sum()/mass[a]+np.log(mass[b]/mass[a]))
            w.writerow([label,start,pos[i],t,a,b,int(exact),picks[a],picks[b],kl,lp[a][t]-lp[b][t]])

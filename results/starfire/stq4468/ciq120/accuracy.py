"""Check exact targets and compare full-vocabulary teacher-forced distributions."""
import json,sys
from pathlib import Path
import numpy as np
root,fixture=map(Path,sys.argv[1:3])
positions=[2016,2047,4096,8192] if len(sys.argv)>3 and sys.argv[3]=='watch' else [1024,2051,4099,8193,16384]
ids=[int(v) for line in fixture.read_text().splitlines() for v in line.split(',')]
expected=np.array([pos+i for pos in positions for i in range(64)])
targets=np.asarray(ids)[expected+1]
def read(arm):
    file=root/(arm+'.bin')
    size=file.stat().st_size
    width,rem=divmod(size,len(expected))
    assert not rem and width==12+4*248320
    vocab=(width-12)//4
    x=np.memmap(file,dtype=[('pos','<i8'),('target','<i4'),('lp','<f4',(vocab,))],mode='r')
    assert np.array_equal(x['pos'],expected) and np.array_equal(x['target'],targets)
    return x['lp']
watch=len(sys.argv)>3 and sys.argv[3]=='watch'
a=read('watch-fp32' if watch else 'fp32')
for arm in (['watch-x1','watch-x2'] if watch else ['x1','x2','repeat']):
    b=read(arm)
    assert a.shape==b.shape
    rows=[]
    for i,(p,q) in enumerate(zip(a,b)):
        assert np.isfinite(p).all() and np.isfinite(q).all()
        p,q=p.astype(float),q.astype(float)
        pa,pb=np.exp(p),np.exp(q)
        assert abs(pa.sum()-1)<1e-4 and abs(pb.sum()-1)<1e-4
        mass=pa.sum()
        pa/=mass
        d=p-q
        kl=pa@d+np.log(pb.sum())-np.log(mass)
        rows.append([int(expected[i]),int(targets[i]),int(p.argmax()),int(q.argmax()),float(kl),float(d[targets[i]]),bool(np.array_equal(p,q))])
    Path(arm+'.json').write_text(json.dumps(rows))
    for j,pos in enumerate(positions+['all']):
        r=rows[64*j:64*(j+1)] if pos!='all' else rows
        print(arm,pos,len(r),sum(x[2]==x[3] for x in r),sum(x[6] for x in r),np.mean([x[4] for x in r]),np.exp(np.mean([x[5] for x in r])))

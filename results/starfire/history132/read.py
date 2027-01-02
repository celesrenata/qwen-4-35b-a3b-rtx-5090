from pathlib import Path
import numpy as np,json,sys,hashlib
assert __debug__
dtype=np.dtype([(x,'<i4') for x in 'pos first row n token ps blocks index'.split()]+[('keys','<f4',(2,128)),('tail','<f4',384),('pair','<f4',2)])
def get(root,arm):
    f=root/arm/'3.keys'
    nf=int(np.fromfile(f,'<i4',1)[0])
    z=np.fromfile(f,dtype,nf,offset=4)
    sc=np.fromfile(f,'<f4',offset=4+nf*dtype.itemsize).reshape(-1,65000)[:,:64545]
    raw=np.memmap(root/arm/'3.bin',mode='r',dtype='<i4').reshape(-1,2572)
    rows=raw[z['index']]
    assert np.all(z['pos']==rows[:,0])
    r=z[z['pos']==258179]
    assert np.array_equal(r['pair'],sc[:,[1895,64543]])
    return z,sc,rows
def digest(a):return hashlib.sha256(a.tobytes()).hexdigest()[:12]
if __name__=='__main__':
 root=Path(sys.argv[1])/'bench'
 for f in sorted(root.glob('*/3.keys')):
    a=f.parent.name
    z,sc,rows=get(root,a)
    print(a)
    for j,(x,s,y) in enumerate(zip(z[z['pos']==258179],sc,rows[z['pos']==258179])):
        print(x['row'],x['token'],*(digest(k) for k in x['keys']),digest(y[-512:]),[float(v) for v in x['pair']],[(int((s>v).sum()+1),int((s==v).sum())) for v in x['pair']])

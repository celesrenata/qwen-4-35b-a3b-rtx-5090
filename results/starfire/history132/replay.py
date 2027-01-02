"""Replay the four-head FP32 reduction from the saved query and pooled vectors."""
from read import *
import ctypes
fma=ctypes.CDLL(None).fmaf
fma.argtypes=[ctypes.c_float]*3
fma.restype=ctypes.c_float
def score(key,query):
    prod=np.empty((4,32),np.float32)
    for h in range(4):
        for i in range(32):
            k=key[i*4:i*4+4]
            q=query[h*128+i*4:h*128+i*4+4]
            v=k[1]*q[1]
            for j in [0,2,3]:v=fma(k[j],q[j],v)
            prod[h,i]=v
    for b in [16,8,4,2,1]:prod+=prod[:,np.arange(32)^b]
    return np.add.accumulate(np.maximum(prod[:,0],np.float32(0)))[-1]
if __name__=='__main__':
 for path in sorted(Path('evidence').glob('*_*.npz')):
    if '-' in path.name:continue
    a=np.load(path)
    z=a['focus'];x=z['pos']==258179
    k=z[x][-1]['keys']
    q=a['rows'][x][-1,-512:].view('f4')
    pair=z[x][-1]['pair']
    print(path.stem, pair, np.array([score(key,q) for key in k])-pair)

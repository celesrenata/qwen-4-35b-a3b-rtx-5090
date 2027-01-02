from bridge import load_class,W
import os,torch as t,numpy as np,json,sys,time,statistics as st
bf=t.bfloat16
def vocab():
 def view(dtype,off,shape):return np.memmap('/proc/self/fd/8',mode='c',dtype=dtype,offset=off,shape=shape)
 q=view('i1',18278776832,(248320,64,34))
 h=view('i1',33508294656,(248320,2048))
 s=view('<f4',33508294656+508559360,(248320,1))
 E=t.empty((248320,2048),dtype=bf);H=t.empty_like(E)
 for j in range(0,len(q),4096):
  sl=slice(j,j+4096)
  block=q[sl]
  E[sl]=(t.from_numpy(block[:,:,2:]).float()*t.from_numpy(block[:,:,:2].view('<f2')).float()).flatten(1)
  H[sl]=t.from_numpy(h[sl]).float()*t.from_numpy(s[sl])
 assert t.isfinite(E).all() and t.isfinite(H).all()
 print('vocab rms',E.float().square().mean().sqrt().item(),H.float().square().mean().sqrt().item(),file=sys.stderr,flush=True)
 return E.cuda(),H.cuda()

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
 print('vocab rms',E.float().square().mean().sqrt().item(),H.float().square().mean().sqrt().item(),flush=True)
 return E.cuda(),H.cuda()
def tensors(j):
 d=W/'captures'/str(j)
 a,n,_=json.loads((d/'case.json').read_text())
 assert 3<=n<=2048
 def read(k,l,*sh):
  v=t.from_numpy(np.fromfile(d/(k+str(l)+'.f32'),dtype='<f4')).reshape(*sh)
  assert t.isfinite(v).all() and v.abs().max()>0,(j,k,l)
  return v.cuda()
 q=[23,27,31,35,39]
 g=[34,38]
 def pools(k):return {l:read(k,l,n,2,256).to(bf) for l in q}
 slots=t.arange(2048,device='cuda',dtype=t.int32)[None];slots[:,n:]=0
 return dict(anc_tok=t.tensor([a],device='cuda'),anc_pos=t.tensor([n],device='cuda'),valid_prev=t.ones(1,dtype=t.bool,device='cuda'),
  h_prev=read('head',39,1,2048).to(bf),aux_prev=t.stack([read('mix',l,3,2048)[-1] for l in (20,24,28,32,36)])[None].to(bf),
  qsa_k_pools=pools('key'),qsa_v_pools=pools('value'),qsa_sel_slots={l:slots for l in q},qsa_sel_cnts={l:t.tensor([n],device='cuda',dtype=t.int32) for l in q},
  gdn_ssm_pools={l:read('state',l,128,32,128).permute(1,2,0).contiguous()[None] for l in g},gdn_mamba_slots=None,
  gdn_bnd_x={l:read('mix',l,1,3,2048).to(bf) for l in g},gdn_bnd_valid=t.ones((1,3),device='cuda',dtype=t.bool))
from pathlib import Path
@t.inference_mode()
def run():
 print(t.cuda.get_device_name(),flush=True)
 d=load_class().from_pretrained(W,device='cuda:0')
 E,H=vocab()
 d.bind_target_vocab_and_pack(E,H,max_bs=1,use_fp8=False)
 print('packed',d.use_fp8,t.cuda.memory_allocated(),flush=True)
 preds=[]
 for j in range(16):
  args=tensors(j)
  def step():return d.forward_draft_step(**args)[0].clone()
  x=step()
  assert x.numel()==7 and (x>=0).all() and (x<248320).all()
  assert t.equal(x,step())
  tok=x.reshape(-1).tolist()
  print(j,tok,flush=True);preds.append(tok)
 Path('proposals.json').write_text(json.dumps(preds))
 t.cuda.synchronize()
 s=time.perf_counter()
 for _ in range(25):step()
 t.cuda.synchronize()
 print('eager ms',40*(time.perf_counter()-s),'peak MiB',t.cuda.max_memory_allocated()/2**20)
if __name__=='__main__':run()

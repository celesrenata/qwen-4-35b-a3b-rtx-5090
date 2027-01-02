"""Compile and bind a fixed CUDA graph once. No interpreter calls during generation."""
import os,ctypes,sys
from forward import t,bf,W,load_class,vocab
@t.inference_mode()
def bind(address):
 global retained
 fp8=os.environ['SF26']=='fp8'
 d=load_class().from_pretrained(W,device='cuda:0')
 if fp8:
  import scaled
  scaled.install()
 e,h=vocab()
 d.bind_target_vocab_and_pack(e,h,max_bs=1,use_fp8=fp8)
 assert bool(d.use_fp8)==fp8
 del e,h
 def z(*s):return t.zeros(s,device='cuda',dtype=t.float)
 hidden=z(8,2056,2048)
 kv=z(10,2056,2,256)
 states=z(2,128,32,128)
 meta=t.tensor([17,128],device='cuda',dtype=t.int64)
 q=[23,27,31,35,39]
 g=[34,38]
 offsets=t.arange(-3,0,device='cuda')
 slots=t.arange(2048,device='cuda',dtype=t.int32)[None]
 valid=t.ones(1,device='cuda',dtype=t.bool)
 bvalid=t.ones((1,3),device='cuda',dtype=t.bool)
 def step():
  pos=meta[1:]
  x=hidden.index_select(1,offsets+pos).to(bf)
  pools=kv[:,:2048].to(bf).contiguous()
  cnt=pos.int()
  selected=t.where(slots<cnt,slots,0)
  state=states.permute(0,2,3,1).contiguous()
  tokens=d.forward_draft_step(anc_tok=meta[:1],anc_pos=pos,valid_prev=valid,
   h_prev=x[7,-1:],aux_prev=x[:5,-1].contiguous()[None],
   qsa_k_pools={l:pools[i] for i,l in enumerate(q)},
   qsa_v_pools={l:pools[5+i] for i,l in enumerate(q)},
   qsa_sel_slots=dict.fromkeys(q,selected),qsa_sel_cnts=dict.fromkeys(q,cnt),
   gdn_ssm_pools={l:state[i:i+1] for i,l in enumerate(g)},gdn_mamba_slots=None,
   gdn_bnd_x={l:x[5+i:6+i] for i,l in enumerate(g)},gdn_bnd_valid=bvalid)[0]
  return tokens.reshape(7).int().contiguous().clone()
 stream=t.cuda.Stream()
 stream.wait_stream(t.cuda.current_stream())
 with t.cuda.stream(stream):
  for i in range(3):ref=step()
 t.cuda.synchronize()
 graph=t.cuda.CUDAGraph()
 with t.cuda.graph(graph,stream=stream):
  out=step()
 graph.replay()
 assert t.equal(out,ref)
 t.cuda.synchronize()
 t.cuda.empty_cache()
 retained=(graph,d,hidden,kv,states,meta,out,valid,bvalid,slots,offsets,stream,step)
 io=(ctypes.c_uint64*6).from_address(address)
 io[:]=[graph.raw_cuda_graph_exec()]+[a.data_ptr() for a in (hidden,kv,states,meta,out)]
 print('SF26 graph ready',fp8,round(t.cuda.memory_allocated()/2**20,1),'MiB',file=sys.stderr,flush=True)


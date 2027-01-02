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
 import json
 from sglang_dspine.qwen4 import parallel_tail as pt
 from sglang_dspine.qwen4.kernels import FP8LinearWeight
 from sglang_dspine.qwen4.tail_and_commit import triton_fast_vocab_topk
 k=int(os.getenv("CAND","1024"))
 assert k in (128,256,512,1024)
 adaptive=bool(os.getenv("ADAPT"))
 d.sf_scores=t.zeros((7,k),device="cuda")
 d.sf_conf=t.zeros(7,device="cuda")
 if os.getenv("REDUCE"):
  ids=list(dict.fromkeys(d.core_ids.cpu().tolist()+json.load(open("base.json"))))
  pool=set(ids)
  for i in range(len(h)):
   if len(ids)%1024==0:break
   if i not in pool:ids.append(i)
  if os.getenv("TILES"):
   import tiles,random
   random.Random(27).shuffle(ids)
  table=t.tensor(ids,device='cuda',dtype=t.long)
  d._pass1_shard=FP8LinearWeight.from_bf16(h.index_select(0,table),use_fp8=True)
  assert d._pass1_shard.use_fp8
  def smaller(model,logits,budget,vals,indices):
   if os.getenv("TILES"):return tiles.shortlist(logits,table,budget)
   choice=triton_fast_vocab_topk(logits,budget,vals,indices,num_proposals=7)
   if os.getenv("COMPACT"):return choice
   return table.index_select(0,choice.flatten().long()).int().view_as(choice)
  pt.shortlist=smaller
  if os.getenv("COMPACT"):
   import compact
   compact.install(d,table)
 print("SF27",d._tail_path,d._vocab_path,"overlap",d._proposal_stream is not None,"head",len(ids) if os.getenv("REDUCE") else len(h),"cand",k,"adaptive",adaptive,file=sys.stderr,flush=True)
 del e,h
 def z(*s):return t.zeros(s,device='cuda',dtype=t.float)
 hidden=z(8,12,2048)
 kv=t.zeros((10,2048,2,256),device="cuda",dtype=bf)
 indices=t.zeros((5,8,4128),device="cuda",dtype=t.int32)
 error=t.zeros(1,device="cuda",dtype=t.int32)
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
  x=hidden.index_select(1,(offsets+pos)%4).to(bf)
  pools=kv
  cnt=pos.int().clamp_max(2048)
  selected=t.where(slots<cnt,slots,0)
  state=states.permute(0,2,3,1).contiguous()
  tokens=d.forward_draft_step(pass1_topk_override=k,anc_tok=meta[:1],anc_pos=pos,valid_prev=valid,
   h_prev=x[7,-1:],aux_prev=x[:5,-1].contiguous()[None],
   qsa_k_pools={l:pools[i] for i,l in enumerate(q)},
   qsa_v_pools={l:pools[5+i] for i,l in enumerate(q)},
   qsa_sel_slots=dict.fromkeys(q,selected),qsa_sel_cnts=dict.fromkeys(q,cnt),
   gdn_ssm_pools={l:state[i:i+1] for i,l in enumerate(g)},gdn_mamba_slots=None,
   gdn_bnd_x={l:x[5+i:6+i] for i,l in enumerate(g)},gdn_bnd_valid=bvalid)[0]
  confidence=d.sf_conf if os.getenv("FUSE") else d.sf_scores.softmax(-1).amax(-1) if adaptive else d.sf_scores[:,0].contiguous()
  return t.cat([tokens.reshape(7).int(),error,confidence.view(t.int32)])
 if os.getenv("FAST"):
  import tune
  from sglang_dspine.qwen4 import kernels
  kernels._sglang_fp8_scaled_mm=tune.mm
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
 if os.getenv("PROFILE"):
  from trace28 import profile
  profile(graph,meta)
 retained=(graph,d,hidden,kv,states,meta,out,indices,error,valid,bvalid,slots,offsets,stream,step)
 io=(ctypes.c_uint64*8).from_address(address)
 io[:]=[graph.raw_cuda_graph_exec()]+[a.data_ptr() for a in (hidden,kv,states,meta,out,indices,error)]
 print('SF26 graph ready',fp8,round(t.cuda.memory_allocated()/2**20,1),'MiB',file=sys.stderr,flush=True)


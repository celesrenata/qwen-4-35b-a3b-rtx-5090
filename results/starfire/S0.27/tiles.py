"""Screen local winners in parallel. Only affects proposals, never target logits."""
import triton,triton.language as tl,torch
@triton.jit
def choose(X,Map,Y,N:tl.constexpr,G:tl.constexpr,TOP:tl.constexpr):
 r=tl.program_id(0)
 j=tl.program_id(1)
 # Shuffle similar IDs across tiles so high-frequency IDs compete less.
 idx=j*(N//G)+tl.arange(0,512)
 z=tl.load(X+r*N+idx,tl.arange(0,512)<N//G,-float("inf")).to(tl.float32)
 for k in tl.static_range(TOP):
  b=tl.argmax(z,axis=0)
  tok=tl.load(Map+j*(N//G)+b)
  tl.store(Y+(r*G+j)*TOP+k,tok)
  z=tl.where(tl.arange(0,512)==b,-float("inf"),z)
def shortlist(x,m,k):
 assert x.shape==(7,43008) and x.is_contiguous() and k in (128,256,512,1024)
 out=torch.empty((7,1,k),device=x.device,dtype=torch.int32)
 choose[(7,128)](x,m,out,43008,128,k//128,num_warps=2)
 return out

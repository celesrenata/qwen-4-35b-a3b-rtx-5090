"""SM120 rowwise FP8 multiplication for Tencent's optional scaled-MM interface."""
import torch as t,triton
import triton.language as tl
@triton.jit
def product(A,B,SA,SB,Y,M:tl.constexpr,N:tl.constexpr,K:tl.constexpr,BK:tl.constexpr,BN:tl.constexpr):
 m=tl.program_id(1)*16+tl.arange(0,16)
 n=tl.program_id(0)*BN+tl.arange(0,BN)
 k=tl.arange(0,BK)
 acc=tl.full((16,BN),0,tl.float32)
 for i in range(0,tl.cdiv(K,BK)):
  kk=i*BK+k
  x=tl.load(A+m[:,None]*K+kk[None,:],(m[:,None]<M)&(kk[None,:]<K),0.)
  w=tl.load(B+n[None,:]*K+kk[:,None],(n[None,:]<N)&(kk[:,None]<K),0.)
  acc=tl.dot(x,w,acc)
 sx=tl.load(SA+m,m<M,0.)
 sw=tl.load(SB+n,n<N,0.)
 tl.store(Y+m[:,None]*N+n[None,:],acc*sx[:,None]*sw[None,:],(m[:,None]<M)&(n[None,:]<N))
def mm(a,b,sa,sb,dtype):
 m,k=a.shape;n=b.shape[1]
 assert a.is_contiguous() and b.t().is_contiguous() and b.shape[0]==k
 assert sa.numel()==m and sb.numel()==n and sa.is_contiguous() and sb.is_contiguous()
 assert a.dtype==b.dtype==t.float8_e4m3fn and dtype==t.bfloat16
 y=t.empty((m,n),device=a.device,dtype=dtype)
 product[(triton.cdiv(n,64),triton.cdiv(m,16))](a,b,sa,sb,y,m,n,k,128,64,num_warps=2,num_stages=3)
 return y

def install():
 from sglang_dspine.qwen4 import kernels
 for m,n,k in [(1,32,64),(8,2048,2048),(7,144,512)]:
  a=t.randn(m,k,device='cuda').to(t.float8_e4m3fn)
  b=t.randn(n,k,device='cuda').to(t.float8_e4m3fn)
  sa=t.rand(m,1,device='cuda');sb=t.rand(1,n,device='cuda')
  out=mm(a,b.t(),sa,sb,t.bfloat16)
  ref=(a.float()@b.float().t())*sa*sb
  err=(out.float()-ref).norm()/ref.norm()
  assert err.item()<.005,err
 kernels._sglang_fp8_scaled_mm=mm

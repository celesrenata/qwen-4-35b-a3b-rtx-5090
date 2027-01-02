import torch as t,triton,os,json,statistics
from scaled import product
from pathlib import Path
cache={}
def launch(a,b,sa,sb,y,shape,config):
 m,n,k=shape
 bk,bn,w,st=config
 product[(triton.cdiv(n,bn),triton.cdiv(m,16))](a,b,sa,sb,y,m,n,k,bk,bn,num_warps=w,num_stages=st)
def pick(a,b,sa,sb,y,shape):
 key='x'.join(map(str,shape))
 if key in cache:return cache[key]
 assert not t.cuda.is_current_stream_capturing()
 file=Path('tiles28.json')
 if not os.getenv('TUNE'):
  cache.update(json.loads(file.read_text()))
  return cache[key]
 opts=[(128,64,2,3),(128,16,1,3),(128,32,1,3),(128,32,2,3),(64,16,1,4),(64,32,1,4),(128,16,1,5),(256,16,1,2)]
 m,n,k=shape
 # Dense random input catches any rounding or stride changes that zeros can hide
 A=t.randn((m,k),device=a.device).to(a.dtype)
 B=t.randn((n,k),device=b.device).to(b.dtype).t()
 SA=t.rand_like(sa);SB=t.rand_like(sb)
 ref=t.empty_like(y)
 launch(A,B,SA,SB,ref,shape,opts[0])
 timings={}
 for opt in opts:
  launch(A,B,SA,SB,y,shape,opt)
  if not t.equal(y,ref):continue
  graph=t.cuda.CUDAGraph()
  with t.cuda.graph(graph,stream=t.cuda.current_stream()):
   for i in range(8):launch(a,b,sa,sb,y,shape,opt)
  graph.replay()
  def one():
   start=t.cuda.Event(enable_timing=True)
   end=t.cuda.Event(enable_timing=True)
   start.record()
   for _ in range(4):graph.replay()
   end.record();end.synchronize()
   return round(start.elapsed_time(end)*1000/32,3)
  timings[opt]=statistics.median(one() for _ in range(5))
 cache[key]=min(timings,key=timings.get)
 print('tile',key,timings,cache[key],flush=True)
 file.write_text(json.dumps(cache,indent=2))
 return cache[key]
def mm(a,b,sa,sb,dtype):
 shape=(a.shape[0],b.shape[1],a.shape[1])
 assert b.t().is_contiguous() and a.is_contiguous() and dtype==t.bfloat16
 y=t.empty(shape[:2],dtype=dtype,device=a.device)
 launch(a,b,sa,sb,y,shape,pick(a,b,sa,sb,y,shape))
 return y


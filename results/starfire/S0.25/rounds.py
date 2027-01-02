from baseline import *
from forward import load_class,W,tensors,vocab,t
import socket,statistics
def line():
 raw=rx.readline()
 if not raw:raise RuntimeError('target closed connection')
 return list(map(int,raw.split()))
def update(dst,src):
 if isinstance(src,dict):
  for k in src:update(dst[k],src[k])
 elif src is not None:
  if dst.shape==src.shape:dst.copy_(src)
  else:
   assert dst.shape==(2048,2,256)
   dst[:len(src)].copy_(src)
def pad(x):
 for k in ('qsa_k_pools','qsa_v_pools'):
  for l,a in x[k].items():
   b=a.new_zeros((2048,2,256));b[:len(a)].copy_(a);x[k][l]=b
 return x
@t.inference_mode()
def main():
 global rx
 refs=json.load(open('oracle.json'))
 d=load_class().from_pretrained(W,device='cuda:0')
 E,H=vocab();d.bind_target_vocab_and_pack(E,H,max_bs=1,use_fp8=False)
 del E,H
 args=pad(tensors(0))
 def step():return d.forward_draft_step(**args)[0].clone()
 stream=t.cuda.Stream()
 stream.wait_stream(t.cuda.current_stream())
 with t.cuda.stream(stream):
  for i in range(4):step()
 t.cuda.synchronize()
 graph=t.cuda.CUDAGraph()
 with t.cuda.graph(graph,stream=stream):
  result=step()
 for j,tok in enumerate(json.load(open('proposals.json'))):
  update(args,tensors(j))
  graph.replay()
  assert result.flatten().tolist()==tok,(j,result,tok)
 t.cuda.synchronize()
 s=time.perf_counter()
 for _ in range(200):graph.replay()
 t.cuda.synchronize()
 print('graph ms',(time.perf_counter()-s)*5,'allocated',t.cuda.memory_allocated()/2**20)
 t.cuda.empty_cache()
 a,b=socket.socketpair()
 a.settimeout(45)
 rx=a.makefile('rb')
 start(c.args,(b.fileno(),),SF25_SOCKET=str(b.fileno()))
 b.close()
 print('free MiB',t.cuda.mem_get_info()[0]/2**20)
 assert t.cuda.mem_get_info()[0]>600*2**20
 try:
  with open('rounds.jsonl','w') as log:
   for j,ids in enumerate(prompts):
    generated=[]
    for r in range(4):
     prompt=ids+generated
     for f in c.tmp.glob('*.f32'):f.unlink()
     gen(prompt,1)
     pos,anchor=line()
     assert (pos,anchor)==(len(prompt)-1,prompt[-1])
     assert len(list(c.tmp.glob('*.f32')))==20
     (c.tmp/'case.json').write_text(json.dumps([anchor,pos,[]]))
     update(args,tensors('../current'))
     graph.replay()
     draft=result.flatten().tolist()
     assert len(draft)==7 and t.equal(result,step())
     a.sendall((' '.join(map(str,draft))+'\n').encode())
     rows=line()
     assert len(rows)==8 and c.readto('DONE')==rows[:1]
     keep=next((i for i in range(7) if rows[i]!=draft[i]),7)
     emitted=draft[:keep]+[rows[keep]]
     generated+=emitted
     ok=generated==refs[j][:len(generated)]
     print(j,r,keep,ok)
     print(json.dumps(dict(j=j,r=r,pos=pos,anchor=anchor,draft=draft,rows=rows,keep=keep,generated=generated,ok=ok)),file=log,flush=True)
     if len(generated)>=len(refs[j]):break
 finally:
  a.shutdown(socket.SHUT_RDWR);stop()
if __name__=='__main__':main()


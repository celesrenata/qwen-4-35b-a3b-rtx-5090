import torch as t,triton,os
import triton.language as tl
@triton.jit
def row(Host,Idx,Out):
 # CUDA UVA pinned CPU tensor address, only 4KiB per replay
 ptr=Host.to(tl.pointer_type(tl.bfloat16))
 i=tl.load(Idx)
 d=tl.program_id(0)*256+tl.arange(0,256)
 tl.store(Out+d,tl.load(ptr+i*2048+d))
def anchor(self,idx):
 out=t.empty((1,2048),device=idx.device,dtype=t.bfloat16)
 row[(8,)](self.host.data_ptr(),idx,out)
 return out
def install(d,table):
 assert d._pass1_shard.use_fp8 and not d._pass1_shard.block_fp8
 d.lm_head_pack=d._pass1_shard
 d._vocab_path='compact'
 d.host=d.embed_w.cpu().pin_memory()
 d.embed_w=d.embed_w.index_select(0,table)
 d.sf_table=table
 for i in (0,1,5531,248319):
  assert t.equal(anchor(d,t.tensor([i],device='cuda')).cpu()[0],d.host[i])
def rewrite(s):
 def sub(a,b):
  nonlocal s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 sub('raw_e_a = F.embedding(anc_tok, self.embed_w)','raw_e_a = sf_anchor(self,anc_tok)')
 sub('cur_tok.copy_(anc_tok)','cur_tok.zero_()')
 sub('                self.embed_w,','                raw_e_a if s==0 else self.embed_w,')
 sub('return out_toks, p1_cand_ids, None','return self.sf_table.index_select(0,out_toks.flatten().long()).view_as(out_toks), p1_cand_ids, None')
 return s


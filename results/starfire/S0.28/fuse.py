import triton
import triton.language as tl
@triton.jit
def finish(Score,Ids,Cur,Out,Conf,S,K:tl.constexpr):
 i=tl.arange(0,K)
 x=tl.load(Score+i)
 best=tl.argmax(x,axis=0)
 val=tl.max(x,axis=0)
 token=tl.load(Ids+best)
 prob=1./tl.sum(tl.exp(x-val),axis=0)
 tl.store(Cur,token)
 tl.store(Out+S,token)
 tl.store(Conf+S,prob)
def rewrite(s):
 # Split over 64 CTAs instead of 16. Defer winner selection to confidence reduction.
 a=s.index('            self.sf_scores[s].copy_')
 b=s.index('            else:',a)
 s=s[:a]+'''            if not is_stoch:
                sf_finish[(1,)](cand_sc,c_ids_s,cur_tok,out_toks,self.sf_conf,s,K_cand,num_warps=1)
'''+s[b:]
 s=s.replace('WRITE_TILEMAX=(not is_stoch)','WRITE_TILEMAX=False')
 s=s.replace('_gather_dot_2d_fp8_or_bf16_kernel[(c, n_tiles)]','_gather_dot_2d_fp8_or_bf16_kernel[(c, K_cand//4)]')
 s=s.replace('BLOCK_K=16,\n                BLOCK_D=128,\n                num_warps=4,','BLOCK_K=4,\n                BLOCK_D=128,\n                num_warps=1,')
 assert 'BLOCK_K=4,' in s and 'K_cand//4' in s
 return s


"""Standalone single-device adapter for the pinned Tencent DSpine2 forward."""
import os,sys,json,torch,importlib.util,types
from pathlib import Path
W=Path(os.environ['W'])
def load_class():
 # Only non-batch-invariant inference is supported in this standalone driver.
 f=W/'ref/sglang_dspine/models/qwen4_dspine2.py'
 s=f.read_text()
 start=s.index('from sglang.srt.batch_invariant_ops import')
 end=s.index('from sglang_dspine.qwen4 import',start)
 s=s[:start]+'''def is_batch_invariant_mode_enabled():return False
def matmul_persistent(*a,**k):raise NotImplementedError("no SGLang batch invariant mode")
def LogitsProcessorOutput(*a,**k):raise NotImplementedError("forward_draft_step only")
'''+s[end:]
 if os.getenv("ADAPT"):
  tag="            if not is_stoch:\n                _reduce_tile_argmax_kernel"
  assert s.count(tag)==1
  s=s.replace(tag,"            self.sf_scores[s].copy_(cand_sc[0])\n"+tag)
 m=types.ModuleType('sf25_tencent')
 m.__file__=str(f);sys.modules[m.__name__]=m
 if os.getenv("COMPACT"):
  import compact
  s=compact.rewrite(s);m.sf_anchor=compact.anchor
 if os.getenv("FUSE"):
  import fuse
  s=fuse.rewrite(s);m.sf_finish=fuse.finish
 exec(compile(s,str(f),'exec'),m.__dict__)
 return m.Qwen4DSpine2DraftModel
if __name__=='__main__':
 d=load_class().from_pretrained(W,device='cpu')
 print('validated',len(d._raw_state),d.cfg.target_layer_ids)

import sys,json,re,types,collections
from pathlib import Path as P
sys.path.insert(0,str(P('../../../../inkling-2-mini-rtx-5090/tools/inkling2-quality').resolve()))
from iq.tests import toolcall as t
def read(f):return map(json.loads,open(f))
def case(i,ask,notes,turns,seed):
 _,ctx,idx=i.split('-')[-3:];idx=int(idx)
 r=t.rngmod.rng(seed,'toolcall-v3',int(ctx)*1024,idx)
 sc=t.SCENARIOS_V3[idx%12]
 pair=r.choice(t.PAIRS3); asked=pair[0]
 others=r.sample([q for q in t.PROJECTS3 if q not in pair],2)
 planted,args=t.GEN_V3[sc](r,asked)
 assert all(s in notes for s in planted),(i,planted)
 r.sample(range(max(2,turns//4+1)),2)
 ds={k:[] for k in args}
 for p in [pair[1]]+others:
  dn,da=t._decoy_args(r,sc,p,args,t.GEN_V3)
  assert all(s in notes for s in dn),(i,dn)
  for k,v in da.items():ds[k].append(v)
  for _ in dn:r.randrange(turns)
 if sc in t._TITLE_ARG:
  k=t._TITLE_ARG[sc];args[k]=ask.split(chr(96))[1];ds[k]=[]
 return types.SimpleNamespace(case_id=i,truth=dict(tool=sc,args=args,decoys=ds,source='\n'.join(notes)),meta={'variant':'v3'})

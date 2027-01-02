"""Link uninstrumented shared N64 FP32 and fixed physical 28-bit binaries from the verified objects."""
from pathlib import Path
import difflib,re,sys,os,shlex,subprocess as sp
os.environ['CUDA_VISIBLE_DEVICES']=''
root,out,protected,packed,split=[Path(s).resolve() for s in sys.argv[1:]]
long=root/'long'
src=root/'port/src'
build_dir=root/'port/build'
cmds=sp.check_output(['ninja','-t','commands','basalt'],cwd=build_dir,text=True).splitlines()
link=shlex.split(cmds[-1].split(' && ')[1])
j=link.index('--dependency-file=CMakeFiles/basalt.dir/link.d')
assert link[j-1]=='-Xlinker'
del link[j-1:j+1]
tile = long / "gather120/tile4Limit"
link[link.index("libprefill_stq.a")] = str(tile / "kernel.o")
link.insert(link.index("libprefill_i8.a"), str(long / "isolate/dense/i8.o"))
link[link.index("libmodel_qwen4exp_prefill.a")] = str(long / "combine120/tile4Limit/model.a")
objects=([long / "shared120/wide/w4.o", long / "confidence120/slot_window.cpp.o",
                long / "adapt120/v2/session_request.cpp.o", long / "motion/pagehc6144/layout.cpp.o",
                tile / "expert_stq.cpp.o", long / "motion/fastinter/qsa.o"])
i = next(i for i,k in enumerate(link) if k.endswith(".a"))
fixed=split/'packed/fused.o'
extra=sorted(f for f in (packed/'src').rglob('*.o') if f.name!='qsa_dec_fused.cu.o')+[fixed]
assert len(extra)==8 and all(x.is_file() for x in extra)
for arm,overrides in [('fp32',[]),('fixed',extra)]:
    a=link.copy()
    a[a.index('-o')+1]=str(out/'shared'/arm)
    a[i:i]=map(str,objects+overrides)
    assert not any('trace.cu.o' in arg for arg in a)
    sp.run(a,cwd=build_dir,check=True)

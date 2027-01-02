import difflib,os,re,shlex,subprocess as sp,sys
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES']=''
root,out=map(lambda p:Path(p).resolve(),sys.argv[1:])
here=Path(__file__).resolve().parent
long=root/'long'
src=root/'port/src/models/qwen4exp/kernels'
build_dir=root/'port/build'
dst=out/'writers'
dst.mkdir()
commands=sp.check_output(['ninja','-t','commands','basalt'],cwd=build_dir,text=True).splitlines()
objects=[]
patch=[]
for stem,expected in [('qsa_dec_fused',4),('native_qsa_indexer',5)]:
    cu=stem+'.cu'
    inc=stem+'_body.inc'
    text=(src/inc).read_text()
    if expected==4:
        sp.run(['patch','--batch','--fuzz=0','-o',dst/inc,src/inc,here.parent.parent/'longfix16k/shared-protected.patch'],check=True)
        text=(dst/inc).read_text()
    text,n=re.subn(r'\b(pooled\[[^;]+?\] = )([^;]+);',r'\1refine_sim(\2);',text)
    assert n==expected
    (dst/inc).write_text(text)
    (dst/cu).write_text((here/'refine.cuh').read_text().replace('#pragma once\n','')+(src/cu).read_text())
    for file in [cu,inc]:
        path='src/models/qwen4exp/kernels/'+file
        patch+=list(difflib.unified_diff((src/file).read_text().splitlines(True),(dst/file).read_text().splitlines(True),'a/'+path,'b/'+path))
    obj=dst/(stem+'.o')
    cmd=shlex.split(next(c for c in commands if ' -c '+str(src/cu)+' ' in c))
    sp.run(cmd[:cmd.index('-MD')]+['-I'+str(src),'-c',dst/cu,'-o',obj],cwd=build_dir,check=True)
    objects.append(obj)
(here/'refine.patch').write_text(''.join(patch))
exe=out/'shared/split'
exe.parent.mkdir()
link = shlex.split(commands[-1].split(" && ")[1])
j = link.index("--dependency-file=CMakeFiles/basalt.dir/link.d")
assert link[j-1] == "-Xlinker"
del link[j-1:j+1]
link[link.index("-o")+1] = str(exe)
tile = long / "gather120/tile4Limit"
link[link.index("libprefill_stq.a")] = str(tile / "kernel.o")
link.insert(link.index("libprefill_i8.a"), str(long / "isolate/dense/i8.o"))
link[link.index("libmodel_qwen4exp_prefill.a")] = str(long / "combine120/tile4Limit/model.a")
objects.extend([long / "shared120/wide/w4.o", long / "confidence120/slot_window.cpp.o",
                long / "adapt120/v2/session_request.cpp.o", long / "motion/pagehc6144/layout.cpp.o",
                tile / "expert_stq.cpp.o", long / "motion/fastinter/qsa.o"])
i = next(i for i,k in enumerate(link) if k.endswith(".a"))
link[i:i] = map(str, objects)
sp.run(link, cwd=build_dir, check=True)
a=link.copy()
a[a.index('-o')+1]=str(out.parent/'refine')
a[i:i]=[str(out.parent/s) for s in ('trace.cu.o','record_qsa.cpp.o','layer_run.cpp.o','request_finish.cpp.o')]
sp.run(a,cwd=build_dir,check=True)

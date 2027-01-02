"""Build controlled precision variants of shared N64 and NVFP4 0008, without modifying source."""
import os,sys,re,difflib,shlex,subprocess as sp
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES']=''
S,out=map(lambda v:Path(v).resolve(),sys.argv[1:3])
long=S/'long'
for variant in ['shared','nv']:
    d=out/variant
    d.mkdir(exist_ok=True)
    if variant=='shared':
        base=long/'gather120/tile4Limit'
        src=S/'port/src/models/qwen4exp/kernels'
        b=S/'port/build'
    else:
        src=S.parent/'overnight31/src/src/models/qwen4exp/kernels'
        b=S.parent/'overnight31/build31'
    cmds=sp.check_output(['ninja','-t','commands','basalt'],cwd=b,text=True).splitlines()
    link=shlex.split(cmds[-1].split(' && ')[1])
    j=link.index('--dependency-file=CMakeFiles/basalt.dir/link.d')
    assert link[j-1]=='-Xlinker'
    del link[j-1:j+1]
    if variant=='shared':
        link[link.index('libprefill_stq.a')]=str(base/'kernel.o')
        link.insert(link.index('libprefill_i8.a'),str(long/'isolate/dense/i8.o'))
        link[link.index('libmodel_qwen4exp_prefill.a')]=str(long/'combine120/tile4Limit/model.a')
        i=next(i for i,k in enumerate(link) if k.endswith('.a'))
        link[i:i]=map(str,[long/'shared120/wide/w4.o',long/'confidence120/slot_window.cpp.o',long/'adapt120/v2/session_request.cpp.o',long/'motion/pagehc6144/layout.cpp.o',base/'expert_stq.cpp.o',long/'motion/fastinter/qsa.o'])
    def binary(name,objects):
        a=link.copy()
        a[a.index('-o')+1]=str(d/name)
        i=next(i for i,k in enumerate(a) if k.endswith('.a'))
        a[i:i]=map(str,objects)
        sp.run(a,check=True,cwd=b)
        print(variant,name,flush=True)
    for precision,fmt in [('bf16','__bfloat162float(__float2bfloat16_rn({}))')]:
        path=d/(precision+'-src')
        path.mkdir()
        objs=[]
        patch=[]
        for stem,count in [('qsa_dec_fused',4),('native_qsa_indexer',5)]:
            if variant=='nv' and precision=='e4':break
            cu=stem+'.cu'
            inc=stem+'_body.inc'
            original=(src/inc).read_text()
            new,n=re.subn(r'\b(pooled\[[^;]+?\] = )([^;]+);',lambda m:m[1]+fmt.format(m[2])+';',original)
            assert n==count,(stem,n)
            (path/inc).write_text(new)
            text=(src/cu).read_text()
            text='#include <cuda_bf16.h>\n'+text
            if 'kv_fp4.cuh' not in text:text='#include "basalt/kernels/kv_fp4.cuh"\n'+text
            (path/cu).write_text(text)
            for file in [inc,cu]:
                rel='src/models/qwen4exp/kernels/'+file
                patch+=list(difflib.unified_diff((src/file).read_text().splitlines(True),(path/file).read_text().splitlines(True),'a/'+rel,'b/'+rel))
            cmd=shlex.split(next(c for c in cmds if ' -c '+str(src/cu)+' ' in c))
            obj=path/(stem+'.o')
            sp.run(cmd[:cmd.index('-MD')]+['-I'+str(src),'-c',str(path/cu),'-o',str(obj)],cwd=b,check=True)
            objs.append(obj)
        if precision=='e4':
            if variant=='nv':objs=[S.parent/'fp8diag.uuK7NB/rounded/qsa_dec_fused.o']
            binary('protected',objs[:1])
        if patch:
            (d/(precision+'.patch')).write_text(''.join(patch))
            binary(precision,objs)

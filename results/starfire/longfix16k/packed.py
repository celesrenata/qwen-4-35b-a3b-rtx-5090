"""Isolated 0008 BF16 test binary. Repurposes FP8 dispatch in this binary only."""
import os,sys,shlex,re,subprocess as sp,difflib,concurrent.futures
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES']=''
root,out=[Path(p).resolve() for p in sys.argv[1:]]
b=root/'build31'
src=root/'src'
d=out/'packed-src'
d.mkdir(exist_ok=True)
cmds=sp.check_output(['ninja','-t','commands','basalt'],cwd=b,text=True).splitlines()
prefix='src/models/qwen4exp/'
patch=[]
files=[]
def emit(file,t):
    dest=d/file
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.write_text(t)
    patch.extend(difflib.unified_diff((src/file).read_text().splitlines(True),t.splitlines(True),'a/'+file,'b/'+file))
    if dest.suffix in ('.cpp','.cu'):files.append(file)
h='include/basalt/models/qwen4exp/kernels/qsa_fp8.cuh'
t=(src/h).read_text()
t='''// Isolated BF16 experiment. The FP8 template switch selects packed BF16 here.
#pragma once
#include "basalt/kernels/kv_fp4.cuh"
#include <cuda_bf16.h>
#include <cstdint>
namespace basalt::kernels {
template <bool FP8>
__device__ __forceinline__ float qsa_pooled_val(const void* pooled, std::size_t row, int d, int dim) {
    const auto i = row * dim + d;
    if constexpr (FP8) return __bfloat162float(static_cast<const __nv_bfloat16*>(pooled)[i]);
    return static_cast<const float*>(pooled)[i];
}
template <bool FP8>
__device__ __forceinline__ float4 qsa_pooled_row4(const void* pooled, std::size_t row, int q4, int dim) {
    if constexpr (FP8) {
        const auto* p = static_cast<const __nv_bfloat16*>(pooled) + row * dim + 4 * q4;
        return make_float4(__bfloat162float(p[0]), __bfloat162float(p[1]), __bfloat162float(p[2]), __bfloat162float(p[3]));
    }
    return reinterpret_cast<const float4*>(static_cast<const float*>(pooled) + row * dim)[q4];
}
}
'''
emit(h,t)
for rel in ['decode/layer.cpp','serve/session_cells.cpp','serve/slots.cpp','conversation/conversation_snapshot.cpp','conversation/conversation_state.cpp']:
    file=prefix+rel
    t=(src/file).read_text()
    t=t.replace('idx_fp8 ? 1 ', 'idx_fp8 ? 2 ').replace('idx_fp8 ? 1u ', 'idx_fp8 ? 2u ')
    t=t.replace('idx_fp8 ? 64 : 0','idx_fp8 ? 128 : 0')
    t=t.replace('st.idx_pooled_fp8 + row *','st.idx_pooled_fp8 + 2 * row *')
    t=t.replace('st.idx_pooled_fp8 = c.take<uint8_t>((uint64_t)', 'st.idx_pooled_fp8 = c.take<uint8_t>(2 * (uint64_t)')
    t=t.replace('    out = id;', '    out = id;\n    if (e_.o.indexer_fp8) out += "-experimental-bf16";')
    emit(file,t)
for name in ['qsa_select.cu','qsa_select_wide.cu','native_qsa_indexer.cu','qsa_dec_fused.cu','native_qsa_indexer_body.inc','qsa_dec_fused_body.inc']:
    file=prefix+'kernels/'+name
    t=(src/file).read_text()
    if name.endswith('.cu'):t='#include <cuda_bf16.h>\n'+t
    t,n=re.subn(r'\b(pooled_fp8|row)(\[.*?\]) = \(uint8_t\) kv4_e4m3_code\(',r'reinterpret_cast<__nv_bfloat16*>(\1)\2 = __float2bfloat16_rn(',t)
    assert n=={'native_qsa_indexer.cu':1,'native_qsa_indexer_body.inc':5,'qsa_dec_fused_body.inc':4}.get(name,0),(name,n)
    t=t.replace('b.pooled_fp8 != nullptr ? 1 : 4','b.pooled_fp8 != nullptr ? 2 : 4')
    emit(file,t)
Path('nv-packed.patch').write_text(''.join(patch))
def compile_one(file):
    cmd=shlex.split(next(c for c in cmds if ' -c '+str(src/file) in c))
    obj=d/(Path(file).name+'.o')
    cmd=cmd[:cmd.index('-MD')]
    cmd.insert(next(i for i,v in enumerate(cmd) if v.startswith('-I')),'-I'+str(d/'include'))
    sp.run(cmd+['-I'+str((src/file).parent),'-c',str(d/file),'-o',str(obj)],cwd=b,check=True)
    print(file,flush=True)
    return str(obj)
with concurrent.futures.ThreadPoolExecutor(3) as pool:objects=list(pool.map(compile_one,files))
link=shlex.split(cmds[-1].split(' && ')[1])
j=link.index('--dependency-file=CMakeFiles/basalt.dir/link.d')
del link[j-1:j+1]
link[link.index('-o')+1]=str(out/'nv/packed')
j=next(i for i,k in enumerate(link) if k.endswith('.a'))
link[j:j]=objects
sp.run(link,check=True,cwd=b)

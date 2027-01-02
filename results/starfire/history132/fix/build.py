"""Link graph-safe trace nodes into independent copies of the known writer variants."""
from pathlib import Path
import difflib,re,sys,os,shlex,subprocess as sp
os.environ['CUDA_VISIBLE_DEVICES']=''
root,out,protected,packed,split=[Path(s).resolve() for s in sys.argv[1:]]
long=root/'long'
src=root/'port/src'
build_dir=root/'port/build'
cmds=sp.check_output(['ninja','-t','commands','basalt'],cwd=build_dir,text=True).splitlines()
def compile_one(f,original):
    obj=out/(f.name+'.o')
    if obj.is_file() and f.suffix==".cpp":return obj
    cmd=shlex.split(next(c for c in cmds if ' -c '+str(original) in c))
    sp.run(cmd[:cmd.index('-MD')]+['-I'+str(original.parent),'-c',f,'-o',obj],cwd=build_dir,check=True)
    return obj
dec=src/'models/qwen4exp/decode'
objects=[compile_one(Path('trace.cu').resolve(),dec.parent/'kernels/qsa_select.cu')]
extra_cu=out/'packed.cu'
extra_cu.write_text('#define PACKED\n#include "' + str(Path('trace.cu').resolve()) + '"\n')
pack=compile_one(extra_cu,dec.parent/'kernels/qsa_select.cu')
decl='extern "C" void trace_blocks(int,int,int,int,const int*,const int*,const int*,const float*,const float*,const float*,int,const float*,void*);\n'
for f in [dec/'verify/record_qsa.cpp',dec/'layer_run.cpp',src/'program/serve/request_finish.cpp']:
    t=f.read_text()
    if f.name=='record_qsa.cpp':
        tag='stamp(l, 11);'
        assert t.count(tag)==2
        t=decl+t.replace(tag,'trace_blocks(l,n,v_.max_blocks_,v_.cap_,v_.step_,v_.tok_,v_.sel_,v_.scores_,v_.qidx_,st.idx_pooled,st.idx_pooled_stride,st.idx_tail,cs);\n    '+tag)
    elif f.name=='layer_run.cpp':
        tag='qsa_block_topk(b.cell_scores, st.step, 1, max_blocks, cap, s, b.ids, stream);'
        assert t.count(tag)==1
        t=decl+t.replace(tag,tag+'\n    trace_blocks(layer,1,max_blocks,cap,st.step,nullptr,b.ids,b.cell_scores,b.q_idx,st.idx_pooled,st.idx_pooled_stride,st.idx_tail,stream);')
    else:
        tag='if (!ram_out) std::printf("DONE '
        assert t.count(tag)==1
        t='extern "C" void trace_finish();\n'+t.replace(tag,'trace_finish();\n    '+tag)
    (out/f.name).write_text(t)
    objects.append(compile_one(out/f.name,f))
link=shlex.split(cmds[-1].split(' && ')[1])
j=link.index('--dependency-file=CMakeFiles/basalt.dir/link.d')
assert link[j-1]=='-Xlinker'
del link[j-1:j+1]
tile = long / "gather120/tile4Limit"
link[link.index("libprefill_stq.a")] = str(tile / "kernel.o")
link.insert(link.index("libprefill_i8.a"), str(long / "isolate/dense/i8.o"))
link[link.index("libmodel_qwen4exp_prefill.a")] = str(long / "combine120/tile4Limit/model.a")
objects.extend([long / "shared120/wide/w4.o", long / "confidence120/slot_window.cpp.o",
                long / "adapt120/v2/session_request.cpp.o", long / "motion/pagehc6144/layout.cpp.o",
                tile / "expert_stq.cpp.o", long / "motion/fastinter/qsa.o"])
i = next(i for i,k in enumerate(link) if k.endswith(".a"))
# Remove the redundant E4M3 round trip only in fused pooled writes.
for arm,writer,extra in [
 ('uniform',split/'writers',[split/'writers/native_qsa_indexer.o']),
 ('packed',packed/'src/kernels',[f for f in sorted((packed/'src').rglob('*.o')) if f.name!='qsa_dec_fused.cu.o']),
 ('exact',None,[])]:
    objects_arm=objects[:]
    if writer:
        dst=out/arm
        dst.mkdir(exist_ok=True)
        name='qsa_dec_fused_body.inc'
        old=(writer/name).read_text()
        text,n=re.subn(r'kv4_e4m3_value\(kv4_e4m3_code\((y|dd)\)\)',r'\1',old)
        assert n==4
        (dst/name).write_text(text)
        Path(arm+'.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),text.splitlines(True),'a/'+name,'b/'+name)))
        cu='qsa_dec_fused.cu'
        (dst/cu).write_text((writer/cu).read_text())
        cmd=shlex.split(next(c for c in cmds if ' -c '+str(dec.parent/'kernels'/cu) in c))
        obj=dst/'fused.o'
        sp.run(cmd[:cmd.index('-MD')]+['-I'+str(writer),'-I'+str(dec.parent/'kernels'),'-c',dst/cu,'-o',obj],cwd=build_dir,check=True)
        extra.append(obj)
    if arm=='packed':objects_arm[0]=pack
    a=link.copy()
    a[a.index('-o')+1]=str(out/(arm+'bin'))
    a[i:i]=map(str,objects_arm+extra)
    sp.run(a,cwd=build_dir,check=True)

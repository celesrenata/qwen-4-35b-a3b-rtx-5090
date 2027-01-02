from pathlib import Path
import sys
root=Path('engine/src/models/qwen4exp')
k=root/'kernels/kv_stream.cu'
q=root/'serve/qfn_slots.cpp'
for f in (k,q):
 p=Path(f.name+'.orig')
 if not p.exists():p.write_bytes(f.read_bytes())
 f.write_bytes(p.read_bytes())
def sub(f,a,b):
 s=f.read_text()
 assert s.count(a)==1,a
 f.write_text(s.replace(a,b))
mode=sys.argv[1]
if mode=='recent':
 sub(k,'m.slot_ref[j] == 0','scanned >= n || epoch - m.slot_stamp[j] > 2')
elif mode=='freq':
 sub(k,'                m.slot_ref[sl] = 1;', '                m.slot_ref[sl] = 2;  // a repeated page earns a second chance beyond insertion')
 sub(k,'            m.slot_ref[j] = 0;', '            if (m.slot_ref[j] > 0) --m.slot_ref[j];')
 sub(k,'scanned < 3 * n','scanned < 4 * n')
elif mode=='trace':
 sub(k,'// One map\'s resolve', '''// S0.39 one measured sequence per slot in a fresh process. Bit planes
// store requested pages, fills, and victims, grouped by resolve epoch.
constexpr int Words39 = 2056, Steps39 = 160, Maps39 = 48;
__device__ unsigned int pages39[Maps39][Steps39][3][Words39];
__device__ int next39;
__device__ __forceinline__ void mark39(int id, int e, int plane, int page) {
    if ((unsigned)id < Maps39 && (unsigned)(e-1) < Steps39 && (unsigned)page < Words39*32)
        atomicOr(&pages39[id][e-1][plane][page >> 5],1u << (page & 31));
}
// One map's resolve''')
 sub(k,'s_nmiss = 0; s_lookups = 0;', 's_nmiss = 0; s_lookups = 0; if (epoch == 1) m.ctl[10] = atomicAdd(&next39, 1);')
 sub(k,'            ++lookups;', '            ++lookups;\n            mark39(m.ctl[10],epoch,0,b);')
 sub(k,'        if (old >= 0) m.page_table[old] = -1;', '''        mark39(m.ctl[10],epoch,1,b);
        if (old >= 0) mark39(m.ctl[10],epoch,2,old);
        if (old >= 0) m.page_table[old] = -1;''')
 sub(k,'}  // namespace basalt::kernels','''void dump39(const KvStreamMap& m,int slot,int layer) {
    int ctl[kKvCtlInts]{};
    if (cudaMemcpy(ctl,m.ctl,sizeof ctl,cudaMemcpyDeviceToHost)!=cudaSuccess) std::abort();
    if (!ctl[0]) return;
    if (ctl[0]>Steps39 || (unsigned)ctl[10]>=Maps39 || m.n_blocks>Words39*32 || ctl[3]) {
        basalt::log::error("basalt","sf39 invalid epoch=%d map=%d pages=%lld",ctl[0],ctl[10],(long long)m.n_blocks);
        return;
    }
    const size_t bytes=(size_t)ctl[0]*sizeof pages39[0][0];
    void* buf=std::malloc(bytes);
    if (!buf || cudaMemcpyFromSymbol(buf,pages39,bytes,(size_t)ctl[10]*sizeof pages39[0])!=cudaSuccess) std::abort();
    char path[96];
    std::snprintf(path,sizeof path,"s%d-l%d.pages",slot,layer);
    auto fp=std::fopen(path,"wb");
    if(!fp || std::fwrite(ctl,1,sizeof ctl,fp)!=sizeof ctl || std::fwrite(buf,1,bytes,fp)!=bytes || std::fclose(fp)) std::abort();
    std::free(buf);
}
}  // namespace basalt::kernels''')
 sub(q,'namespace basalt::models::qwen4exp::serve {','namespace basalt::kernels { void dump39(const KvStreamMap&,int,int); }\nnamespace basalt::models::qwen4exp::serve {')
 sub(q,'            for (basalt::core::QsaState* st : sts)\n                basalt::core::qsa_kv_host_trim', '''            if (positions<=0) for (size_t i=0;i<sts.size();++i)
                if (sts[i]->map.ctl) basalt::kernels::dump39(sts[i]->map,b,(int)i);
            for (basalt::core::QsaState* st : sts)
                basalt::core::qsa_kv_host_trim''')
else: assert mode=='clock'

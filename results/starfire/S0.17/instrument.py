from pathlib import Path as P
f=P('engine/src/models/qwen4exp/decode/dflash2.cpp')
s=f.read_text()
assert s==P('../S0.14/bounded/src/models/qwen4exp/decode/dflash2.cpp').read_text()
P("plain.cpp").write_text(s)
s='#include <atomic>\n#include <cstdio>\n'+s
i=s.index('namespace {')
s=s[:i]+'''namespace {
struct SfCounts {
    std::atomic<unsigned long long> v[2][2][65]{};
    std::atomic<int> dim{0}, group{0}, block{0};
    void hit(bool batch, bool fused, int segments, int n, int g, int b) {
        dim.store(n, std::memory_order_relaxed);
        group.store(g, std::memory_order_relaxed);
        block.store(b, std::memory_order_relaxed);
        v[batch][fused][segments].fetch_add(1, std::memory_order_relaxed);
    }
    ~SfCounts() {
        for(int batch=0;batch<2;++batch) for(int fuse=0;fuse<2;++fuse) for(int seg=1;seg<=64;++seg) {
            auto n=v[batch][fuse][seg].load();
            if(n) std::fprintf(stderr,"SF17 batch=%d fuse=%d seg=%d N=%d group=%d B=%d calls=%llu\\\\n",
                batch,fuse,seg,dim.load(),group.load(),block.load(),n);
        }
    }
};
SfCounts sf_counts;
} // namespace
'''+s[i:]
for batch,rows in enumerate(['B','RB']):
 for on,needle in enumerate(['kernels::dyn_conv2_add(tmp_, dyn_ + 2 * groups, 4LL * groups, D.base_a + 2 * N, x_, '+rows+',','kernels::dyn_conv2_add_norm_pack(tmp_']):
    pos=s.index(needle,s.index('bool Dflash2Drafter::'+('draft_pass(' if batch else 'draft(')))
    end=s.index(';',pos)+1
    s=s[:end]+f'\n            sf_counts.hit({batch},{on},segs.n,(int) N,c_.conv_group,B);'+s[end:]
s=s.replace(r'calls=%llu\\n',r'calls=%llu\n')
P("trace.cpp").write_text(s)
t='#include "basalt/kernels/pdl.hpp"\n'+P('../S0.14/actual_draft_parity.cpp').read_text()
t=t.replace('cudaStreamCreate(&S);','cudaStreamCreate(&S);\n    basalt::kernels::PdlScope pdl(true,true);').replace('{1, 4, 8}','{1,2,3,4,8,12,16,40}').replace('{8, 32, 128, 320}','{8,16,24,32,64,96,128,320}').replace('sg.n = 1; sg.row0[1] = Tc;', 'sg.n = Tc/8; for(int j=0;j<=sg.n;++j) sg.row0[j]=8*j;')
t=t.replace('for (int i = -5;', 'cudaMemcpy(dr,r.data(),r.size()*4,cudaMemcpyHostToDevice);\n                for (int i = -5;')
t=t.replace('cudaStreamDestroy(S);','std::printf("PDL %ld\\\\n",basalt::kernels::pdl_count());\n    if(!basalt::kernels::pdl_count()) ++fails;\n    cudaStreamDestroy(S);').replace(r'PDL %ld\\n',r'PDL %ld\n')
P("segments.cpp").write_text(t)

t=t.replace('    return fails ?',r'''    std::printf("PDL %ld\n",basalt::kernels::pdl_count());
    if(!basalt::kernels::pdl_count()) ++fails;
    cudaStreamDestroy(S);
    return fails ?''')
P("segments.cpp").write_text(t)
s=s.replace('v[batch][fused][segments].fetch_add(1, std::memory_order_relaxed);',r'''const auto hits = 1 + v[batch][fused][segments].fetch_add(1, std::memory_order_relaxed);
        if(hits==1 || hits%256==0) std::fprintf(stderr,"SF17 tick batch=%d fuse=%d seg=%d N=%d group=%d B=%d calls=%llu\n",
            (int)batch,(int)fused,segments,n,g,b,hits);''')
P("trace.cpp").write_text(s)

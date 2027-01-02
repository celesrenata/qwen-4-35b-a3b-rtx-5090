from pathlib import Path
import subprocess
B=Path('../S0.14/base')
D=Path('/tmp/sf33-celes/engine')
M='src/models/qwen4exp/'
V=M+'decode/verify/'
K='src/kernels/cuda/'
I='include/basalt/'
def patch(path,*edits):
 s=(B/path).read_text()
 for a,b in edits:
  assert s.count(a)==1,(path,a)
  s=s.replace(a,b)
 if (D/path).read_text()!=s:(D/path).write_text(s)
patch(M+'serve/batch.cpp',('if (bt_windows >= 256)', 'if (bt_windows >= (basalt::core::diagnostics().profile ? 16 : 256))'))
patch(V+'profile.cpp',('  hc0 up", "", "", ""','  hc0 up", "gate_up", "", ""'),
('        if (l + 1 < L) prof_sum_', '''        if (at(l,30)>at(l,19) && at(l,30)<at(l,20)) {
            const double gu=gap(at(l,30),at(l,19));
            prof_sum_[kind][30]+=gu;
            prof_sum_[kind][20]-=gu;
        }
        if (l + 1 < L) prof_sum_'''))
patch(V+'record_gdn.cpp',('        dec_gdn_rec_seg_split(ra,','        stamp(l,2);\n        dec_gdn_rec_seg_split(ra,'),
('        out_proj();\n        return true;\n    }\n    // conv, gates','        stamp(l,6);\n        out_proj();\n        return true;\n    }\n    // conv, gates'))
patch(I+'models/qwen4exp/kernels/native_router.hpp',('    uint32_t* plan_err = nullptr;', '    uint32_t* plan_err = nullptr;\n    int group_limit = 8;'))
patch(M+'kernels/resident_plan.cuh',('volatile uint32_t* plan_err) {','volatile uint32_t* plan_err, int group_limit = kGroupMaxEntries) {'),
('    __shared__ int32_t s_ids','    const int shift33 = group_limit == 16 ? 4 : 3;\n    static_assert(kGroupMaxEntries==8);\n    __shared__ int32_t s_ids'),
('(s_cnt[x[i]] + kGroupMaxEntries - 1) / kGroupMaxEntries','(s_cnt[x[i]] + group_limit - 1) >> shift33'),
('(cnt + kGroupMaxEntries - 1) / kGroupMaxEntries','(cnt + group_limit - 1) >> shift33'),
('ent_start + q * kGroupMaxEntries','ent_start + q * group_limit'))
patch(M+'kernels/native_router.cu',('p.plan, p.capx, nullptr, 0, p.plan_err);','p.plan, p.capx, nullptr, 0, p.plan_err, p.group_limit);'))
patch(V+'record.hpp',('    bool post(int64_t l);','    int64_t direct_layer=-1;\n    int direct_limit=0;\n    bool post(int64_t l);'))
patch(V+'record_layer.cpp',('#include "record.hpp"','#include "record.hpp"\n#include <cstdlib>'),
('                ResidentPlanArgs pa;', '''                ResidentPlanArgs pa;
                // Only this all-resident NVFP4 branch is paired with the direct kernels.
                if (v_.tile_type(l)==40 && K==8 && NE==256 && std::getenv("SF33_DIRECT")) {
                    direct_layer=l;
                    const auto* threshold=std::getenv("SF33_GROUP");
                    direct_limit=pa.group_limit=(threshold && n>=32 && n>=std::atoi(threshold)) ? 16 : 8;
                    if(l==0 && std::getenv("SF33_TRACE")) basalt::log::info("sf33","rows %d group %d",n,direct_limit);
                }'''))
patch(I+'kernels/moe_ffn.hpp',('    int pairs = 0;', '    int pairs = 0;\n    int direct_limit = 0;'))
patch(V+'record_moe.cpp',('gp, gs, gn, gd, gt, n * (int) K};','gp, gs, gn, gd, gt, n * (int) K, direct_layer==l ? direct_limit : 0};'),
('        basalt::kernels::moe::down_tile(ex, tp, h16, dst_buf, cs);','        stamp(l,30);\n        basalt::kernels::moe::down_tile(ex, tp, h16, dst_buf, cs);'))
patch(K+'expert_tma.cuh',('int PW_ = 1>','int PW_ = 1, bool DIRECT_ = false>'),
('    static constexpr bool F32 = F32_;','    static constexpr bool F32 = F32_, DIRECT = DIRECT_;'),
('    find_tile<C::TT>(P, tile, t3);\n    __syncwarp();\n    const int gi = t3[0], e0 = t3[1], n = t3[2];\n    __syncwarp();','''    int gi,e0,n;
    if constexpr(C::DIRECT) {
        // Each group is bounded by TT at planning time. One tile per group.
        gi = tile<*P.n_groups ? tile : -1;
        e0 = gi<0 ? 0 : P.start[gi];
        n = gi<0 ? 0 : P.start[gi+1]-e0;
    } else {
        find_tile<C::TT>(P,tile,t3);
        __syncwarp();
        gi=t3[0];e0=t3[1];n=t3[2];
        __syncwarp();
    }'''))
patch(K+'moe_tile.cu',('    if (p.pairs < kWideGateUp) {','''    if (p.direct_limit) {
        using Small33 = xt::TmaCfg<kHidden,4,8,4,true,256,4,true>;
        using Mid33 = xt::TmaCfg<kHidden,4,16,2,false,512,1,true>;
        using Slim33 = xt::TmaCfg<kHidden,4,8,2,false,512,2,true>;
        if (p.pairs<kWideGateUp) gate_up_one<Small33>(e,p,x,h,s);
        else {
            const int words=rows*kHidden/2;
            launch_pdl(rows_kernel,dim3((unsigned)((words+255)/256)),dim3(256),0,s,x,words,reinterpret_cast<uint32_t*>(xh));
            if(p.direct_limit==8 && std::getenv("SF33_SLIM")) gate_up_one<Slim33>(e,p,xh,h,s);
            else gate_up_one<Mid33>(e,p,xh,h,s);
        }
    } else if (p.pairs < kWideGateUp) {'''),
('    if (p.pairs < kWideDown) down_one<Down>', '''    using D8 = xt::TmaCfg<kFf,4,8,2,false,256,4,true>;
    using D16 = xt::TmaCfg<kFf,4,16,2,false,256,4,true>;
    if (p.direct_limit==16) down_one<D16>(e,p,h,y,(cudaStream_t)stream);
    else if (p.direct_limit==8) down_one<D8>(e,p,h,y,(cudaStream_t)stream);
    else if (p.pairs < kWideDown) down_one<Down>'''))


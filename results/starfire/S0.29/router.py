from backport import engine,base,edit
from pathlib import Path
r=engine.parent/'r'
for f in ['include/basalt/models/qwen4exp/kernels/native_router.hpp','src/models/qwen4exp/kernels/native_router.cu','tests/models/qwen4exp/kernels/route_plan_parity.cpp']:
 s=(r/Path(f).name).read_text()
 if f.endswith('.cu'):s=s.replace('p.plan_err, p.tally);','p.plan_err);')
 s=s.replace('#include "basalt/throw.hpp"',"#include <stdexcept>").replace("basalt::throw_invalid","throw std::invalid_argument").replace('basalt::throw_runtime("%s", ',"throw std::runtime_error(")
 (engine/f).write_text(s)
edit('include/basalt/models/qwen4exp/decode/verify.hpp',lambda s:s.replace('    uint32_t* h_plan_err_', '    uint32_t* route_done_ = nullptr;\n    uint32_t* h_plan_err_'))
p='src/models/qwen4exp/decode/verify/'
def lifecycle(s):
 s=s.replace('    if (arena_) cudaFree(arena_);','    if (route_done_) cudaFree(route_done_);\n    if (arena_) cudaFree(arena_);')
 return s.replace('    if (!dm_init(err))', '''    if (all_resident_ && route_done_ == nullptr &&
        (cudaMalloc((void**) &route_done_, sizeof(uint32_t)) != cudaSuccess ||
         cudaMemset(route_done_, 0, sizeof(uint32_t)) != cudaSuccess)) {
        cudaGetLastError();
        if (route_done_) cudaFree(route_done_);
        route_done_ = nullptr;
    }
    if (!dm_init(err))''')
edit(p+'lifecycle.cpp',lifecycle)
def layer(s):
 s='#include "basalt/core/diag.hpp"\n#include "basalt/log.hpp"\n'+s
 a=s.index('            if (sh_pair) {\n                bf16_gemv_fp32_mmvf_pair')
 b=s.index('        } catch',a)
 setup=s[s.index('                ResidentPlanArgs pa;',a):s.index('                native_router_plan(',a)]
 return s[:a]+'''            if (sh_pair && route_planned && v_.route_done_ != nullptr &&
                native_router_pair_plan_supported((int) N, (int) NE, (int) K, n) &&
                basalt::core::exp_flag("sf29_router", 1) != 0) {
'''+setup+'''                if (!l) basalt::log::info("basalt verify", "S029 paired router width %d", n);
                native_router_pair_plan_2048(v_.mixed_, N, (const uint16_t*) w_router->data, v_.logits_,
                                             (const uint16_t*) w_gi->data, v_.sh_g_, v_.ids_, v_.w_, n, g.norm_topk,
                                             pa, v_.route_done_, cs);
                if (sh_fork) cudaEventRecord(v_.ev_rg_, cs);
            } else {
'''+''.join('    '+line+'\n' for line in s[a:b].splitlines())+'''            }
'''+s[b:]
edit(p+'record_layer.cpp',layer)
edit('src/models/qwen4exp/serve/qfn_solo.cpp',lambda s:s.replace('    n = std::min(solo_n_, max_n);','''    if (df_on) max_n = std::min(max_n, std::max(1, (int) basalt::core::exp_flag("sf29_width", 8) - 1));
    n = std::min(solo_n_, max_n);'''))


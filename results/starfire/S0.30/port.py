from pathlib import Path
base=Path('../S0.14/base')
work=Path('/tmp/sf30-celes/engine')
def patch(f,*pairs):
 s=(base/f).read_text()
 for a,b in pairs:
  assert s.count(a)==1,(f,a)
  s=s.replace(a,b)
 if (work/f).read_text()!=s:(work/f).write_text(s)
patch('include/basalt/kernels/moe_ffn.hpp',('    int pairs = 0;\n};\nvoid gate_up_tile','    int pairs = 0;\n    int max_rows = 0;  // one occurrence per expert per token, zero if unknown\n};\nvoid gate_up_tile'))
patch('src/models/qwen4exp/decode/verify/record_moe.cpp',('gp, gs, gn, gd, gt, n * (int) K};','gp, gs, gn, gd, gt, n * (int) K, n};'),('basalt::kernels::moe::down_tile(ex, tp, h16, dst_buf, cs);','stamp(l, 30);\n        basalt::kernels::moe::down_tile(ex, tp, h16, dst_buf, cs);'))
patch('src/kernels/cuda/expert_tile.cuh',('    const int32_t* tok = nullptr;\n};','    const int32_t* tok = nullptr;\n    int bound = 0;\n};'),('    int before = 0;\n    for (int g0 = 0; g0 < ng; g0 += 32) {','''    // With unique top-k routing a group has at most one entry per row.
    if (P.bound > 0 && P.bound <= TT) {
        if (tile < ng && lane == 0) {
            s_t[0] = tile;
            s_t[1] = P.start[tile];
            s_t[2] = P.start[tile+1] - P.start[tile];
        }
        return;
    }
    int before = 0;
    for (int g0 = 0; g0 < ng; g0 += 32) {'''),('        before += __shfl_sync(0xffffffffu, inc, 31);','''        before += __shfl_sync(0xffffffffu, inc, 31);
        if (P.bound && tile < before) break;'''))
patch('src/kernels/cuda/moe_tile.cu',('#include "basalt/log.hpp"','#include "basalt/log.hpp"\n#include "basalt/core/diag.hpp"'),('    x.tok = p.tok;', '''    x.tok = p.tok;
    if (basalt::core::exp_flag("sf30_index", 1) != 0) x.bound = p.max_rows;'''),
 ('    if (p.pairs < kWideGateUp) {','''    if (p.pairs < (int) basalt::core::exp_flag("sf30_gate", kWideGateUp)) {'''),
 ('        if (p.pairs <= kMidGateUp) gate_up_one<GateUpMid>(e, p, xh, h, s);','''        using GateParallel = xt::TmaCfg<kHidden, 4, 16, 2, false, 512, 4>;
        if (basalt::core::exp_flag("sf30_pw", 0) && p.pairs <= kMidGateUp) gate_up_one<GateParallel>(e,p,xh,h,s);
        else if (p.pairs <= kMidGateUp) gate_up_one<GateUpMid>(e, p, xh, h, s);'''),
 ('    if (p.pairs < kWideDown) down_one<Down>(e, p, h, y, (cudaStream_t) stream);','''    using DownMid = xt::TmaCfg<kFf, 8, 8, 2, false, 256, 4>;
    if (p.pairs >= (int) basalt::core::exp_flag("sf30_down", 2048) && p.pairs < kWideDown)
        down_one<DownMid>(e,p,h,y,(cudaStream_t) stream);
    else if (p.pairs < kWideDown) down_one<Down>(e, p, h, y, (cudaStream_t) stream);'''))
patch('src/models/qwen4exp/decode/verify/profile.cpp',('"  hc0 up", "", "", ""};','"  hc0 up", "gate_up", "", ""};'),
 ('        if (l + 1 < L) prof_sum_', '''        if (at(l,30) > at(l,19) && at(l,30) < at(l,20)) {
            const double gu = gap(at(l,30),at(l,19));
            prof_sum_[kind][30] += gu;
            prof_sum_[kind][20] -= gu;
        }
        if (l + 1 < L) prof_sum_'''))
patch('src/models/qwen4exp/serve/batch.cpp',('if (bt_windows >= 256)', 'if (bt_windows >= (basalt::core::diagnostics().profile ? 16 : 256))'))


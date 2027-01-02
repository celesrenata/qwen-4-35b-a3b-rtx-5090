from pathlib import Path
import json
base=Path('../S0.14/base')
engine=Path('/tmp/sf29-celes/engine')
def edit(path,fn):
 s=(base/path).read_text()
 r=fn(s)
 assert r!=s,path
 if (engine/path).read_text()!=r:(engine/path).write_text(r)
def header(s):
 return s.replace('    std::vector<int64_t> from_;','''    // A single greedy graph is valid only for this fixed ring allocation.
    cudaGraphExec_t solo_graph_ = nullptr;
    bool solo_warm_ = false;
    int64_t solo_replays_ = 0;
    std::vector<int64_t> from_;''')
edit('include/basalt/models/qwen4exp/decode/dflash2.hpp',header)
for f in ('weights','sessions'):
 edit('src/models/qwen4exp/load/'+f+'.cpp',lambda s:s.replace('262144','263168') if s.count('262144')<=2 else s.replace('std::min(o.max_context, (int64_t) 262144)','std::min(o.max_context, (int64_t) 263168)'))
for f in ['include/basalt/kernels/dense_ops.hpp','src/kernels/cuda/dense_ops.cu','CMakeLists.txt']:
 edit(f,lambda s:(Path('../S0.14/ports')/f).read_text())
import shutil
for f in ['tests/kernels/dense_conv_norm_parity.cpp']:
 (engine/f).parent.mkdir(exist_ok=True,parents=True)
 shutil.copyfile(Path('../S0.14/ports')/f,engine/f)
def draft(s):
 s='#include "basalt/core/diag.hpp"\n'+s
 s=s.replace('Dflash2Drafter::~Dflash2Drafter() {','''Dflash2Drafter::~Dflash2Drafter() {
    if (solo_graph_) {
        cudaGraphExecDestroy(solo_graph_);
        basalt::log::info("basalt dflash2", "solo graph replays %lld", (long long) solo_replays_);
    }''')
 a=s.index('    kernels::WindowSegs segs;',s.index('bool Dflash2Drafter::draft('))
 b=s.index('    pdl.reset();',a)+len('    pdl.reset();')
 body=s[a:b].replace('        wg::norm_pack(x_, D.attn_norm','        if (!fuse || l == 0) wg::norm_pack(x_, D.attn_norm')
 body=body.replace('pos, s, c_.head_dim, false, cap_);','capture ? 0 : pos, s, c_.head_dim, false, cap_, capture ? pos3 : nullptr);')
 body=body.replace('gs.pos0 = pos;', 'gs.pos0 = capture ? 0 : pos;\n        if (capture) gs.pos_dev = pos3;').replace('gs.hi = pos + B;', 'gs.hi = gs.pos0 + B;')
 body=body.replace('{ std::lock_guard<std::mutex> guard(from_mu_); gs.min_pos = std::min(from_[(size_t) sess], pos); }','gs.min_pos = capture ? 0 : floor;').replace('att_cells_, nullptr, s, false,','att_cells_, nullptr, s, capture,')
 for letter,norm,r in [('a','D.post_norm','0'),('f','last ? norm_ : L_[(size_t) l + 1].attn_norm','last ? 1 : 0')]:
  tag=f'kernels::dyn_conv2_add(tmp_, dyn_ + 2 * groups, 4LL * groups, D.base_{letter} + 2 * N, x_, B, N, c_.conv_group, s, &segs);'
  assert body.count(tag)==1
  body=body.replace(tag,f'''if (fuse) {{
            {'const bool last = l + 1 == c_.layers;' if letter=='f' else ''}
            kernels::dyn_conv2_add_norm_pack(tmp_, dyn_ + 2 * groups, 4LL * groups, D.base_{letter} + 2 * N, x_,
                                             {norm}, c_.eps, act_, xn_, B, N, c_.conv_group, {r}, s, &segs);
        }} else {tag}''')
 body=body.replace('wg::norm_pack(x_, D.post_norm','if (!fuse) wg::norm_pack(x_, D.post_norm').replace('wg::norm_pack(x_ + N, norm_', 'if (!fuse) wg::norm_pack(x_ + N, norm_')
 assert 'capture ? pos3' in body
 return s[:a]+'''    int64_t floor;
    { std::lock_guard<std::mutex> guard(from_mu_); floor = std::min(from_[(size_t) sess], pos); }
    const bool fuse = basalt::core::exp_flag("sf29_fuse", 1) != 0;
    const bool eligible = rings_.size() == 1 && !draw_in && (floor == 0 || pos >= floor + c_.window)
                          && basalt::core::exp_flag("sf29_graph", 1) != 0;
    auto emit = [&](bool capture) {
'''+''.join('    '+line+'\n' for line in body.splitlines())+'''    };
    if (eligible && solo_warm_ && !solo_graph_) {
        if (!draft_ok(cudaStreamSynchronize(s), err)) return false;
        if (!draft_ok(cudaStreamBeginCapture(s, cudaStreamCaptureModeThreadLocal), err)) return false;
        emit(true);
        cudaGraph_t graph = nullptr;
        if (!draft_ok(cudaStreamEndCapture(s, &graph), err)) return false;
        size_t nodes = 0;
        cudaGraphGetNodes(graph, nullptr, &nodes);
        const auto status = cudaGraphInstantiateWithFlags(&solo_graph_, graph, 0);
        cudaGraphDestroy(graph);
        if (!draft_ok(status, err) || !draft_ok(cudaGraphUpload(solo_graph_, s), err)) return false;
        basalt::log::info("basalt dflash2", "S029 captured %zu nodes, fusion %d", nodes, (int) fuse);
    }
    if (eligible && solo_graph_) {
        if (!draft_ok(cudaGraphLaunch(solo_graph_, s), err)) return false;
        ++solo_replays_;
    } else {
        emit(false);
        if (eligible) solo_warm_ = true;
    }'''+s[b:]
edit('src/models/qwen4exp/decode/dflash2.cpp',draft)

def policy(s):
 s='#include "basalt/core/diag.hpp"\n'+s
 s=s.replace('const int cap = (e_.df_on || e_.dm_on) ? e_.S : e_.S_mtp;', '''const int limit = (int) basalt::core::exp_flag("sf29_width", 8);
    const int cap = e_.df_on ? std::min(e_.S, std::max(2, limit)) : (e_.dm_on ? e_.S : e_.S_mtp);''')
 s=s.replace('0.65f * cum.th() : cum.th();','0.65f * cum.th() : cum.th() * (e_.df_on ? (float) basalt::core::exp_flag("sf29_scale", 1) : 1.0f);')
 return s
edit('src/models/qwen4exp/serve/qfn_session.cpp',policy)

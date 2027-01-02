from pathlib import Path
B=Path('../S0.14/base')
D=Path('/tmp/sf31-celes/engine')
M='src/models/qwen4exp/'
V=M+'decode/verify/'
def patch(path,*edits):
 s=(B/path).read_text()
 for a,b in edits:
  assert s.count(a)==1,(path,a)
  s=s.replace(a,b)
 dest=D/path
 if dest.read_text()!=s:dest.write_text(s)
patch('include/basalt/models/qwen4exp/decode/verify.hpp',
('    bool capture_batch_rows(','''    // Called only at a prompt boundary after settling the previous window.
    bool release_prompt_graph() { return evict_batch_graph(-1); }
    bool capture_batch_rows('''),
('    std::map<int, uint64_t> bm_used_;','''    std::map<int, unsigned> bm_heat_;
    std::map<int, uint64_t> bm_used_;'''))
patch(V+'batch_capture.cpp',
('        if (used < at) { at = used; victim = r; }','''        // Only remove a graph of the current doorbell class. Never evict the in-flight row.
        if (kv.first != bkey(r)) continue;
        const auto h = bm_heat_.find(r);
        const uint64_t heat = h == bm_heat_.end() ? 0 : h->second;
        const uint64_t score = used + 8 * std::min<uint64_t>(heat, 32);
        if (score < at) { at = score; victim = r; }'''),
('    bm_used_.erase(victim);','    bm_used_.erase(victim);\n    bm_heat_.erase(victim);'))
patch(V+'batch_execution.cpp',
('#include <chrono>','#include <chrono>\n#include <cstdlib>'),
('    if (!room_for() || !room_for()) return false;', '''    static const bool trace31 = std::getenv("SF31_TRACE") != nullptr;
    static const bool rank31 = std::getenv("SF31_RANK") != nullptr;
    static const int cap31 = std::getenv("SF31_CAP") ? std::atoi(std::getenv("SF31_CAP")) : 0;
    if (trace31) basalt::log::info("sf31", "rows %d slots %d", R, S);
    if (cap31 >= 4 && exec_bm_.find(bkey(R)) == exec_bm_.end() &&
        batch_graph_charge() >= uint64_t(cap31)*kBatchGraphBytes)
        (void) evict_batch_graph(R);
    if (!room_for() || !room_for()) return false;'''),
('    bm_used_[R] = ++bm_tick_;','''    bm_used_[R] = ++bm_tick_;
    if (rank31) {
        if (bm_tick_ % 128 == 0) for (auto& it : bm_heat_) it.second >>= 1;
        ++bm_heat_[R];
    }'''))
patch(M+'serve/qfn_read.cpp',
('            e.clear();\n            if (!rt_.graph_room(rt_.dflash2.lane1_vmm_bytes(), e, "the block drafter\'s prompt lane") || !rt_.dflash2.lane1_map(e))\n                return false;', '''            // A fixed expert pool may return success from graph_room without freeing anything.
            // Retry only allocation failures, and only while a real graph can be reclaimed.
            if (std::getenv("SF31_RECLAIM")) {
                while (oom && rt_.ver.release_prompt_graph()) {
                    e.clear();
                    if (rt_.dflash2.lane1_map(e, &oom)) break;
                    if (!oom) return false;
                }
            }
            if (oom) {
                e.clear();
                if (!rt_.graph_room(rt_.dflash2.lane1_vmm_bytes(), e, "the block drafter's prompt lane") || !rt_.dflash2.lane1_map(e))
                    return false;
            }'''))
patch(M+'serve/qfn_session.cpp',
('    if (!e_.batch_graphs_warm || rows <= QfnEngine::kBatchGraphDense) return rows;', '''    static const int step31 = std::getenv("SF31_STEP") ? std::atoi(std::getenv("SF31_STEP")) : 0;
    if ((step31 == 2 || step31 == 4 || step31 == 8) && rows > 16 && e_.df_on && e_.ver.zero_doorbell())
        return rows / step31 * step31;
    if (!e_.batch_graphs_warm || rows <= QfnEngine::kBatchGraphDense) return rows;'''))
patch(M+'serve/qfn_serve.cpp',
('#include "qfn_session.hpp"','#include "qfn_session.hpp"\n#include <sstream>\n#include <cstdlib>'),
('    warm_host_planned_graphs();','''    warm_host_planned_graphs();
    if (const char* list = std::getenv("SF31_WARM"); list && *list && !solo() && !turns && ver.zero_doorbell() && df_on) {
        std::istringstream input(list);
        std::string err;
        size_t first=0, total=0, fr=0;
        if (basalt::core::gpu_mem_info(&first,&total) != cudaSuccess) return;
        const auto start31=Clock::now();
        int r=0,n=0;
        const int cap=std::getenv("SF31_CAP") ? std::atoi(std::getenv("SF31_CAP")) : 0;
        const int limit=(cap>=4 && cap<80) ? cap : 80;
        while (n<limit && input>>r) {
            if (r<1 || r>ver.max_t()) continue;
            if (basalt::core::gpu_mem_info(&fr,&total)!=cudaSuccess ||
                fr < (size_t(o.vram_reserve_mib + 384) << 20) ||
                first > fr + (352ull<<20)) break;
            if (!ver.capture_batch_rows(r,err)) {
                basalt::log::warn("sf31","warm stopped at %d: %s",r,err.c_str());
                break;
            }
            ++n;
        }
        basalt::core::gpu_mem_info(&fr,&total);
        basalt::log::info("sf31","warm %d shapes %.1f MiB %.1f ms",n,
            double(first>fr?first-fr:0)/1048576.,std::chrono::duration<double,std::milli>(Clock::now()-start31).count());
        return;
    }'''.replace('Clock::','std::chrono::steady_clock::')))

patch('include/basalt/models/qwen4exp/kernels/native_router.hpp',
('struct ResidentPlanArgs {','''struct ResidentPlanArgs {
    const float* pack_input = nullptr;
    uint32_t* pack_output = nullptr;'''))
patch(M+'kernels/native_router.cu',
('#include <cuda_runtime.h>','#include <cuda_runtime.h>\n#include <cuda_fp16.h>'),
('    for (int t = (int) threadIdx.y; t < n_tok; t += (int) blockDim.y)', '''    // CTA zero builds the resident plan. Each extra CTA packs one independent row.
    if (blockIdx.x != 0) {
        static_assert(kResidentPlanMax == 1024);
        const int i = (blockIdx.x-1)*1024 + threadIdx.y*32 + threadIdx.x;
        const int j = (i>>3)*16 + (i&7);
        const __half2 h = __floats2half2_rn(p.pack_input[j],p.pack_input[j+8]);
        p.pack_output[i] = *reinterpret_cast<const uint32_t*>(&h);
        return;
    }
    for (int t = (int) threadIdx.y; t < n_tok; t += (int) blockDim.y)'''),
('launch_pdl(fn, dim3(1), dim3(32, kResidentPlanMax / 32)', 'launch_pdl(fn, dim3(plan.pack_output ? n_tok+1 : 1), dim3(32, kResidentPlanMax / 32)'))
patch(V+'record.hpp',('    bool post(int64_t l);','    int64_t packed_layer = -1;\n    bool post(int64_t l);'))
patch(V+'record_layer.cpp',('#include "record.hpp"','#include "record.hpp"\n#include <cstdlib>'),
('                ResidentPlanArgs pa;', '''                ResidentPlanArgs pa;
                if (N == 2048 && n*K >= 256 && v_.tile_type(l)==40 && v_.xh16_ && std::getenv("SF31_PACK")) {
                    packed_layer=l;
                    pa.pack_input=v_.mixed_;
                    pa.pack_output=reinterpret_cast<uint32_t*>(v_.xh16_);
                    if (l==0 && std::getenv("SF31_TRACE")) basalt::log::info("sf31","pack %d",n);
                }'''))
patch('include/basalt/kernels/moe_ffn.hpp',('    int pairs = 0;', '    int pairs = 0;\n    bool packed = false;'))
patch(V+'record_moe.cpp',('gp, gs, gn, gd, gt, n * (int) K};','gp, gs, gn, gd, gt, n * (int) K, packed_layer==l};'))
patch('src/kernels/cuda/moe_tile.cu',('        launch_pdl(rows_kernel,','        if (!p.packed) launch_pdl(rows_kernel,'))


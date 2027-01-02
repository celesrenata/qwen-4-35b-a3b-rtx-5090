from pathlib import Path
def edit(name, old, new):
    p=Path("engine/src/models/qwen4exp")/name
    s=p.read_text()
    assert s.count(old)==1,old
    p.write_text(s.replace(old,new))
edit('load/qfn_run.cpp','const double bw = link_gbps(o.reproducible, &how);','''const double probe = link_gbps(o.reproducible, &how);
        const double forced = basalt::core::exp_flag("sf_stream", 0);
        if (forced && (o.peer_device >= 1 || split_mode || (forced != 4096 && forced != 5120))) {
            basalt::log::error("basalt generate", "invalid single-device stream experiment");
            return 1;
        }
        const double bw = forced ? 28.4 : probe;
        if (forced) {
            how = "diagnostic fixed";
            basalt::log::info("basalt generate", "SF probe=%.3f fixed=%.1f", probe, bw);
        }''')
edit('load/qfn_run.cpp','const int64_t sam = stream_all_min_for_gbps','''const double forced = basalt::core::exp_flag("sf_stream", 0);
        const int64_t sam = forced ? (int64_t) forced : stream_all_min_for_gbps''')
edit('load/qfn_run.cpp','basalt::prefill::Prefill::set_stream_all_min(sam);','''basalt::prefill::Prefill::set_stream_all_min(sam);
        if (forced) basalt::log::info("basalt generate", "SF plan threshold=%lld fraction=%.4f swaps=%d",
                                     (long long) sam, o.pcie_frac, (int) o.adapt_swaps);''')
edit('prefill/run.cpp','#include "run.hpp"','#include "run.hpp"\n#include "basalt/log.hpp"')
edit('prefill/run.cpp','    if (!start_stream()) return false;', '''    if (!start_stream()) return false;
    if (core::exp_flag("sf_stream", 0)) {
        uint64_t signature = 14695981039346656037ull;
        int missing = 0;
        if (m.host_res) {
            for (int64_t i = LB * g.n_expert; i < LE * g.n_expert; ++i) {
                const int32_t slot = m.host_res[i];
                signature = (signature ^ (uint32_t) slot) * 1099511628211ull;
                missing += slot < 0;
            }
        }
        basalt::log::info("basalt generate", "SF chunk T=%lld start=%lld ring=%d src=%d all=%d map=%llx missing=%d",
                          (long long) T, (long long) p0, (int) m.ring, (int) (m.src != nullptr), (int) stream_all,
                          (unsigned long long) signature, missing);
    }''')

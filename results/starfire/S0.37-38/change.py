from pathlib import Path
root=Path('engine/src/models/qwen4exp')
def put(f,a,b):
 s=f.read_text(); assert s.count(a)==1,a; f.write_text(s.replace(a,b))
f=root/'decode/verify/record_qsa.cpp'
put(f,'    if (qsaf_wide) {','''    // S0.38. Both branches must finish before the map can be populated.
    // Top-k is ordered on qs_[2]. Event 3 includes K and V appends.
    // Leave the query projection and its postprocessing independent.
    const bool overlap_kv = qsaf_wide && (v_.batch_rec_ ? v_.batch_stream_ : st.kv_mode == 1)
                            && basalt::core::exp_flag("sf38_overlap", 0) != 0;
    if (qsaf_wide) {''')
put(f,'        if (!kv_after_q) launch_wq();','''        if (overlap_kv) {
            cudaStream_t gather = v_.qs_[2];
            cudaStreamWaitEvent(gather, v_.qev_[3], 0);
            if (v_.batch_rec_)
                kv_stream_resolve_seg(seg_tab, v_.sel_, v_.step_, v_.cap_, s, gather);
            else
                qsa_kv_resolve(st, *v_.g_, v_.sel_, v_.step_, n, v_.cap_, gather);
            // The existing main-stream join now includes the selected pages.
            cudaEventRecord(v_.qev_[2], gather);
        }
        if (!kv_after_q) launch_wq();''')
put(f,'if (v_.batch_stream_) kv_stream_resolve_seg','if (v_.batch_stream_ && !overlap_kv) kv_stream_resolve_seg')
put(f,'    qsa_kv_resolve(st, *v_.g_, v_.sel_, v_.step_, n, v_.cap_, cs);','    if (!overlap_kv) qsa_kv_resolve(st, *v_.g_, v_.sel_, v_.step_, n, v_.cap_, cs);')
put(f,'        cudaEventRecord(v_.qev_[2], v_.qs_[2]);','        if (!overlap_kv) cudaEventRecord(v_.qev_[2], v_.qs_[2]);')
put(f, '#include "common.hpp"', '#include "common.hpp"\n#include "basalt/log.hpp"')
put(f,'            cudaStream_t gather = v_.qs_[2];','''            if (qi == 0)
                basalt::log::info("basalt", "sf38: recording KV fork batch=%d rows=%d", (int) v_.batch_rec_, n);
            cudaStream_t gather = v_.qs_[2];''')

import difflib,pathlib
def edit(name,anchor,repl):
 s=pathlib.Path('source',name).read_text()
 assert s.count(anchor)==1
 t=s.replace(anchor,repl)
 print(''.join(difflib.unified_diff(s.splitlines(True),t.splitlines(True),'a/'+name,'b/'+name)),end='')
edit('include/basalt/models/qwen4exp/decode/layer.hpp','void qsa_set_kv_resident(int64_t cells);','''void qsa_set_kv_resident(int64_t cells);
void qsa_set_small_fp8_window(bool enabled);''')
edit('src/models/qwen4exp/decode/layer.cpp','int64_t qsa_kv_resident_min() { return qsa_indexer_fp8() ? 40960 : 20480; }   // the width follows the budget','''// Configured once at startup. The per-slot verifier still checks the actual geometry.
static bool small_fp8_window = false;
void qsa_set_small_fp8_window(bool enabled) { small_fp8_window = enabled; }
int64_t qsa_kv_resident_min() { return qsa_indexer_fp8() && !small_fp8_window ? 40960 : 20480; }''')
edit('include/basalt/models/qwen4exp/kernels/kv_stream.hpp','inline std::string kv_stream_refusal(','''// Explicit 12-lane trials only. Never shrink a wide verifier or auto selection.
inline bool kv_small_fp8_window(int64_t batch, int64_t spec, int64_t cells, bool automatic, bool fp8) {
    if (!fp8 || automatic || batch != 12 || (spec != 4 && spec != 0) || (cells != 24576 && cells != 20480)) return false;
    auto shape = qsa_real_shapes();
    shape.idx_top_k *= 2;
    const auto width = qsa_selection_width(kTopkMaxCells, shape);
    return cells / shape.page_size >= kv_stream_window_slots(spec == 0 ? 1 : spec, width, shape.page_size);
}
inline std::string kv_stream_refusal(''')
edit('src/models/qwen4exp/load/qfn_run.cpp','    basalt::core::qsa_set_indexer_fp8(o.indexer_fp8);','''    basalt::core::qsa_set_indexer_fp8(o.indexer_fp8);
    basalt::core::qsa_set_small_fp8_window(basalt::kernels::kv_small_fp8_window(
        o.batch, o.spec, o.kv_resident, o.kv_resident_auto, o.indexer_fp8));''')

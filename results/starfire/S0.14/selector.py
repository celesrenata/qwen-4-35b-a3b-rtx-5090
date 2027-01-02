from pathlib import Path
import re
root=Path('qsa')
h=root/'include/basalt/models/qwen4exp/kernels/qsa.hpp'
s=h.read_text()
i=s.index('/// The selection width:')
j=s.index('/// THE PER-TOKEN',i)
s=s[:i]+'''/// Row stride includes the largest possible unfinished block.
inline int64_t qsa_selection_capacity(const QsaShapes& s) {
    return s.idx_top_k / s.idx_block * s.idx_block + s.idx_block - 1;
}

/// Rank complete blocks, then keep the entire visible tail.
inline int64_t qsa_selection_width(int64_t n_kv, const QsaShapes& s) {
    const int64_t tail = n_kv % s.idx_block;
    const int64_t budget = s.idx_top_k / s.idx_block * s.idx_block;
    return n_kv - tail <= budget ? n_kv : budget + tail;
}

'''+s[j:]
h.write_text(s)
for part in ('src/models/qwen4exp','include/basalt/models/qwen4exp','tests/models/qwen4exp'):
 for p in (root/part).rglob('*'):
    if p.suffix not in ('.cpp','.cu','.hpp','.cuh','.inc'):continue
    t=p.read_text()
    a=re.sub(r'qsa_selection_width\((?:[\w:]+::)?kTopkMaxCells, ', 'qsa_selection_capacity(',t)
    if a!=t:p.write_text(a)
k=root/'src/models/qwen4exp/kernels/qsa_select.cu'
s=k.read_text()
i=s.index('template <bool FP8 = false>')
s=s[:i]+'''constexpr uint32_t kTailOrderKey = 0xffffffffu;
__device__ __forceinline__ uint32_t block_order_key(float score, bool tail) {
    return tail ? kTailOrderKey : order_key(score);
}

'''+s[i:]
for a,b,n in [('order_key(sc[b])','block_order_key(sc[b], b == n_bid)',6),('order_key(sc[b0 + j])','block_order_key(sc[b0 + j], b0 + j == n_bid)',1),('order_key(sc[n_bid])','kTailOrderKey',1),('order_key(cur)','block_order_key(cur, i == tail_i)',1),('order_key(sc[lo + i])','block_order_key(sc[lo + i], i == tail_i)',1)]:
 assert s.count(a)==n,(a,s.count(a))
 s=s.replace(a,b)
k.write_text(s)
p=root/'tests/models/qwen4exp/kernels/qsa_topk_parity.cpp'
s=p.read_text().replace('int64_t block_size) {','int64_t block_size, int budget) {')
a=s.index('    const int32_t n_cells')
b=s.index('    return selected;',a)
s=s[:a]+'''    const int n = step[k::kStepNKv], full = n / block_size;
    std::vector<int32_t> blocks(full), selected;
    for (int i = 0; i < full; ++i) blocks[i] = i;
    std::sort(blocks.begin(), blocks.end(), [&](int a, int b) {
        return scores[a] == scores[b] ? a < b : scores[a] > scores[b];
    });
    blocks.resize(std::min<int>(full, budget / block_size));
    std::sort(blocks.begin(), blocks.end());
    for (int b : blocks) for (int c = 0; c < block_size; ++c) selected.push_back(b * block_size + c);
    for (int i = full * block_size; i < n; ++i) selected.push_back(i);
'''+s[b:]
s=s.replace('step, s.idx_block);','step, s.idx_block, s.idx_top_k);').replace('bool require_cluster = false)', 'bool require_cluster = false, int budget = 2048)').replace('const k::QsaShapes s = k::qsa_real_shapes();','k::QsaShapes s = k::qsa_real_shapes(); s.idx_top_k = budget;').replace('if (i == 0 || i == nq / 2 || i == nq - 1)', 'if (nq <= 16 || i == 0 || i == nq / 2 || i == nq - 1)')
s=s.replace('equal[at] = 0.25f;', 'equal[at] = is_tail ? -1.0e12f : 0.25f;')
i=s.index('    if (argc > 1')
s=s[:i]+'''    if (argc > 1 && std::strcmp(argv[1], "--both-budgets") == 0) {
        for (int budget : {2048, 4096})
            for (int n : {budget + 8, 8192, 131072, 262144, 1048576})
                for (int rows : {8, 20, 64})
                    if (!run_case(n, rows, 1, n, budget == 2048 && n >= 8192, false, budget)) return 1;
        return 0;
    }
'''+s[i:]
p.write_text(s)

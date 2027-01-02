from pathlib import Path
p=Path('engine/include/basalt/models/qwen4exp/decode/verify.hpp')
s=p.read_text().replace('    uint64_t bkey(int S) const { return (uint64_t) S << 32 | (ar_off_ ? (1ull << 63) : 0ull); }','''    // Keep row-only warmups in the concurrent class. A one-slot execution
    // in the tuned range must capture its own unmodified graph.
    bool sf46_multi_ = true;
    bool sf46_tuned(int r) const {
        return r > 8 && r < 32 && std::getenv("SF46_CONCURRENT") != nullptr;
    }
    uint64_t bkey(int S) const {
        return (uint64_t) S << 32 | (ar_off_ ? (1ull << 63) : 0ull)
            | (sf46_tuned(S) && !sf46_multi_ ? 1ull : 0ull);
    }''')
assert 'bool sf46_multi_' in s
p.write_text('#include <cstdlib>\n'+s)
d=Path('engine/src/models/qwen4exp/decode/verify')
p=d/'batch_execution.cpp';s=p.read_text().replace('    // a row count\'s graphs are captured','''    sf46_multi_ = S > 1;
    if (std::getenv("SF46_AUDIT")) {
        const auto key46 = bkey(R);
        if (((key46 & 1ull) != 0) != (sf46_tuned(R) && S == 1)) { err="SF46 graph mismatch"; return false; }
        static thread_local bool seen46[2][32] = {};
        if (R < 32 && !seen46[S>1][R]) {
            seen46[S>1][R] = true;
            basalt::log::info("sf46","rows=%d slots=%d quad=%d solo_key=%d",R,S,int(sf46_tuned(R) && S>1),int(key46 & 1ull));
        }
    }
    // a row count's graphs are captured''')
assert 'SF46_AUDIT' in s;p.write_text(s)
p=d/'record_moe.cpp';s=p.read_text();x='direct_layer==l ? direct_limit : 0};'
assert s.count(x)==1
s=s.replace(x,'''direct_layer==l ? direct_limit : 0};
        if (l==0 && std::getenv("SF46_AUDIT"))
            basalt::log::info("sf46","capture rows=%d batch=%d quad=%d",int(n),int(v_.batch_rec_),int(tp.direct_limit && v_.batch_rec_ && v_.sf46_multi_ && v_.sf46_tuned(n)));''')
s=s.replace('xh16_, h16, cs);','xh16_, h16, cs, v_.batch_rec_ && v_.sf46_multi_ && v_.sf46_tuned(n));')
assert s.count('v_.sf46_multi_')==2;p.write_text(s)
p=Path('engine/include/basalt/kernels/moe_ffn.hpp')
s=p.read_text().replace('uint16_t* xh, uint16_t* h, void* stream);','uint16_t* xh, uint16_t* h, void* stream, bool quad46 = false);')
assert s.count('quad46')==1;p.write_text(s)
p=Path('engine/src/kernels/cuda/moe_tile.cu');s=p.read_text().replace('uint16_t* xh, uint16_t* h, void* stream) {','uint16_t* xh, uint16_t* h, void* stream, bool quad46) {')
s=s.replace('const int mode = tune ? std::atoi(tune) : 0;', 'const int mode = quad46 ? 2 : (tune ? std::atoi(tune) : 0);')
assert s.count('quad46')==2;p.write_text(s)

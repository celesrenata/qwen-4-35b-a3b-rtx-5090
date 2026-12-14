// tests/models/qwen4exp/kernels/photon_attn_bench.cpp - PHOTON microbenchmark: NVFP4 vs INT8 prompt attention at the
// Qwen4-35B-A3B QSA geometry (16 heads, 2 KV heads, head_dim 256, page 4, idx_block 4, 2,051-cell selections).
// Links the engine's own kernels unmodified, so the same program built from series.up07-r0d (v2 `prompt_attn_kernel<5>`)
// and from series.photon-v3 (v3 warp kernel) compares the two on identical inputs.
//
// Inputs: ctx = total KV length after the chunk, nq = chunk queries (positions ctx-nq .. ctx-1), selection = synthetic
// (as qsa_prompt_attn_parity: a recent window plus slowly drifting older cells) unless --ids FILE gives captured cells
// (BASALT_QSA_DUMP format: int64 {qsa_index, p0, T, cap} then T x cap int32; the record picked by --rec N).
// KV values: random normals encoded as real NVFP4 blocks (nvfp4_oracle.hpp); the INT8 pools are the same decoded values
// re-quantized to int8 + fp16 scale per 64, so INT8 vs NVFP4 differ by the format's representation error only.
// A bench built on random values is NOT a captured-KV measurement; the line `kv_source=` says which one ran.
//
// --capture FILE: a PHOTON capture written by the engine (patch 0062, BASALT_PHOTON_DUMP): the real q, selected ids, page table and
// NVFP4 K/V pool bytes of one chunk of one layer. Overrides --ctx/--nq/--ids; kv_source=captured-r0mkv.
// Usage: photon_attn_bench [--ctx 32768] [--nq 16384] [--reps 5] [--arm all|nvfp4|int8] [--ids FILE --rec N] [--capture FILE]
//                          [--dump-out FILE] [--check 8]
// Output: one `PHOTON {json}` line per measured arm, plus `PHOTON-STATS` for the selection's block reuse.
#include "basalt/models/qwen4exp/kernels/qsa.hpp"
#include "basalt/models/qwen4exp/kernels/qsa_prompt_attn.hpp"
#include "basalt/models/qwen4exp/kernels/kv_q4.hpp"
#include "basalt/models/qwen4exp/shape.hpp"
#include "basalt/models/qwen4exp/prefill/kernels.hpp"
#include "nvfp4_oracle.hpp"

#include <cuda_fp16.h>
#include <cuda_runtime.h>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <set>
#include <string>
#include <vector>

namespace k = basalt::kernels;

namespace {
void ck(cudaError_t e, const char* w) {
    if (e != cudaSuccess) { std::fprintf(stderr, "%s: %s\n", w, cudaGetErrorString(e)); std::exit(2); }
}
template <typename T> T* up(const std::vector<T>& h) {
    T* d = nullptr;
    ck(cudaMalloc(&d, h.size() * sizeof(T) + 64), "malloc");
    ck(cudaMemcpy(d, h.data(), h.size() * sizeof(T), cudaMemcpyHostToDevice), "upload");
    return d;
}
float h2f(uint16_t b) { __half h; *reinterpret_cast<uint16_t*>(&h) = b; return __half2float(h); }
uint16_t f2h(float f) { __half h = __float2half(f); return *reinterpret_cast<uint16_t*>(&h); }
uint64_t fnv1a(const void* p, size_t bytes) {
    const unsigned char* b = (const unsigned char*) p;
    uint64_t h = 0xcbf29ce484222325ull;
    for (size_t i = 0; i < bytes; ++i) { h ^= b[i]; h *= 0x100000001b3ull; }
    return h;
}
struct Args {
    int64_t ctx = 32768, nq = 16384;
    int reps = 5, check = 8, rec = 0;
    std::string arm = "all", ids, dump, capture;
};

// time `fn` reps times after a warm-up; per-call ms from events
template <typename F> double time_ms(F&& fn, int reps) {
    fn();
    ck(cudaDeviceSynchronize(), "warm");
    cudaEvent_t a, b;
    cudaEventCreate(&a); cudaEventCreate(&b);
    cudaEventRecord(a);
    for (int r = 0; r < reps; ++r) fn();
    cudaEventRecord(b);
    ck(cudaEventSynchronize(b), "time");
    float ms = 0;
    cudaEventElapsedTime(&ms, a, b);
    return ms / reps;
}
}  // namespace

// CPU-only self-test (no device): the NVFP4 oracle round-trip and the int8 re-quantization used for the INT8 arm.
static int selftest() {
    std::mt19937 rng(7);
    std::normal_distribution<float> nd(0.f, 1.5f);
    double worst_fp4 = 0, worst_i8 = 0;
    for (int t = 0; t < 2000; ++t) {
        float v[32];
        for (auto& x : v) x = nd(rng);
        k::block_q4_0 b;
        nvfp4::block_from_values(v, b);
        float mx0 = 0, mx1 = 0;
        for (int j = 0; j < 16; ++j) { mx0 = std::max(mx0, std::fabs(v[j])); mx1 = std::max(mx1, std::fabs(v[16 + j])); }
        for (int j = 0; j < 32; ++j) {
            const double e = std::fabs((double) nvfp4::value_of(b, j) - v[j]) / std::max(1e-6f, j < 16 ? mx0 : mx1);
            worst_fp4 = std::max(worst_fp4, e);   // E2M1 step is at most 2/6 of the group max (rounding half of that)
        }
        const float sc = [&] { float m = 0; for (float x : v) m = std::max(m, std::fabs(x)); return m / 127.f; }();
        for (float x : v) worst_i8 = std::max(worst_i8, (double) std::fabs(x - std::lrintf(x / sc) * sc) / (sc * 127.0));
    }
    std::printf("selftest: nvfp4 worst |err|/group_max = %.4f (bound 0.34), int8 worst |err|/max = %.5f (bound 0.0040)\n", worst_fp4, worst_i8);
    const bool ok = worst_fp4 <= 0.34 && worst_i8 <= 0.0040;
    std::printf("selftest %s\n", ok ? "PASS" : "FAIL");
    return ok ? 0 : 1;
}

int main(int argc, char** argv) {
    for (int i = 1; i < argc; ++i) if (std::string(argv[i]) == "--selftest") return selftest();
    int ndev = 0;
    if (cudaGetDeviceCount(&ndev) != cudaSuccess || ndev == 0) { std::printf("no CUDA device: skipped\n"); return 77; }
    Args A;
    for (int i = 1; i < argc; ++i) {
        const std::string a = argv[i];
        auto nx = [&]() -> const char* { return i + 1 < argc ? argv[++i] : ""; };
        if (a == "--ctx") A.ctx = std::atoll(nx());
        else if (a == "--nq") A.nq = std::atoll(nx());
        else if (a == "--reps") A.reps = std::atoi(nx());
        else if (a == "--arm") A.arm = nx();
        else if (a == "--ids") A.ids = nx();
        else if (a == "--rec") A.rec = std::atoi(nx());
        else if (a == "--dump-out") A.dump = nx();
        else if (a == "--capture") A.capture = nx();
        else if (a == "--check") A.check = std::atoi(nx());
    }
    // the Qwen4-35B-A3B copy of the kernels (16 query heads over 2 KV heads); qsa_real_shapes() is Flash-Next's 24
    basalt::models::qwen4exp::active_shape_index_ref() = basalt::models::qwen4exp::kA3bShape;
    k::QsaShapes s = k::qsa_real_shapes();
    s.n_head = 16;
    const int64_t HD = s.head_dim, NKV = s.n_head_kv, NH = s.n_head, PS = s.page_size;
    int64_t ctx = A.ctx, nq = A.nq;
    // captured chunk (real q, ids, page table, NVFP4 pool bytes), if any
    std::vector<float> cap_q;
    std::vector<int32_t> cap_ids, cap_tab;
    std::vector<unsigned char> cap_k, cap_v;
    int64_t cap_cap = 0, cap_p0 = 0, cap_layer = 0;
    if (!A.capture.empty()) {
        FILE* f = std::fopen(A.capture.c_str(), "rb");
        int64_t h[8];
        if (!f || std::fread(h, sizeof h, 1, f) != 1 || h[0] != 0x50484f544f4e3031ll || h[5] != NH || h[7] != 144) {
            std::fprintf(stderr, "bad capture %s\n", A.capture.c_str()); return 2;
        }
        cap_layer = h[1]; cap_p0 = h[2]; nq = h[3]; cap_cap = h[4];
        const int64_t npg = h[6], pbytes = 144 * NKV * PS;
        cap_q.resize((size_t) (nq * NH * HD)); cap_ids.resize((size_t) (nq * cap_cap)); cap_tab.resize((size_t) npg);
        cap_k.resize((size_t) (npg * pbytes)); cap_v.resize(cap_k.size());
        bool ok = std::fread(cap_q.data(), 4, cap_q.size(), f) == cap_q.size() && std::fread(cap_ids.data(), 4, cap_ids.size(), f) == cap_ids.size() &&
                  std::fread(cap_tab.data(), 4, cap_tab.size(), f) == cap_tab.size() && std::fread(cap_k.data(), 1, cap_k.size(), f) == cap_k.size() &&
                  std::fread(cap_v.data(), 1, cap_v.size(), f) == cap_v.size();
        std::fclose(f);
        if (!ok) { std::fprintf(stderr, "short capture\n"); return 2; }
        ctx = cap_p0 + nq;
    }
    const bool captured = !A.capture.empty();
    int32_t max_ph = 0;
    for (int32_t t : cap_tab) max_ph = std::max(max_ph, t);
    const int64_t pages = captured ? (int64_t) cap_tab.size() : (ctx + PS - 1) / PS;
    const int64_t rows = captured ? ((int64_t) max_ph + 1) * NKV * PS : pages * NKV * PS;
    std::mt19937 rng(4242);
    std::normal_distribution<float> nd(0.f, 1.f);
    int dev = 0; cudaGetDevice(&dev);
    cudaDeviceProp prop; cudaGetDeviceProperties(&prop, dev);
    std::printf("PHOTON-ENV device=%s cc=%d.%d ctx=%lld nq=%lld hist=%lld heads=%lld kvheads=%lld hd=%lld page=%lld\n", prop.name,
                prop.major, prop.minor, (long long) ctx, (long long) nq, (long long) (ctx - nq), (long long) NH, (long long) NKV,
                (long long) HD, (long long) PS);

    // ---- selections
    int64_t cap = captured ? cap_cap : k::qsa_selection_width(ctx, s);
    std::vector<int32_t> ids, steps((size_t) (nq * k::kStepCount), 0);
    const char* kv_source = captured ? "captured-r0mkv" : "synthetic-random";
    const char* sel_source = captured ? "captured" : "synthetic";
    if (captured) {
        ids = cap_ids;
        for (int64_t i = 0; i < nq; ++i) steps[i * k::kStepCount + k::kStepWidth] = (int32_t) k::qsa_selection_width(cap_p0 + i + 1, s);
        std::printf("PHOTON-ENV capture: layer=%lld p0=%lld T=%lld cap=%lld\n", (long long) cap_layer, (long long) cap_p0, (long long) nq, (long long) cap);
    } else if (!A.ids.empty()) {
        FILE* f = std::fopen(A.ids.c_str(), "rb");
        if (!f) { std::fprintf(stderr, "cannot open %s\n", A.ids.c_str()); return 2; }
        int64_t head[4];
        for (int r = 0;; ++r) {
            if (std::fread(head, sizeof head, 1, f) != 1) { std::fprintf(stderr, "record %d not found\n", A.rec); return 2; }
            const size_t n = (size_t) (head[2] * head[3]);
            if (r == A.rec) { ids.resize(n); if (std::fread(ids.data(), 4, n, f) != n) return 2; break; }
            std::fseek(f, (long) (n * 4), SEEK_CUR);
        }
        std::fclose(f);
        cap = head[3];
        const int64_t T = head[2], p0 = head[1];
        std::printf("PHOTON-ENV captured selection: qsa_index=%lld p0=%lld T=%lld cap=%lld\n", (long long) head[0], (long long) p0,
                    (long long) T, (long long) cap);
        if (T != nq) { std::fprintf(stderr, "--nq must equal the record's T (%lld)\n", (long long) T); return 2; }
        for (int64_t i = 0; i < nq; ++i) steps[i * k::kStepCount + k::kStepWidth] = (int32_t) k::qsa_selection_width(p0 + i + 1, s);
        sel_source = "captured-ids";
    } else {
        ids.assign((size_t) (nq * cap), 0);
        std::vector<int32_t> old_cells;
        for (int64_t i = 0; i < nq; ++i) {
            const int64_t pos = ctx - nq + i, nkv = pos + 1;
            const int64_t w = k::qsa_selection_width(nkv, s);
            int32_t* sel = ids.data() + i * cap;
            steps[i * k::kStepCount + k::kStepWidth] = (int32_t) w;
            if (w == nkv) { for (int64_t c = 0; c < w; ++c) sel[c] = (int32_t) c; continue; }
            const int64_t recent = 512, older = w - recent;
            if ((int64_t) old_cells.size() != older) {
                std::vector<int32_t> all((size_t) (nkv - recent));
                for (int64_t c = 0; c < nkv - recent; ++c) all[c] = (int32_t) c;
                std::shuffle(all.begin(), all.end(), rng);
                old_cells.assign(all.begin(), all.begin() + older);
            } else {
                std::uniform_int_distribution<int64_t> pick(0, older - 1), any(0, nkv - recent - 1);
                for (int r = 0; r < older / 32; ++r) old_cells[pick(rng)] = (int32_t) any(rng);
            }
            std::vector<int32_t> v(old_cells);
            for (int64_t c = nkv - recent; c < nkv; ++c) v.push_back((int32_t) c);
            std::sort(v.begin(), v.end());
            std::copy(v.begin(), v.end(), sel);
        }
    }
    // block reuse (selected-block repeats): per 8-query tile, unique 4-cell blocks vs total reads; and the union's size
    {
        int64_t reads = 0, uniq = 0, tiles = 0, over = 0, maxu = 0;
        for (int64_t t0 = 0; t0 + 8 <= nq; t0 += 8) {
            std::set<int32_t> u;
            for (int64_t i = t0; i < t0 + 8; ++i) {
                const int64_t w = steps[i * k::kStepCount + k::kStepWidth];
                for (int64_t c = 0; c < w; ++c) { u.insert(ids[i * cap + c] / s.idx_block); ++reads; }
            }
            uniq += (int64_t) u.size(); ++tiles; maxu = std::max<int64_t>(maxu, (int64_t) u.size());
            over += (int64_t) u.size() > 1280;
        }
        std::printf("PHOTON-STATS {\"sel_source\":\"%s\",\"tiles\":%lld,\"cell_reads_per_tile_avg\":%.1f,\"unique_blocks_per_tile_avg\":%.1f,"
                    "\"block_reuse_ratio\":%.3f,\"max_union\":%lld,\"tiles_over_ULIMIT_1280\":%lld}\n",
                    sel_source, (long long) tiles, tiles ? (double) reads / tiles : 0.0, tiles ? (double) uniq / tiles : 0.0,
                    uniq ? (double) reads / s.idx_block / uniq : 0.0, (long long) maxu, (long long) over);
    }

    // ---- KV: NVFP4 blocks, and the INT8 image of the same decoded values
    std::vector<k::block_q4_0> kf4((size_t) rows * 8), vf4((size_t) rows * 8);
    {
        std::vector<float> vals(32);
        if (captured) {   // the captured bytes go to their physical pages; unreferenced pages stay zero
            const int64_t pbytes = 144 * NKV * PS;
            for (size_t pg = 0; pg < cap_tab.size(); ++pg) {
                std::memcpy(reinterpret_cast<unsigned char*>(kf4.data()) + (size_t) cap_tab[pg] * pbytes, cap_k.data() + pg * pbytes, (size_t) pbytes);
                std::memcpy(reinterpret_cast<unsigned char*>(vf4.data()) + (size_t) cap_tab[pg] * pbytes, cap_v.data() + pg * pbytes, (size_t) pbytes);
            }
        } else
        for (auto* pool : {&kf4, &vf4})
            for (auto& b : *pool) { for (auto& x : vals) x = nd(rng) * 1.5f; nvfp4::block_from_values(vals.data(), b); }
    }
    std::vector<int8_t> kq, vq;
    std::vector<uint16_t> ksc, vsc;
    const bool want_i8 = A.arm == "all" || A.arm == "int8";
    if (want_i8) {
        kq.resize((size_t) rows * HD); vq.resize(kq.size()); ksc.resize((size_t) rows * 4); vsc.resize(ksc.size());
        for (int w = 0; w < 2; ++w) {
            const auto& src = w == 0 ? kf4 : vf4;
            auto& dq = w == 0 ? kq : vq;
            auto& ds = w == 0 ? ksc : vsc;
            for (int64_t r = 0; r < rows; ++r)
                for (int g = 0; g < 4; ++g) {   // int8 scale per 64 values
                    float v[64]; float mx = 0;
                    for (int j = 0; j < 64; ++j) { v[j] = nvfp4::value_of(src[r * 8 + (g * 64 + j) / 32], (g * 64 + j) % 32); mx = std::max(mx, std::fabs(v[j])); }
                    const float sc = mx > 0 ? mx / 127.f : 1.f;
                    const uint16_t sh = f2h(sc); const float sq = h2f(sh);
                    ds[r * 4 + g] = sh;
                    for (int j = 0; j < 64; ++j) dq[r * HD + g * 64 + j] = (int8_t) std::lrintf(std::max(-127.f, std::min(127.f, v[j] / sq)));
                }
        }
    }
    std::vector<int32_t> table(pages);
    for (int64_t i = 0; i < pages; ++i) table[i] = (int32_t) i;
    if (captured) table = cap_tab; else std::shuffle(table.begin(), table.end(), rng);
    std::vector<float> q((size_t) (nq * NH * HD));
    if (captured) q = cap_q; else for (auto& x : q) x = nd(rng) * 2.0f;
    std::vector<float> qfull((size_t) (nq * NH * 2 * HD));
    for (auto& x : qfull) x = 3.0f * nd(rng);

    k::QsaAttnPools p4, p8;
    p4.k_q4 = reinterpret_cast<uint8_t*>(up(kf4)); p4.v_q4 = reinterpret_cast<uint8_t*>(up(vf4)); p4.kv_fp4 = true;
    p4.page_table = up(table);
    if (want_i8) { p8.k_q = up(kq); p8.v_q = up(vq); p8.k_scale = up(ksc); p8.v_scale = up(vsc); p8.page_table = p4.page_table; }
    const int32_t* d_ids = up(ids);
    const int32_t* d_steps = up(steps);
    const float* d_q = up(q);
    const float* d_qfull = up(qfull);
    float *d_o4 = nullptr, *d_o8 = nullptr, *d_qrot = nullptr;
    uint16_t* d_o16 = nullptr;
    ck(cudaMalloc(&d_o4, nq * NH * HD * 4), "malloc");
    ck(cudaMalloc(&d_o8, nq * NH * HD * 4), "malloc");
    ck(cudaMalloc(&d_qrot, nq * NH * HD * 4), "malloc");
    ck(cudaMalloc(&d_o16, nq * NH * HD * 2), "malloc");
    const uint64_t sb = k::qsa_prompt_union_scratch_bytes(nq);
    void* scratch = nullptr;
    ck(cudaMalloc(&scratch, sb + 256), "malloc");
    std::printf("PHOTON-ENV kv_source=%s sel_source=%s cap=%lld union_scratch_bytes=%llu\n", kv_source, sel_source, (long long) cap,
                (unsigned long long) sb);

    // FP64 reference on a sample of (query, head): NVFP4 values as stored
    auto ref_sample = [&](int64_t i, int64_t h, std::vector<double>& out) {
        const int64_t kvh = h / (NH / NKV), w = steps[i * k::kStepCount + k::kStepWidth];
        const int32_t* sel = ids.data() + i * cap;
        std::vector<double> sco((size_t) w);
        double mx = -1e300;
        for (int64_t c = 0; c < w; ++c) {
            const int64_t cell = sel[c], row = ((int64_t) table[cell / PS] * NKV + kvh) * PS + cell % PS;
            double a = 0;
            for (int64_t d = 0; d < HD; ++d) a += (double) q[(i * NH + h) * HD + d] * nvfp4::value_of(kf4[row * 8 + d / 32], (int) (d % 32));
            sco[c] = a / 16.0; mx = std::max(mx, sco[c]);
        }
        double l = 0;
        for (auto& x : sco) { x = std::exp(x - mx); l += x; }
        out.assign(HD, 0.0);
        for (int64_t c = 0; c < w; ++c) {
            const int64_t cell = sel[c], row = ((int64_t) table[cell / PS] * NKV + kvh) * PS + cell % PS;
            for (int64_t d = 0; d < HD; ++d) out[d] += sco[c] / l * nvfp4::value_of(vf4[row * 8 + d / 32], (int) (d % 32));
        }
    };
    auto err_vs_ref = [&](const std::vector<float>& o, double& max_abs, double& scale) {
        max_abs = 0; scale = 0;
        std::vector<double> r;
        const int64_t step = std::max<int64_t>(1, nq / std::max(1, A.check));
        for (int64_t i = nq - 1; i >= 0 && (nq - 1 - i) / step < A.check; i -= step)
            for (int64_t h = 0; h < NH; h += 5) {
                ref_sample(i, h, r);
                for (int64_t d = 0; d < HD; ++d) {
                    scale = std::max(scale, std::fabs(r[d]));
                    max_abs = std::max(max_abs, std::fabs((double) o[(size_t) ((i * NH + h) * HD + d)] - r[d]));
                }
            }
    };

    const double kv_mib = (double) rows * 8 * 18 * 2 / 1048576.0;
    // ---- arm: NVFP4 through the engine's dispatcher (v2 `prompt_attn_kernel<5>` at U7, v3 warp kernel where present)
    if (A.arm == "all" || A.arm == "nvfp4") {
        auto run4 = [&]() {   // as qsa.cpp does for NVFP4 at U7: the caller rotates q first; the kernel launch is what is timed here
            if (!k::qsa_prompt_attn_batch(d_q, p4, d_ids, d_steps, cap, s, d_o4, nq, nullptr)) { std::fprintf(stderr, "batch refused\n"); std::exit(2); }
        };
        const double ms = time_ms(run4, A.reps);
        std::vector<float> o((size_t) (nq * NH * HD));
        ck(cudaMemcpy(o.data(), d_o4, o.size() * 4, cudaMemcpyDeviceToHost), "down");
        double e, sc; err_vs_ref(o, e, sc);
        std::printf("PHOTON {\"arm\":\"nvfp4_batch\",\"ctx\":%lld,\"nq\":%lld,\"ms_per_launch\":%.4f,\"max_abs_err_vs_fp64\":%.3e,\"out_scale\":%.3f,\"hash\":\"%016llx\",\"kv_pool_mib\":%.1f}\n",
                    (long long) ctx, (long long) nq, ms, e, sc, (unsigned long long) fnv1a(o.data(), o.size() * 4), kv_mib);
        if (!A.dump.empty()) { FILE* f = std::fopen((A.dump + ".nvfp4_batch.f32").c_str(), "wb"); std::fwrite(o.data(), 4, o.size(), f); std::fclose(f); }
        // gated entry (v3 only: false at U7). q is UNROTATED; timed as one launch
        if (k::qsa_prompt_attn_gated(d_q, p4, d_ids, d_steps, cap, s, d_qfull, d_o16, nq, nullptr)) {
            auto rung = [&]() { k::qsa_prompt_attn_gated(d_q, p4, d_ids, d_steps, cap, s, d_qfull, d_o16, nq, nullptr); };
            const double msg = time_ms(rung, A.reps);
            std::printf("PHOTON {\"arm\":\"nvfp4_gated\",\"ctx\":%lld,\"nq\":%lld,\"ms_per_launch\":%.4f,\"timing_only\":%s}\n", (long long) ctx, (long long) nq, msg, captured ? "true" : "false");
        } else std::printf("PHOTON {\"arm\":\"nvfp4_gated\",\"ctx\":%lld,\"nq\":%lld,\"refused\":true}\n", (long long) ctx, (long long) nq);
    }
    // ---- arm: INT8 union / split-D (the INT8 reference path of qsa.cpp), same values re-quantized
    if (want_i8) {
        auto run8 = [&]() {
            if (!k::qsa_prompt_attn_union(d_q, p8, d_ids, d_steps, cap, s, d_o8, nullptr, nullptr, nq, scratch, sb, nullptr)) {
                std::fprintf(stderr, "union refused\n"); std::exit(2);
            }
        };
        const double ms = time_ms(run8, A.reps);
        std::vector<float> o((size_t) (nq * NH * HD));
        ck(cudaMemcpy(o.data(), d_o8, o.size() * 4, cudaMemcpyDeviceToHost), "down");
        double e, sc; err_vs_ref(o, e, sc);
        std::printf("PHOTON {\"arm\":\"int8_union\",\"ctx\":%lld,\"nq\":%lld,\"ms_per_launch\":%.4f,\"max_abs_err_vs_fp64_nvfp4_values\":%.3e,\"out_scale\":%.3f,\"hash\":\"%016llx\",\"kv_pool_mib\":%.1f}\n",
                    (long long) ctx, (long long) nq, ms, e, sc, (unsigned long long) fnv1a(o.data(), o.size() * 4),
                    (double) rows * (256 + 8) * 2 / 1048576.0);
        if (!A.dump.empty()) { FILE* f = std::fopen((A.dump + ".int8_union.f32").c_str(), "wb"); std::fwrite(o.data(), 4, o.size(), f); std::fclose(f); }
    }
    ck(cudaDeviceSynchronize(), "end");
    return 0;
}

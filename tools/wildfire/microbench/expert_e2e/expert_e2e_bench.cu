// OVERDRIVE phase 2 FEAT-008: end-to-end expert benchmark (docs/TENSORFIRE_E2E_PLAN.md, phase-2 section). Option A: this program links the engine's own
// kernel translation units (native_expert_grouped, prefill::mmq, prefill::fused::group, prefill::fp4) and launches them from plain device buffers and
// descriptors, with no Verifier and no model. Shipped by patch 0008 as tests/models/qwen4exp/prefill/expert_e2e_bench.cu (target qwen4exp_expert_e2e_bench).
// Needs a GPU; it is built on gremlin-1 and never run by the build. Run only inside an authorized window.
//
//   qwen4exp_expert_e2e_bench --pack PACK --routing ROUTING.txt --out-json OUT.json --out-dir DIR [--layer L] [--arms 1,2,3,4]
//                             [--reps N] [--warmup N] [--seed S] [--graph] [--no-dump]
//
// Inputs: the R0 pack's `experts` section read-only (one layer's 256 NVFP4 blobs, 1,769,488 bytes each: gate rows, up rows, down rows, FP32 {s_gate, s_up,
// s_down, 0} tail) and a routing file written by tools/wildfire/expert_e2e/routing.py:
//   BASALT-E2E-ROUTING 1
//   geometry <n_expert> <k>
//   case <label> <M> <M*k expert ids, token-major, distinct within a token>
// Arms, each over the same blobs, activations and routed ids, full path from the routed hidden state to the weighted sum per token:
//   1  DP4A decode path: quantize_q8_1_rows, plan, native_expert_grouped (engine), weighted accumulation
//   2  INT8 MMQ prompt path: plan, mmq::quantize, mmq gate/up, mmq::swiglu, mmq::quantize, mmq down (engine), weighted accumulation
//   3  native NVFP4 prompt path: fp4::quantize_tokens, fused::group, fp4::plan_blocks, fp4::run_batch (engine), weighted accumulation
//   4  small-batch native FP4 candidate (the only new tensor-core kernels here): fp4::quantize_tokens, plan, 16-row mma tiles with no 64-row padding, fused
//      SwiGLU, fp4::quantize_tokens of H, down, weighted accumulation
// Harness code (not engine code): the plan kernel (counting sort of the routed pairs by expert, one block), the weighted accumulation kernel and the
// arm-4 kernels. Arms 1, 2 and 4 plan with the harness kernel, arm 3 with the engine's fused::group; every arm's plan runs on the device with no host sync.
#include <cuda_runtime.h>
#include <fcntl.h>
#include <unistd.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <functional>
#include <random>
#include <sstream>
#include <string>
#include <vector>
#include "basalt/kernels/iq_kernels.hpp"
#include "basalt/models/qwen4exp/prefill/moe_fused.hpp"
#include "basalt/prefill/moe_fp4.hpp"
#include "basalt/prefill/moe_mmq.hpp"
namespace k = basalt::kernels;
namespace fp4 = basalt::prefill::fp4;
namespace mmq = basalt::prefill::mmq;
namespace fused = basalt::prefill::fused;
namespace {
constexpr int kN = 2048, kFF = 512, kTypeNvfp4 = 40;
constexpr int kMaxExperts = 1024;
#define CK(x) do { cudaError_t e_ = (x); if (e_ != cudaSuccess) { std::fprintf(stderr, "%s:%d %s\n", __FILE__, __LINE__, cudaGetErrorString(e_)); std::exit(2); } } while (0)
// ---------------------------------------------------------------------------------------------------------------- device code (harness)
struct Plan {
    int32_t* n_groups = nullptr;                 // distinct experts with rows
    int32_t* grp_start = nullptr;                // [cap + 1] first sorted row of each group; groups past n_groups are empty (start = R)
    int32_t* ent_dst = nullptr;                  // [R] sorted row -> pair index (token * k + j): the row of `parts` it writes
    int32_t* ent_tok = nullptr;                  // [R] sorted row -> token
    unsigned long long* grp_ptr = nullptr;       // [cap] gate/up matrix (blob start) of each group
    unsigned long long* grp_ptr_dn = nullptr;    // [cap] down matrix of each group
    float* tails = nullptr;                      // [4 cap] {s_gate, s_up, s_down, 0} of each group
};
// One block: counting sort of the R routed pairs by expert. The order of the rows inside an expert is the pair order (deterministic).
__global__ void plan_kernel(const int32_t* ids, int R, int K, int E, const uint8_t* pool, size_t stride, size_t down_off, size_t tail_off, int cap, Plan p) {
    __shared__ int32_t cnt[kMaxExperts], first[kMaxExperts], cur[kMaxExperts], gexp[kMaxExperts];
    for (int e = threadIdx.x; e < E; e += blockDim.x) { cnt[e] = 0; cur[e] = 0; }
    __syncthreads();
    for (int i = threadIdx.x; i < R; i += blockDim.x) {
        const int e = ids[i];
        if (e >= 0 && e < E) atomicAdd(&cnt[e], 1);
    }
    __syncthreads();
    if (threadIdx.x == 0) {
        int g = 0, run = 0;
        for (int e = 0; e < E; ++e) {
            first[e] = run;
            if (cnt[e] > 0 && g < cap) {
                gexp[g] = e;
                p.grp_start[g] = run;
                p.grp_ptr[g] = (unsigned long long) (pool + (size_t) e * stride);
                p.grp_ptr_dn[g] = (unsigned long long) (pool + (size_t) e * stride + down_off);
                ++g;
            }
            run += cnt[e];
        }
        for (int j = g; j <= cap; ++j) p.grp_start[j] = run;
        for (int j = g; j < cap; ++j) {
            gexp[j] = -1;
            p.grp_ptr[j] = (unsigned long long) pool;
            p.grp_ptr_dn[j] = (unsigned long long) (pool + down_off);
        }
        *p.n_groups = g;
        for (int i = 0; i < R; ++i) {
            const int e = ids[i];
            if (e < 0 || e >= E) continue;
            const int pos = first[e] + cur[e]++;
            p.ent_dst[pos] = i;
            p.ent_tok[pos] = i / K;
        }
    }
    __syncthreads();
    for (int g = threadIdx.x; g < cap; g += blockDim.x) {
        float4 t = make_float4(0.f, 0.f, 0.f, 0.f);
        if (gexp[g] >= 0) t = *(const float4*) (pool + (size_t) gexp[g] * stride + tail_off);
        ((float4*) p.tails)[g] = t;
    }
}
// out[t] = w[t,0] * parts[row(t,0)] then fmaf in k order (the order native_moe_combine's contract names); slot null: row = pair index
__global__ void combine_kernel(const float* parts, const int32_t* slot, const float* w, float* out, int K, int n) {
    const int t = blockIdx.x;
    for (int c = threadIdx.x; c < n; c += blockDim.x) {
        float acc = 0.f;
        for (int j = 0; j < K; ++j) {
            const int i = t * K + j;
            const float v = parts[(size_t) (slot ? slot[i] : i) * n + c];
            acc = j == 0 ? __fmul_rn(w[i], v) : fmaf(w[i], v, acc);
        }
        out[(size_t) t * n + c] = acc;
    }
}
// the engine's block-scaled E2M1 mma tile (prefill/moe_fp4.cu mma_fp4): c += A (16 rows x 64 values) * B (64 x 8 weight rows)
__device__ __forceinline__ void mma_fp4(float* c, const unsigned* a, unsigned b0, unsigned b1, unsigned sfa, unsigned sfb) {
    constexpr unsigned short kId = 0;
    asm volatile("mma.sync.aligned.kind::mxf4nvf4.block_scale.scale_vec::4X.m16n8k64.row.col.f32.e2m1.e2m1.f32.ue4m3 "
                 "{%0,%1,%2,%3}, {%4,%5,%6,%7}, {%8,%9}, {%0,%1,%2,%3}, {%10}, {%11,%12}, {%13}, {%14,%15};\n"
                 : "+f"(c[0]), "+f"(c[1]), "+f"(c[2]), "+f"(c[3])
                 : "r"(a[0]), "r"(a[1]), "r"(a[2]), "r"(a[3]), "r"(b0), "r"(b1), "r"(sfa), "h"(kId), "h"(kId), "r"(sfb), "h"(kId), "h"(kId));
}
// weight scale bytes as the engine feeds them: bit 7 ignored, 0x7F (NaN in hardware) as 0
__device__ __forceinline__ unsigned sane_scales(unsigned v) {
    v &= 0x7f7f7f7fu;
    return v & ~__vcmpeq4(v, 0x7f7f7f7fu);
}
// the engine's tail-scaled SwiGLU (prefill/moe_fp4.cu swiglu_tail), same instruction sequence
__device__ __forceinline__ float swiglu_tail(float g, float u, float4 s) {
    float g1, u1, t, e, d, rc, q, pp, h;
    asm("mul.rn.ftz.f32 %0, %1, %2;" : "=f"(g1) : "f"(g), "f"(s.x));
    asm("mul.rn.ftz.f32 %0, %1, %2;" : "=f"(u1) : "f"(u), "f"(s.y));
    asm("mul.rn.ftz.f32 %0, %1, 0fBFB8AA3B;" : "=f"(t) : "f"(g1));
    asm("ex2.approx.ftz.f32 %0, %1;" : "=f"(e) : "f"(t));
    asm("add.rn.ftz.f32 %0, %1, 0f3F800000;" : "=f"(d) : "f"(e));
    asm("rcp.approx.ftz.f32 %0, %1;" : "=f"(rc) : "f"(d));
    asm("mul.rn.ftz.f32 %0, %1, %2;" : "=f"(q) : "f"(g1), "f"(rc));
    asm("mul.rn.ftz.f32 %0, %1, %2;" : "=f"(pp) : "f"(u1), "f"(q));
    asm("mul.rn.ftz.f32 %0, %1, %2;" : "=f"(h) : "f"(s.z), "f"(pp));
    return h;
}
// Arm 4, gate/up + SwiGLU. grid (ff / 32, cap groups), 4 warps: a warp owns 8 gate rows and the same 8 up rows. A rows are tokens' planes (quantize_tokens:
// codes [token][cols / 2], scales [token][cols / 16], one FP32 scale per token); an expert's rows go through 16-row tiles, a partial tile reads its last row.
__global__ void small_gu_kernel(const unsigned long long* grp_ptr, const int32_t* grp_start, const int32_t* n_groups, const int32_t* ent_tok,
                                const uint8_t* a_codes, const uint8_t* a_scales, const float* a_gs, const float* tails, float* H, int cols, int ff) {
    const int g = blockIdx.y;
    if (g >= *n_groups) return;
    const int r0 = grp_start[g], cnt = grp_start[g + 1] - r0;
    const uint8_t* blob = (const uint8_t*) grp_ptr[g];
    const float4 tail = ((const float4*) tails)[g];
    const int lane = threadIdx.x & 31, grp = lane >> 2, tig = lane & 3, sfa_row = ((lane & 1) << 3) | (lane >> 2);
    const int n0 = blockIdx.x * 32 + (threadIdx.x >> 5) * 8;
    const size_t row_bytes = (size_t) (cols / 64) * 36;
    const uint8_t* wg = blob + (size_t) (n0 + grp) * row_bytes;
    const uint8_t* wu = blob + (size_t) (ff + n0 + grp) * row_bytes;
    for (int m0 = 0; m0 < cnt; m0 += 16) {
        const int ta = ent_tok[r0 + min(m0 + grp, cnt - 1)], tb = ent_tok[r0 + min(m0 + grp + 8, cnt - 1)], ts = ent_tok[r0 + min(m0 + sfa_row, cnt - 1)];
        float cg[4] = {}, cu[4] = {};
        for (int k0 = 0; k0 < cols; k0 += 64) {
            const uint8_t* ap = a_codes + (size_t) ta * (cols / 2) + k0 / 2 + 4 * tig;
            const uint8_t* bp = a_codes + (size_t) tb * (cols / 2) + k0 / 2 + 4 * tig;
            const unsigned a[4] = {*(const unsigned*) ap, *(const unsigned*) bp, *(const unsigned*) (ap + 16), *(const unsigned*) (bp + 16)};
            const unsigned sfa = *(const unsigned*) (a_scales + (size_t) ts * (cols / 16) + k0 / 16);
            const uint8_t* pg = wg + (size_t) (k0 / 64) * 36;
            const uint8_t* pu = wu + (size_t) (k0 / 64) * 36;
            mma_fp4(cg, a, *(const unsigned*) (pg + 4 + 4 * tig), *(const unsigned*) (pg + 20 + 4 * tig), sfa, sane_scales(*(const unsigned*) pg));
            mma_fp4(cu, a, *(const unsigned*) (pu + 4 + 4 * tig), *(const unsigned*) (pu + 20 + 4 * tig), sfa, sane_scales(*(const unsigned*) pu));
        }
#pragma unroll
        for (int h = 0; h < 2; ++h) {
            const int row = m0 + grp + 8 * h;
            if (row >= cnt) continue;
            const float gs = a_gs[ent_tok[r0 + row]];
#pragma unroll
            for (int j = 0; j < 2; ++j)
                H[(size_t) (r0 + row) * ff + n0 + 2 * tig + j] = swiglu_tail(__fmul_rn(cg[2 * h + j], gs), __fmul_rn(cu[2 * h + j], gs), tail);
        }
    }
}
// Arm 4, down. grid (n_embd / 32, cap groups). A rows are H's planes in sorted-row order; the result row goes to its pair index (`parts` [R][n_embd]).
__global__ void small_dn_kernel(const unsigned long long* grp_ptr_dn, const int32_t* grp_start, const int32_t* n_groups, const int32_t* ent_dst,
                                const uint8_t* a_codes, const uint8_t* a_scales, const float* a_gs, float* parts, int n_embd, int ff) {
    const int g = blockIdx.y;
    if (g >= *n_groups) return;
    const int r0 = grp_start[g], cnt = grp_start[g + 1] - r0;
    const uint8_t* w = (const uint8_t*) grp_ptr_dn[g];
    const int lane = threadIdx.x & 31, grp = lane >> 2, tig = lane & 3, sfa_row = ((lane & 1) << 3) | (lane >> 2);
    const int n0 = blockIdx.x * 32 + (threadIdx.x >> 5) * 8;
    const size_t row_bytes = (size_t) (ff / 64) * 36;
    const uint8_t* wr = w + (size_t) (n0 + grp) * row_bytes;
    for (int m0 = 0; m0 < cnt; m0 += 16) {
        const int ra = r0 + min(m0 + grp, cnt - 1), rb = r0 + min(m0 + grp + 8, cnt - 1), rs = r0 + min(m0 + sfa_row, cnt - 1);
        float c[4] = {};
        for (int k0 = 0; k0 < ff; k0 += 64) {
            const uint8_t* ap = a_codes + (size_t) ra * (ff / 2) + k0 / 2 + 4 * tig;
            const uint8_t* bp = a_codes + (size_t) rb * (ff / 2) + k0 / 2 + 4 * tig;
            const unsigned a[4] = {*(const unsigned*) ap, *(const unsigned*) bp, *(const unsigned*) (ap + 16), *(const unsigned*) (bp + 16)};
            const unsigned sfa = *(const unsigned*) (a_scales + (size_t) rs * (ff / 16) + k0 / 16);
            const uint8_t* p = wr + (size_t) (k0 / 64) * 36;
            mma_fp4(c, a, *(const unsigned*) (p + 4 + 4 * tig), *(const unsigned*) (p + 20 + 4 * tig), sfa, sane_scales(*(const unsigned*) p));
        }
#pragma unroll
        for (int h = 0; h < 2; ++h) {
            const int row = m0 + grp + 8 * h;
            if (row >= cnt) continue;
            const float gs = a_gs[r0 + row];
            const size_t dst = (size_t) ent_dst[r0 + row] * n_embd + n0 + 2 * tig;
            parts[dst] = __fmul_rn(c[2 * h], gs);
            parts[dst + 1] = __fmul_rn(c[2 * h + 1], gs);
        }
    }
}
// ---------------------------------------------------------------------------------------------------------------- host: pack and routing
struct PackExperts {
    uint64_t offset = 0, bytes = 0;   // the `experts` section
    uint64_t layer_off = 0, blob_bytes = 0;
    int n_expert = 0;
};
bool read_at(int fd, void* dst, size_t n, uint64_t off) {
    size_t done = 0;
    while (done < n) {
        const ssize_t r = pread(fd, (char*) dst + done, std::min<size_t>(n - done, 1u << 30), (off_t) (off + done));
        if (r <= 0) return false;
        done += (size_t) r;
    }
    return true;
}
// BASALTMF v2: 64-byte header {magic[8], version u32, n u32, total u64, pad[40]}, then n entries {name[64], offset u64, bytes u64, sha[32], pad[16]}
bool find_experts(int fd, int layer, PackExperts& pe, std::string& err) {
    std::vector<uint8_t> hdr(64 << 10);
    if (!read_at(fd, hdr.data(), hdr.size(), 0)) { err = "cannot read the pack header"; return false; }
    uint32_t version, n;
    std::memcpy(&version, &hdr[8], 4);
    std::memcpy(&n, &hdr[12], 4);
    if (std::memcmp(hdr.data(), "BASALTMF", 8) != 0 || version != 2 || 64 + (size_t) n * 128 > hdr.size()) { err = "not a BASALTMF v2 pack"; return false; }
    uint64_t lay_off = 0, lay_bytes = 0;
    bool have_e = false, have_l = false;
    for (uint32_t i = 0; i < n; ++i) {
        const uint8_t* e = &hdr[64 + (size_t) i * 128];
        const std::string name((const char*) e, strnlen((const char*) e, 64));
        uint64_t off, bytes;
        std::memcpy(&off, e + 64, 8);
        std::memcpy(&bytes, e + 72, 8);
        if (name == "experts") { pe.offset = off; pe.bytes = bytes; have_e = true; }
        if (name == "experts.layout") { lay_off = off; lay_bytes = bytes; have_l = true; }
    }
    if (!have_e || !have_l) { err = "the pack has no experts / experts.layout section"; return false; }
    std::string text(lay_bytes, '\0');
    if (!read_at(fd, text.data(), lay_bytes, lay_off)) { err = "cannot read experts.layout"; return false; }
    std::istringstream in(text);
    std::string line;
    while (std::getline(in, line)) {
        if (line.empty()) continue;
        if (line[0] == '#') {
            const size_t at = line.find("n_expert ");
            if (at != std::string::npos) pe.n_expert = std::atoi(line.c_str() + at + 9);
            continue;
        }
        long l, gu, d;
        unsigned long long off, bb;
        if (std::sscanf(line.c_str(), "%ld %ld %ld %llu %llu", &l, &gu, &d, &off, &bb) != 5) continue;
        if (l == layer) {
            if (gu != kTypeNvfp4 || d != kTypeNvfp4) { err = "layer " + std::to_string(layer) + " is not NVFP4/NVFP4"; return false; }
            pe.layer_off = off;
            pe.blob_bytes = bb;
            return pe.n_expert > 0;
        }
    }
    err = "layer " + std::to_string(layer) + " is not in experts.layout";
    return false;
}
struct Case {
    std::string label;
    int M = 0;
    std::vector<int32_t> ids;
};
bool read_routing(const std::string& path, int& E, int& K, std::vector<Case>& cases, std::string& err) {
    std::ifstream f(path);
    std::string line;
    if (!f || !std::getline(f, line) || line.rfind("BASALT-E2E-ROUTING 1", 0) != 0) { err = "bad routing file header"; return false; }
    while (std::getline(f, line)) {
        std::istringstream in(line);
        std::string tag;
        in >> tag;
        if (tag == "geometry") in >> E >> K;
        if (tag == "case") {
            Case c;
            in >> c.label >> c.M;
            c.ids.resize((size_t) c.M * K);
            for (auto& v : c.ids) in >> v;
            if (!in || c.M <= 0 || (long) c.M * K > 1024) { err = "bad case line " + c.label; return false; }
            cases.push_back(std::move(c));
        }
    }
    return E > 0 && K > 0 && !cases.empty();
}
// ---------------------------------------------------------------------------------------------------------------- host: device state and arms
template <typename T> T* dalloc(size_t n) {
    T* p = nullptr;
    CK(cudaMalloc(&p, n * sizeof(T) + 256));
    CK(cudaMemset(p, 0, n * sizeof(T) + 256));
    return p;
}
struct Marks {   // stage events of one run
    std::vector<cudaEvent_t> ev;
    std::vector<std::string> names;
    size_t used = 0;
    bool on = false;
    void init(size_t n) { ev.resize(n); for (auto& e : ev) CK(cudaEventCreate(&e)); names.assign(n, ""); }
    void reset() { used = 0; }
    void mark(cudaStream_t s, const char* name) {
        if (!on || used >= ev.size()) return;
        CK(cudaEventRecord(ev[used], s));
        names[used++] = name;
    }
};
struct Ctx {
    int E = 0, K = 0, M = 0, R = 0, cap = 0;
    const uint8_t* pool = nullptr;
    size_t stride = 0;
    k::NativeExpertLayout L;
    float* x = nullptr;          // [M][n_embd]
    int32_t* ids = nullptr;      // [R]
    float* w = nullptr;          // [R]
    float* out = nullptr;        // [M][n_embd]
    float* parts = nullptr;      // [R][n_embd]
    int32_t* iota = nullptr;     // [R]
    Plan plan;
    // arm 1
    uint8_t *xq8 = nullptr, *scr1 = nullptr;
    // arm 2
    uint8_t *xq_m = nullptr, *hq_m = nullptr;
    float *gu_m = nullptr, *h_m = nullptr;
    mmq::Context* mctx = nullptr;
    // arm 3 and 4
    uint8_t *a4x = nullptr, *a4h = nullptr;
    float *gsx = nullptr, *gsh = nullptr, *dm = nullptr, *h_f = nullptr;
    uint8_t* grp = nullptr;
    int32_t *slot = nullptr, *src = nullptr, *tile_off = nullptr, *blk_off = nullptr;
    uint16_t* h_bf16 = nullptr;
};
void do_plan(Ctx& c, cudaStream_t s) {
    plan_kernel<<<1, 256, 0, s>>>(c.ids, c.R, c.K, c.E, c.pool, c.stride, c.L.down_off, c.L.bytes - 16, c.cap, c.plan);
}
void do_combine(Ctx& c, cudaStream_t s, const int32_t* slot) {
    combine_kernel<<<c.M, 256, 0, s>>>(c.parts, slot, c.w, c.out, c.K, kN);
}
void arm1(Ctx& c, cudaStream_t s, Marks& mk) {
    mk.mark(s, "start");
    k::quantize_q8_1_rows(c.x, c.M, kN, c.xq8, s);
    mk.mark(s, "act_quant_q8_1");
    do_plan(c, s);
    mk.mark(s, "plan");
    k::native_expert_grouped(c.L, c.plan.grp_ptr, c.plan.grp_start, c.plan.n_groups, c.plan.ent_dst, c.plan.ent_tok, c.cap, c.R, c.xq8, c.scr1, c.parts, s, 0);
    mk.mark(s, "gate_up_swiglu_down");
    do_combine(c, s, nullptr);
    mk.mark(s, "accumulate");
}
void arm2(Ctx& c, cudaStream_t s, Marks& mk) {
    mk.mark(s, "start");
    do_plan(c, s);
    mk.mark(s, "plan");
    mmq::quantize(c.x, c.plan.ent_tok, c.xq_m, kTypeNvfp4, kN, kN, c.R, s);
    mk.mark(s, "act_quant_q8_1");
    mmq::Product gu;
    gu.w = c.pool; gu.type = kTypeNvfp4; gu.w_rows = 2 * kFF; gu.w_cols = kN; gu.n = c.cap; gu.xq = c.xq_m;
    gu.bounds = c.plan.grp_start; gu.ids = c.iota; gu.total_rows = c.R; gu.max_rows = c.M; gu.dst = c.gu_m; gu.ld_dst = 2 * kFF;
    gu.w_ptrs = (const void* const*) c.plan.grp_ptr;
    c.mctx->run(gu, s);
    mk.mark(s, "gate_up");
    mmq::swiglu(c.gu_m, c.h_m, c.R, kFF, false, s, c.plan.tails, c.plan.grp_start, c.cap);
    mk.mark(s, "swiglu");
    mmq::quantize(c.h_m, nullptr, c.hq_m, kTypeNvfp4, kFF, kFF, c.R, s);
    mk.mark(s, "h_quant_q8_1");
    mmq::Product dn;
    dn.w = c.pool; dn.type = kTypeNvfp4; dn.w_rows = kN; dn.w_cols = kFF; dn.n = c.cap; dn.xq = c.hq_m;
    dn.bounds = c.plan.grp_start; dn.ids = c.plan.ent_dst; dn.total_rows = c.R; dn.max_rows = c.M; dn.dst = c.parts; dn.ld_dst = kN;
    dn.w_ptrs = (const void* const*) c.plan.grp_ptr_dn;
    c.mctx->run(dn, s);
    mk.mark(s, "down");
    do_combine(c, s, nullptr);
    mk.mark(s, "accumulate");
}
void arm3(Ctx& c, cudaStream_t s, Marks& mk) {
    mk.mark(s, "start");
    fp4::quantize_tokens(c.x, c.M, kN, kN, c.a4x, c.gsx, s);
    mk.mark(s, "act_quant_fp4");
    fused::group(c.ids, c.R, c.K, c.E, c.grp, c.slot, c.src, s);
    const int32_t* off_dev = reinterpret_cast<const int32_t*>(c.grp) + c.E;   // tables layout of moe_fused.cu: cnt[E] at 0, off[E + 1] after it
    fp4::plan_blocks(off_dev, c.E, c.tile_off, c.blk_off, s);
    mk.mark(s, "plan");
    for (int e0 = 0; e0 < c.E; e0 += fp4::kMaxBatch) {
        fp4::Batch b;
        b.n = std::min(fp4::kMaxBatch, c.E - e0);
        for (int j = 0; j < b.n; ++j) b.blob[j] = c.pool + (size_t) (e0 + j) * c.stride;
        b.bounds = off_dev + e0; b.tile_off = c.tile_off + e0; b.blk_off = c.blk_off + e0;
        b.ids = c.src; b.a4x = c.a4x; b.gsx = c.gsx; b.tokens = c.M; b.total_rows = c.R;
        b.down_off = c.L.down_off; b.tail_off = c.L.bytes - 16;
        b.h_bf16 = c.h_bf16; b.a4h = c.a4h; b.gsh = c.gsh; b.dm = c.dm; b.n_embd = kN; b.ff = kFF;
        fp4::run_batch(b, s);
    }
    mk.mark(s, "gate_up_swiglu_hquant_down");
    combine_kernel<<<c.M, 256, 0, s>>>(c.dm, c.slot, c.w, c.out, c.K, kN);
    mk.mark(s, "accumulate");
}
void arm4(Ctx& c, cudaStream_t s, Marks& mk) {
    mk.mark(s, "start");
    fp4::quantize_tokens(c.x, c.M, kN, kN, c.a4x, c.gsx, s);
    mk.mark(s, "act_quant_fp4");
    do_plan(c, s);
    mk.mark(s, "plan");
    small_gu_kernel<<<dim3(kFF / 32, c.cap), 128, 0, s>>>(c.plan.grp_ptr, c.plan.grp_start, c.plan.n_groups, c.plan.ent_tok, c.a4x,
                                                          c.a4x + (size_t) c.M * (kN / 2), c.gsx, c.plan.tails, c.h_f, kN, kFF);
    mk.mark(s, "gate_up_swiglu");
    fp4::quantize_tokens(c.h_f, c.R, kFF, kFF, c.a4h, c.gsh, s);
    mk.mark(s, "h_quant_fp4");
    small_dn_kernel<<<dim3(kN / 32, c.cap), 128, 0, s>>>(c.plan.grp_ptr_dn, c.plan.grp_start, c.plan.n_groups, c.plan.ent_dst, c.a4h,
                                                         c.a4h + (size_t) c.R * (kFF / 2), c.gsh, c.parts, kN, kFF);
    mk.mark(s, "down");
    do_combine(c, s, nullptr);
    mk.mark(s, "accumulate");
}
double pct(std::vector<double> v, double q) {
    std::sort(v.begin(), v.end());
    return v[(size_t) std::min<double>((double) v.size() - 1, std::floor(q * (double) (v.size() - 1) + 0.5))];
}
std::string arr(const std::vector<double>& v) {
    std::string o = "[";
    for (size_t i = 0; i < v.size(); ++i) { char b[32]; std::snprintf(b, sizeof b, "%s%.3f", i ? "," : "", v[i]); o += b; }
    return o + "]";
}
void write_f32(const std::string& path, const std::vector<float>& v) {
    std::ofstream f(path, std::ios::binary);
    f.write((const char*) v.data(), (std::streamsize) (v.size() * 4));
}
}  // namespace
int main(int argc, char** argv) {
    std::string pack, routing, out_json = "expert_e2e.json", out_dir = ".";
    int layer = 20, reps = 100, warmup = 20, seed = 1;
    std::vector<int> arms = {1, 2, 3, 4};
    bool graph = false, dump = true;
    for (int i = 1; i < argc; ++i) {
        const std::string a = argv[i];
        auto val = [&]() -> const char* { if (i + 1 >= argc) { std::fprintf(stderr, "%s needs a value\n", a.c_str()); std::exit(2); } return argv[++i]; };
        if (a == "--pack") pack = val();
        else if (a == "--routing") routing = val();
        else if (a == "--out-json") out_json = val();
        else if (a == "--out-dir") out_dir = val();
        else if (a == "--layer") layer = std::atoi(val());
        else if (a == "--reps") reps = std::atoi(val());
        else if (a == "--warmup") warmup = std::atoi(val());
        else if (a == "--seed") seed = std::atoi(val());
        else if (a == "--graph") graph = true;
        else if (a == "--no-dump") dump = false;
        else if (a == "--arms") {
            arms.clear();
            std::istringstream in(val());
            std::string t;
            while (std::getline(in, t, ',')) arms.push_back(std::atoi(t.c_str()));
        } else { std::fprintf(stderr, "unknown argument %s\n", a.c_str()); return 2; }
    }
    if (pack.empty() || routing.empty()) { std::fprintf(stderr, "usage: %s --pack PACK --routing FILE [--out-json F] [--out-dir D] [--layer L] [--arms 1,2,3,4] [--reps N] [--warmup N] [--graph] [--no-dump]\n", argv[0]); return 2; }
    std::string err;
    int E = 0, K = 0;
    std::vector<Case> cases;
    if (!read_routing(routing, E, K, cases, err)) { std::fprintf(stderr, "routing: %s\n", err.c_str()); return 2; }
    const int fd = open(pack.c_str(), O_RDONLY);
    PackExperts pe;
    if (fd < 0 || !find_experts(fd, layer, pe, err)) { std::fprintf(stderr, "pack: %s\n", fd < 0 ? "cannot open" : err.c_str()); return 2; }
    if (pe.n_expert != E || E > kMaxExperts) { std::fprintf(stderr, "routing has %d experts, the pack %d\n", E, pe.n_expert); return 2; }
    Ctx c;
    c.L = k::native_expert_layout(kTypeNvfp4, kTypeNvfp4, kN, kFF);
    if (c.L.bytes != pe.blob_bytes) { std::fprintf(stderr, "blob %llu bytes in the pack, layout says %zu\n", (unsigned long long) pe.blob_bytes, c.L.bytes); return 2; }
    c.E = E; c.K = K;
    c.stride = k::native_expert_stride(kTypeNvfp4, pe.blob_bytes);
    cudaStream_t s;
    CK(cudaSetDevice(0));
    CK(cudaStreamCreateWithFlags(&s, cudaStreamNonBlocking));
    cudaDeviceProp prop;
    CK(cudaGetDeviceProperties(&prop, 0));
    {   // the layer's experts, read-only from the pack, to the device pool
        std::vector<uint8_t> host((size_t) E * pe.blob_bytes);
        if (!read_at(fd, host.data(), host.size(), pe.offset + pe.layer_off)) { std::fprintf(stderr, "cannot read the layer's expert blobs\n"); return 2; }
        uint8_t* pool = dalloc<uint8_t>((size_t) E * c.stride);
        for (int e = 0; e < E; ++e) CK(cudaMemcpy(pool + (size_t) e * c.stride, host.data() + (size_t) e * pe.blob_bytes, pe.blob_bytes, cudaMemcpyHostToDevice));
        c.pool = pool;
    }
    close(fd);
    const bool mmq_ok = mmq::built() && mmq::fits(kTypeNvfp4, 2 * kFF) && mmq::fits(kTypeNvfp4, kN);
    mmq::Context mctx;
    c.mctx = &mctx;
    int maxM = 0;
    for (const auto& cs : cases) maxM = std::max(maxM, cs.M);
    const int maxR = maxM * K;
    // buffers sized for the largest case
    c.x = dalloc<float>((size_t) maxM * kN); c.ids = dalloc<int32_t>(maxR); c.w = dalloc<float>(maxR);
    c.out = dalloc<float>((size_t) maxM * kN); c.parts = dalloc<float>((size_t) maxR * kN); c.iota = dalloc<int32_t>(maxR);
    const int capMax = std::min(E, maxR);
    c.plan.n_groups = dalloc<int32_t>(1); c.plan.grp_start = dalloc<int32_t>(capMax + 1); c.plan.ent_dst = dalloc<int32_t>(maxR);
    c.plan.ent_tok = dalloc<int32_t>(maxR); c.plan.grp_ptr = dalloc<unsigned long long>(capMax); c.plan.grp_ptr_dn = dalloc<unsigned long long>(capMax);
    c.plan.tails = dalloc<float>((size_t) 4 * capMax);
    c.xq8 = dalloc<uint8_t>((size_t) maxM * (kN / 32) * 36); c.scr1 = dalloc<uint8_t>(k::native_expert_scratch_bytes(c.L, maxR));
    c.xq_m = dalloc<uint8_t>(mmq::q8_bytes(maxR, kN)); c.hq_m = dalloc<uint8_t>(mmq::q8_bytes(maxR, kFF));
    c.gu_m = dalloc<float>((size_t) maxR * 2 * kFF); c.h_m = dalloc<float>((size_t) maxR * kFF);
    c.a4x = dalloc<uint8_t>(std::max(fp4::token_bytes(maxM, kN), fp4::token_bytes(maxR, kFF)));
    c.a4h = dalloc<uint8_t>(std::max(fp4::a4_bytes(maxR, kFF, E), fp4::token_bytes(maxR, kFF)));
    c.gsx = dalloc<float>(maxM); c.gsh = dalloc<float>(std::max<size_t>(fp4::scale_count(maxR, E), maxR));
    c.dm = dalloc<float>((size_t) maxR * kN); c.h_f = dalloc<float>((size_t) maxR * kFF); c.h_bf16 = dalloc<uint16_t>((size_t) maxR * kFF);
    c.grp = dalloc<uint8_t>(fused::group_bytes(maxR, E)); c.slot = dalloc<int32_t>(maxR); c.src = dalloc<int32_t>(maxR);
    c.tile_off = dalloc<int32_t>(E + 1); c.blk_off = dalloc<int32_t>(E + 1);
    {
        std::vector<int32_t> io((size_t) maxR);
        for (int i = 0; i < maxR; ++i) io[(size_t) i] = i;
        CK(cudaMemcpy(c.iota, io.data(), io.size() * 4, cudaMemcpyHostToDevice));
    }
    Marks mk;
    mk.init(16);
    std::string json = "{\"schema\":\"foxfire.expert_e2e.v1\",\"harness\":\"qwen4exp_expert_e2e_bench\",\"option\":\"A\",\"gpu\":\"";
    json += prop.name;
    json += "\",\"cc\":\"" + std::to_string(prop.major) + "." + std::to_string(prop.minor) + "\"";
    json += ",\"layer\":" + std::to_string(layer) + ",\"n_expert\":" + std::to_string(E) + ",\"k\":" + std::to_string(K) + ",\"n_embd\":" + std::to_string(kN) + ",\"ff\":" + std::to_string(kFF);
    json += ",\"reps\":" + std::to_string(reps) + ",\"warmup\":" + std::to_string(warmup) + ",\"seed\":" + std::to_string(seed) + ",\"mmq_available\":" + (mmq_ok ? "true" : "false");
    json += ",\"weights\":\"uniform 1/k router weights (a harness choice: the accumulate stage does not depend on the values)\",\"cases\":[";
    const char* arm_names[5] = {"", "dp4a_decode_native_expert_grouped", "int8_mmq_prompt", "native_nvfp4_prefill_fp4", "small_batch_native_fp4_candidate"};
    bool first_case = true;
    for (const auto& cs : cases) {
        c.M = cs.M; c.R = cs.M * K; c.cap = std::min(E, c.R);
        std::mt19937 rng((uint32_t) seed * 7919u + (uint32_t) cs.M);
        std::normal_distribution<float> nd(0.f, 1.f);
        std::vector<float> hx((size_t) c.M * kN), hw((size_t) c.R, 1.0f / (float) K);
        for (auto& v : hx) v = nd(rng);
        CK(cudaMemcpy(c.x, hx.data(), hx.size() * 4, cudaMemcpyHostToDevice));
        CK(cudaMemcpy(c.ids, cs.ids.data(), cs.ids.size() * 4, cudaMemcpyHostToDevice));
        CK(cudaMemcpy(c.w, hw.data(), hw.size() * 4, cudaMemcpyHostToDevice));
        if (dump) write_f32(out_dir + "/" + cs.label + "_x.f32", hx);
        json += std::string(first_case ? "" : ",") + "{\"label\":\"" + cs.label + "\",\"M\":" + std::to_string(cs.M) + ",\"rows\":" + std::to_string(c.R) + ",\"arms\":{";
        first_case = false;
        bool first_arm = true;
        for (const int a : arms) {
            std::function<void(cudaStream_t, Marks&)> fn;
            if (a == 1) fn = [&](cudaStream_t st, Marks& m) { arm1(c, st, m); };
            else if (a == 2) { if (!mmq_ok) continue; fn = [&](cudaStream_t st, Marks& m) { arm2(c, st, m); }; }
            else if (a == 3) fn = [&](cudaStream_t st, Marks& m) { arm3(c, st, m); };
            else if (a == 4) fn = [&](cudaStream_t st, Marks& m) { arm4(c, st, m); };
            else continue;
            json += std::string(first_arm ? "" : ",") + "\"" + std::to_string(a) + "\":{\"name\":\"" + arm_names[a] + "\"";
            first_arm = false;
            cudaEvent_t e0, e1;
            CK(cudaEventCreate(&e0)); CK(cudaEventCreate(&e1));
            mk.on = false;
            for (int i = 0; i < warmup; ++i) fn(s, mk);
            CK(cudaStreamSynchronize(s));
            CK(cudaGetLastError());
            std::vector<double> total;
            for (int i = 0; i < reps; ++i) {   // whole path, stream launches, no stage events
                CK(cudaEventRecord(e0, s));
                fn(s, mk);
                CK(cudaEventRecord(e1, s));
                CK(cudaEventSynchronize(e1));
                float ms = 0.f;
                CK(cudaEventElapsedTime(&ms, e0, e1));
                total.push_back((double) ms * 1000.0);
            }
            json += ",\"latency_us\":{\"median\":" + std::to_string(pct(total, 0.5)) + ",\"p10\":" + std::to_string(pct(total, 0.1)) + ",\"p90\":" + std::to_string(pct(total, 0.9)) +
                    ",\"min\":" + std::to_string(pct(total, 0.0)) + ",\"samples\":" + arr(total) + "}";
            // stage breakdown (events between stages; the events themselves add to the total)
            std::vector<std::vector<double>> stage;
            std::vector<std::string> stage_names;
            mk.on = true;
            for (int i = 0; i < std::min(reps, 50); ++i) {
                mk.reset();
                fn(s, mk);
                CK(cudaEventRecord(e1, s));
                CK(cudaEventSynchronize(e1));
                if (stage.empty()) { stage.assign(mk.used, {}); stage_names.assign(mk.names.begin(), mk.names.begin() + (long) mk.used); }
                for (size_t j = 1; j < mk.used; ++j) {
                    float ms = 0.f;
                    CK(cudaEventElapsedTime(&ms, mk.ev[j - 1], mk.ev[j]));
                    stage[j].push_back((double) ms * 1000.0);
                }
            }
            mk.on = false;
            json += ",\"stages_us_median\":{";
            for (size_t j = 1; j < stage.size(); ++j) json += std::string(j > 1 ? "," : "") + "\"" + stage_names[j] + "\":" + std::to_string(pct(stage[j], 0.5));
            json += "}";
            if (graph) {   // the whole arm as one CUDA graph (the decode path runs in graphs); a capture the engine's launchers do not allow is recorded, not hidden
                cudaGraph_t g = nullptr;
                cudaGraphExec_t ge = nullptr;
                cudaError_t ce = cudaStreamBeginCapture(s, cudaStreamCaptureModeRelaxed);
                if (ce == cudaSuccess) {
                    fn(s, mk);
                    ce = cudaStreamEndCapture(s, &g);
                    if (ce == cudaSuccess) ce = cudaGraphInstantiate(&ge, g, 0);
                }
                if (ce != cudaSuccess) {
                    json += std::string(",\"graph\":{\"error\":\"") + cudaGetErrorString(ce) + "\"}";
                    cudaGetLastError();
                } else {
                    std::vector<double> gt;
                    for (int i = 0; i < warmup; ++i) CK(cudaGraphLaunch(ge, s));
                    CK(cudaStreamSynchronize(s));
                    for (int i = 0; i < reps; ++i) {
                        CK(cudaEventRecord(e0, s));
                        CK(cudaGraphLaunch(ge, s));
                        CK(cudaEventRecord(e1, s));
                        CK(cudaEventSynchronize(e1));
                        float ms = 0.f;
                        CK(cudaEventElapsedTime(&ms, e0, e1));
                        gt.push_back((double) ms * 1000.0);
                    }
                    json += ",\"graph\":{\"median\":" + std::to_string(pct(gt, 0.5)) + ",\"p10\":" + std::to_string(pct(gt, 0.1)) + ",\"p90\":" + std::to_string(pct(gt, 0.9)) + ",\"samples\":" + arr(gt) + "}";
                    cudaGraphExecDestroy(ge);
                }
                if (g) cudaGraphDestroy(g);
            }
            // the output of one more plain run, for the comparator (float64 reference of the format, tools/wildfire/expert_e2e)
            CK(cudaMemset(c.out, 0xFF, (size_t) c.M * kN * 4));
            fn(s, mk);
            CK(cudaStreamSynchronize(s));
            CK(cudaGetLastError());
            if (dump) {
                std::vector<float> ho((size_t) c.M * kN);
                CK(cudaMemcpy(ho.data(), c.out, ho.size() * 4, cudaMemcpyDeviceToHost));
                const std::string f = cs.label + "_arm" + std::to_string(a) + ".f32";
                write_f32(out_dir + "/" + f, ho);
                json += ",\"output\":\"" + f + "\"";
            }
            json += "}";
            CK(cudaEventDestroy(e0)); CK(cudaEventDestroy(e1));
        }
        json += "}}";
    }
    json += "]}\n";
    std::ofstream o(out_json);
    o << json;
    std::printf("wrote %s\n", out_json.c_str());
    return 0;
}

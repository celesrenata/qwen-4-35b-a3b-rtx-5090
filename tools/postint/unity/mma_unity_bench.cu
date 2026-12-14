// #1963 instruction-throughput microbenchmark and GPU identity test for the unity-scale mxf8f6f4 MMA on SM120a.
// Standalone: no engine code. Compares, per warp, back-to-back MMAs on 8 independent accumulator chains:
//   e4m3_plain  mma.sync.aligned.m16n8k32.row.col.f32.e4m3.e4m3.f32
//   e4m3_unity  mma.sync.aligned.kind::mxf8f6f4.block_scale.scale_vec::1X.m16n8k32...f32.e4m3.e4m3.f32.ue8m0 (scales 0x7F)
//   bf16        mma.sync.aligned.m16n8k16.row.col.f32.bf16.bf16.f32
//   f16         mma.sync.aligned.m16n8k16.row.col.f32.f16.f16.f32
//   s8          mma.sync.aligned.m16n8k32.row.col.s32.s8.s8.s32
// Build: nvcc -O3 -std=c++17 -lineinfo -gencode arch=compute_120a,code=sm_120a -o mma_unity_bench mma_unity_bench.cu
// Usage: mma_unity_bench [--i// Usage: mma_unity_bench [--i// Usage: mma_unity_bench [--i// Usage: mma_unity_be
// Output: one JSON document on stdout. Uses the GPU: run only inside an authorized window, on an sm_120 device.
// Identity: one m16n8k32 tile chain (random E4M3 operands, NaN codes excluded, K chained tiles, C carried) is run through the
// plain and unity forms; the 32x4 FP32 result words are compared bit for bit, and both are compared to a double reference.
#include <cuda_bf16.h>
#include <cuda_fp16.h>
#include <cuda_runtime.h>
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>
#include "unity_ref.hpp"
#define CK(x) do { cudaError_t e_ = (x); if (e_ != cudaSuccess) { std::fprintf(stderr, "%s:%d %s\n", __FILE__, __LINE__, cudaGetErrorString(e_)); std::exit(1); } } while (0)
constexpr int kChains = 8;
enum Op { E4M3_PLAIN, E4M3_UNITY, BF16, F16, S8, kOps };
static const char* kOpName[kOps] = {"e4m3_plain", "e4m3_unity", "bf16_m16n8k16", "f16_m16n8k16", "s8_m16n8k32"};
static const int kOpFlops[kOps] = {2 * 16 * 8 * 32, 2 * 16 * 8 * 32, 2 * 16 * 8 * 16, 2 * 16 * 8 * 16, 2 * 16 * 8 * 32};
__device__ __forceinline__ void mma_plain(float (&c)[4], const unsigned (&a)[4], const unsigned (&b)[2]) {
    asm volatile("mma.sync.aligned.m16n8k32.row.col.f32.e4m3.e4m3.f32 {%0,%1,%2,%3}, {%4,%5,%6,%7}, {%8,%9}, {%0,%1,%2,%3};\n"
                 : "+f"(c[0]), "+f"(c[1]), "+f"(c[2]), "+f"(c[3]) : "r"(a[0]), "r"(a[1]), "r"(a[2]), "r"(a[3]), "r"(b[0]), "r"(b[1]));
}
__device__ __forceinline__ void mma_unity(float (&c)[4], const unsigned (&a)[4], const unsigned (&b)[2]) {
    constexpr unsigned short z = 0;
    asm volatile("mma.sync.aligned.kind::mxf8f6f4.block_scale.scale_vec::1X.m16n8k32.row.col.f32.e4m3.e4m3.f32.ue8m0 "
                 "{%0,%1,%2,%3}, {%4,%5,%6,%7}, {%8,%9}, {%0,%1,%2,%3}, {%10}, {%11,%12}, {%13}, {%14,%15};\n"
                 : "+f"(c[0]), "+f"(c[1]), "+f"(c[2]), "+f"(c[3])
                 : "r"(a[0]), "r"(a[1]), "r"(a[2]), "r"(a[3]), "r"(b[0]), "r"(b[1]), "r"(0x7Fu), "h"(z), "h"(z), "r"(0x7Fu), "h"(z), "h"(z));
}
template <bool Bf>
__device__ __forceinline__ void mma_16(float (&c)[4], const unsigned (&a)[4], const unsigned (&b)[2]) {
    if constexpr (Bf)
        asm volatile("mma.sync.aligned.m16n8k16.row.col.f32.bf16.bf16.f32 {%0,%1,%2,%3}, {%4,%5,%6,%7}, {%8,%9}, {%0,%1,%2,%3};\n"
                     : "+f"(c[0]), "+f"(c[1]), "+f"(c[2]), "+f"(c[3]) : "r"(a[0]), "r"(a[1]), "r"(a[2]), "r"(a[3]), "r"(b[0]), "r"(b[1]));
    else
        asm volatile("mma.sync.aligned.m16n8k16.row.col.f32.f16.f16.f32 {%0,%1,%2,%3}, {%4,%5,%6,%7}, {%8,%9}, {%0,%1,%2,%3};\n"
                     : "+f"(c[0]), "+f"(c[1]), "+f"(c[2]), "+f"(c[3]) : "r"(a[0]), "r"(a[1]), "r"(a[2]), "r"(a[3]), "r"(b[0]), "r"(b[1]));
}
__device__ __forceinline__ void mma_s8(int (&c)[4], const unsigned (&a)[4], const unsigned (&b)[2]) {
    asm volatile("mma.sync.aligned.m16n8k32.row.col.s32.s8.s8.s32 {%0,%1,%2,%3}, {%4,%5,%6,%7}, {%8,%9}, {%0,%1,%2,%3};\n"
                 : "+r"(c[0]), "+r"(c[1]), "+r"(c[2]), "+r"(c[3]) : "r"(a[0]), "r"(a[1]), "r"(a[2]), "r"(a[3]), "r"(b[0]), "r"(b[1]));
}
// Throughput: every warp issues iters * kChains MMAs; operands are loop-invariant registers (small values, no overflow concerns:
// the result is not checked here). clock64 gives per-warp cycles; the host also times with events.
template <int OP>
__global__ void bench_kernel(const unsigned* __restrict__ seed, int iters, float* __restrict__ sink, long long* __restrict__ cycles) {
    unsigned a[4], b[2];
    for (int i = 0; i < 4; ++i) a[i] = seed[(threadIdx.x + i) & 63];
    for (int i = 0; i < 2; ++i) b[i] = seed[(threadIdx.x + 7 + i) & 63];
    float cf[kChains][4] = {};
    int ci[kChains][4] = {};
    const long long t0 = clock64();
    for (int it = 0; it < iters; ++it) {
#pragma unroll
        for (int j = 0; j < kChains; ++j) {
            if constexpr (OP == E4M3_PLAIN) mma_plain(cf[j], a, b);
            else if constexpr (OP == E4M3_UNITY) mma_unity(cf[j], a, b);
            else if constexpr (OP == BF16) mma_16<true>(cf[j], a, b);
            else if constexpr (OP == F16) mma_16<false>(cf[j], a, b);
            else mma_s8(ci[j], a, b);
        }
    }
    const long long t1 = clock64();
    float s = 0;
#pragma unroll
    for (int j = 0; j < kChains; ++j) for (int i = 0; i < 4; ++i) s += cf[j][i] + (float) ci[j][i];
    const int w = (blockIdx.x * blockDim.x + threadIdx.x);
    sink[w] = s;
    if ((threadIdx.x & 31) == 0) cycles[w >> 5] = t1 - t0;
}
// Identity: chain `tiles` m16n8k32 MMAs over per-tile operands, carrying C.
template <bool UNITY>
__global__ void identity_kernel(const unsigned* __restrict__ a, const unsigned* __restrict__ b, int tiles, float* __restrict__ out) {
    const int l = threadIdx.x;
    float c[4] = {0, 0, 0, 0};
    for (int t = 0; t < tiles; ++t) {
        unsigned ar[4], br[2];
        for (int i = 0; i < 4; ++i) ar[i] = a[(t * 32 + l) * 4 + i];
        for (int i = 0; i < 2; ++i) br[i] = b[(t * 32 + l) * 2 + i];
        if constexpr (UNITY) mma_unity(c, ar, br); else mma_plain(c, ar, br);
    }
    for (int i = 0; i < 4; ++i) out[l * 4 + i] = c[i];
}
static unsigned rand_e4m3_word(std::mt19937& g, int max_exp_code) {
    unsigned w = 0;
    for (int i = 0; i < 4; ++i) {
        uint8_t v;
        do v = g() & 0xFF; while (unity::e4m3_is_nan(v) || ((v >> 3) & 15) > max_exp_code);
        w |= (unsigned) v << (8 * i);
    }
    return w;
}
static int run_identity(int tiles, int trials) {
    std::mt19937 g(1963);
    unsigned *da, *db; float *do1, *do2;
    CK(cudaMalloc(&da, tiles * 32 * 4 * 4)); CK(cudaMalloc(&db, tiles * 32 * 2 * 4));
    CK(cudaMalloc(&do1, 128 * 4)); CK(cudaMalloc(&do2, 128 * 4));
    int bit_diff = 0, ref_bad = 0; double max_rel = 0;
    for (int tr = 0; tr < trials; ++tr) {
        // exponent codes <= 10 keep every partial sum far from FP32 overflow and the double reference exact.
        std::vector<unsigned> a(tiles * 32 * 4), b(tiles * 32 * 2);
        for (auto& x : a) x = rand_e4m3_word(g, 10);
        for (auto& x : b) x = rand_e4m3_word(g, 10);
        CK(cudaMemcpy(da, a.data(), a.size() * 4, cudaMemcpyHostToDevice)); CK(cudaMemcpy(db, b.data(), b.size() * 4, cudaMemcpyHostToDevice));
        identity_kernel<false><<<1, 32>>>(da, db, tiles, do1); identity_kernel<true><<<1, 32>>>(da, db, tiles, do2);
        CK(cudaGetLastError()); CK(cudaDeviceSynchronize());
        float r1[128], r2[128]; CK(cudaMemcpy(r1, do1, 512, cudaMemcpyDeviceToHost)); CK(cudaMemcpy(r2, do2, 512, cudaMemcpyDeviceToHost));
        if (std::memcmp(r1, r2, 512) != 0) ++bit_diff;
        double ref[16][8] = {};
        for (int t = 0; t < tiles; ++t) {
            uint32_t fa[32][4], fb[32][2];
            for (int l = 0; l < 32; ++l) { for (int i = 0; i < 4; ++i) fa[l][i] = a[(t * 32 + l) * 4 + i]; for (int i = 0; i < 2; ++i) fb[l][i] = b[(t * 32 + l) * 2 + i]; }
            uint8_t A[16][32], B[32][8]; unity::gather(fa, fb, A, B);
            double D[16][8]; unity::ref_tile(A, B, ref, 0x7F, 0x7F, D); std::memcpy(ref, D, sizeof ref);
        }
        for (int l = 0; l < 32; ++l) for (int i = 0; i < 4; ++i) {
            const unity::Rc p = unity::c_elem(l, i); const double want = ref[p.row][p.col];
            for (const float* r : {r1, r2}) {
                const double got = r[l * 4 + i], rel = want == 0 ? std::abs(got) : std::abs(got - want) / std::abs(want);
                max_rel = std::max(max_rel, rel); if (rel > 1e-4) ++ref_bad;
            }
        }
    }
    std::printf("  \"identity\": {\"tiles\": %d, \"trials\": %d, \"plain_vs_unity_bit_mismatch_trials\": %d, \"vs_double_ref_over_1e-4\": %d, \"max_rel_err_vs_double\": %.3g, \"pass\": %s}", tiles, trials, bit_diff, ref_bad, max_rel, (bit_diff == 0 && ref_bad == 0) ? "true" : "false");
    cudaFree(da); cudaFree(db); cudaFree(do1); cudaFree(do2);
    return (bit_diff == 0 && ref_bad == 0) ? 0 : 1;
}
template <int OP> static void run_bench(int sms, int bps, int iters, int reps, bool first) {
    const int threads = 128, blocks = sms * bps, warps = blocks * threads / 32;
    unsigned seed[64]; std::mt19937 g(7); for (auto& s : seed) s = rand_e4m3_word(g, 8) & 0x3F3F3F3Fu;  // small bytes: valid e4m3, s8, and small halves
    unsigned* dseed; float* sink; long long* cyc;
    CK(cudaMalloc(&dseed, sizeof seed)); CK(cudaMalloc(&sink, (size_t) blocks * threads * 4)); CK(cudaMalloc(&cyc, (size_t) warps * 8));
    CK(cudaMemcpy(dseed, seed, sizeof seed, cudaMemcpyHostToDevice));
    bench_kernel<OP><<<blocks, threads>>>(dseed, 64, sink, cyc); CK(cudaDeviceSynchronize());
    cudaEvent_t e0, e1; cudaEventCreate(&e0); cudaEventCreate(&e1);
    std::vector<double> ms(reps), cpw(reps);
    for (int r = 0; r < reps; ++r) {
        cudaEventRecord(e0); bench_kernel<OP><<<blocks, threads>>>(dseed, iters, sink, cyc); cudaEventRecord(e1); CK(cudaEventSynchronize(e1));
        float m; cudaEventElapsedTime(&m, e0, e1); ms[r] = m;
        std::vector<long long> c(warps); CK(cudaMemcpy(c.data(), cyc, (size_t) warps * 8, cudaMemcpyDeviceToHost));
        double s = 0; for (auto x : c) s += (double) x; cpw[r] = s / warps;
    }
    std::sort(ms.begin(), ms.end()); std::sort(cpw.begin(), cpw.end());
    const double mmas = (double) warps * iters * kChains, med_ms = ms[reps / 2], med_cyc = cpw[reps / 2];
    // mma/clk/SM: warps per SM issue concurrently; per-warp cycles cover iters*kChains MMAs while sharing the SM with its peers
    const double per_sm_clk = (double) (warps / sms) * iters * kChains / med_cyc;
    std::printf("%s    {\"op\": \"%s\", \"warps_per_sm\": %d, \"median_ms\": %.4f, \"tflops\": %.2f, \"mma_per_clk_per_sm\": %.4f, \"flop_per_clk_per_sm\": %.1f, \"median_warp_cycles\": %.0f}",
                first ? "" : ",\n", kOpName[OP], warps / sms, med_ms, mmas * kOpFlops[OP] / (med_ms * 1e-3) / 1e12, per_sm_clk, per_sm_clk * kOpFlops[OP], med_cyc);
    cudaFree(dseed); cudaFree(sink); cudaFree(cyc);
}
int main(int argc, char** argv) {
    int iters = 4096, reps = 7, bps = 4; bool identity = false, identity_only = false, no_bench = false;
    for (int i = 1; i < argc; ++i) {
        if (!std::strcmp(argv[i], "--iters") && i + 1 < argc) iters = std::atoi(argv[++i]);
        else if (!std::strcmp(argv[i], "--reps") && i + 1 < argc) reps = std::atoi(argv[++i]);
        else if (!std::strcmp(argv[i], "--blocks-per-sm") && i + 1 < argc) bps = std::atoi(argv[++i]);
        else if (!std::strcmp(argv[i], "--identity")) identity = true;
        else if (!std::strcmp(argv[i], "--identity-only")) identity = identity_only = true;
        else if (!std::strcmp(argv[i], "--no-bench")) no_bench = true;
    }
    cudaDeviceProp p; CK(cudaGetDeviceProperties(&p, 0));
    if (p.major != 12) { std::fprintf(stderr, "sm_%d%d: this binary is sm_120a only\n", p.major, p.minor); return 2; }
    std::printf("{\n  \"device\": \"%s\", \"sm\": \"%d%d\", \"sms\": %d, \"iters\": %d, \"reps\": %d, \"chains\": %d,\n", p.name, p.major, p.minor, p.multiProcessorCount, iters, reps, kChains);
    int rc = 0;
    if (!no_bench && !identity_only) {
        std::printf("  \"bench\": [\n");
        run_bench<E4M3_PLAIN>(p.multiProcessorCount, bps, iters, reps, true); run_bench<E4M3_UNITY>(p.multiProcessorCount, bps, iters, reps, false);
        run_bench<BF16>(p.multiProcessorCount, bps, iters, reps, false); run_bench<F16>(p.multiProcessorCount, bps, iters, reps, false);
        run_bench<S8>(p.multiProcessorCount, bps, iters, reps, false);
        std::printf("\n  ]%s\n", identity ? "," : "");
    }
    if (identity) { rc = run_identity(64, 200); std::printf("\n"); }
    std::printf("}\n");
    return rc;
}

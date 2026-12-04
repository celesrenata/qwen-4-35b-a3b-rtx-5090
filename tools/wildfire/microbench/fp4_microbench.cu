// WILDFIRE wf-07 kernel-class microbenchmark: dp4a/q8_1 vs BF16 mma vs block-scaled E2M1 mma, one expert matrix, M = 1..128.
// Standalone: not the engine's dec_moe / window_gemm / prefill::fp4 kernels. It isolates the instruction class and the
// activation format (q8_1 INT8, BF16, NVFP4 with UE4M3 scale per 16), with one mma tile per warp and fragments read from
// global memory. Compare orderings, not absolute engine speed. Needs sm_120a (nvcc -gencode arch=compute_120a,code=sm_120a).
// Weights: E2M1 codes (low nibble = even k) with a UE4M3 scale per 16 along K, same pack the prefill::fp4 kernels read.
// Usage: fp4_microbench [--shape gate_up|down|all] [--iters N] [--warmup N] [--experts N] [--no-check]
// Output: one JSON document on stdout. Uses the GPU; run only inside an authorized window.
#include <cuda_bf16.h>
#include <cuda_runtime.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#define CK(x) do { cudaError_t e_ = (x); if (e_ != cudaSuccess) { std::fprintf(stderr, "%s:%d %s\n", __FILE__, __LINE__, cudaGetErrorString(e_)); std::exit(1); } } while (0)

static const float kE2M1[8] = {0.f, 0.5f, 1.f, 1.5f, 2.f, 3.f, 4.f, 6.f};
__host__ __device__ __forceinline__ float ue4m3(unsigned b) {
    const unsigned e = (b >> 3) & 15u, m = b & 7u;
    return e == 0 ? std::ldexp((float) m / 8.f, -6) : std::ldexp(1.f + (float) m / 8.f, (int) e - 7);
}
// 2 x |E2M1| as an integer without a table (0,1,2,3,4,6,8,12), so no local-memory lookup
__device__ __forceinline__ int e2m1_mag2(unsigned i) { return i < 4u ? (int) i : (int) ((2u + (i & 1u)) << ((i >> 1) - 1)); }
__device__ __forceinline__ float e2m1_dev(unsigned c) {
    const float v = 0.5f * (float) e2m1_mag2(c & 7u);
    return (c & 8u) ? -v : v;
}

// ---- dp4a: weights E2M1 -> int8 (2 x value), activations q8_1 (int8 + float scale per 32) -----------------------
constexpr int kMTileDp = 8;
__global__ void dp4a_kernel(const uint8_t* __restrict__ wc, const uint8_t* __restrict__ ws, const int8_t* __restrict__ xq,
                            const float* __restrict__ xd, float* __restrict__ y, int M, int R, int K) {
    const int lane = threadIdx.x & 31, row = blockIdx.x * (blockDim.x >> 5) + (threadIdx.x >> 5);
    if (row >= R) return;
    const int m0 = blockIdx.y * kMTileDp, nm = min(kMTileDp, M - m0);
    const int ngrp = K / 16;
    float acc[kMTileDp] = {};
    for (int g = lane; g < ngrp; g += 32) {
        const uint8_t* p = wc + (size_t) row * (K / 2) + g * 8;
        int w[4];
#pragma unroll
        for (int j = 0; j < 4; ++j) {
            int v = 0;
#pragma unroll
            for (int h = 0; h < 4; ++h) {
                const unsigned c = (p[j * 2 + (h >> 1)] >> (4 * (h & 1))) & 15u;
                const int q = (c & 8u) ? -e2m1_mag2(c & 7u) : e2m1_mag2(c & 7u);
                v |= (q & 0xff) << (8 * h);
            }
            w[j] = v;
        }
        const float sw = 0.5f * ue4m3(ws[(size_t) row * ngrp + g]);
#pragma unroll
        for (int mi = 0; mi < kMTileDp; ++mi) {
            if (mi >= nm) break;
            const int* xp = (const int*) (xq + (size_t) (m0 + mi) * K + g * 16);
            int s = 0;
#pragma unroll
            for (int j = 0; j < 4; ++j) s = __dp4a(w[j], xp[j], s);
            acc[mi] += (float) s * sw * xd[(size_t) (m0 + mi) * (K / 32) + g / 2];
        }
    }
#pragma unroll
    for (int mi = 0; mi < kMTileDp; ++mi) {
        float v = acc[mi];
#pragma unroll
        for (int o = 16; o; o >>= 1) v += __shfl_xor_sync(0xffffffffu, v, o);
        if (lane == 0 && mi < nm) y[(size_t) (m0 + mi) * R + row] = v;
    }
}

// ---- BF16 window: E2M1*scale expanded to BF16, mma.m16n8k16 bf16 -----------------------------------------------
__device__ __forceinline__ unsigned pack_bf16(float a, float b) {
    __nv_bfloat162 v = __floats2bfloat162_rn(a, b);
    return *reinterpret_cast<unsigned*>(&v);
}
__global__ void bf16_kernel(const uint8_t* __restrict__ wc, const uint8_t* __restrict__ ws, const __nv_bfloat16* __restrict__ x,
                            float* __restrict__ y, int M, int R, int K) {
    const int lane = threadIdx.x & 31, g = lane >> 2, t = lane & 3;
    const int nrow = (blockIdx.x * (blockDim.x >> 5) + (threadIdx.x >> 5)) * 8 + g;   // weight row of this lane's B column
    const int m0 = blockIdx.y * 16;
    float c[4] = {};
    for (int k0 = 0; k0 < K; k0 += 16) {
        const float sw = ue4m3(ws[(size_t) nrow * (K / 16) + k0 / 16]);
        const uint8_t b0 = wc[(size_t) nrow * (K / 2) + k0 / 2 + t], b1 = wc[(size_t) nrow * (K / 2) + k0 / 2 + 4 + t];
        const unsigned rb0 = pack_bf16(e2m1_dev(b0 & 15u) * sw, e2m1_dev(b0 >> 4) * sw);
        const unsigned rb1 = pack_bf16(e2m1_dev(b1 & 15u) * sw, e2m1_dev(b1 >> 4) * sw);
        const __nv_bfloat16* xa = x + (size_t) (m0 + g) * K + k0 + 2 * t;
        const __nv_bfloat16* xb = x + (size_t) (m0 + g + 8) * K + k0 + 2 * t;
        const unsigned a0 = *(const unsigned*) xa, a1 = *(const unsigned*) xb, a2 = *(const unsigned*) (xa + 8), a3 = *(const unsigned*) (xb + 8);
        asm volatile("mma.sync.aligned.m16n8k16.row.col.f32.bf16.bf16.f32 {%0,%1,%2,%3}, {%4,%5,%6,%7}, {%8,%9}, {%0,%1,%2,%3};\n"
                     : "+f"(c[0]), "+f"(c[1]), "+f"(c[2]), "+f"(c[3])
                     : "r"(a0), "r"(a1), "r"(a2), "r"(a3), "r"(rb0), "r"(rb1));
    }
    const int n0 = (blockIdx.x * (blockDim.x >> 5) + (threadIdx.x >> 5)) * 8 + 2 * t;
    if (m0 + g < M) { y[(size_t) (m0 + g) * R + n0] = c[0]; y[(size_t) (m0 + g) * R + n0 + 1] = c[1]; }
    if (m0 + g + 8 < M) { y[(size_t) (m0 + g + 8) * R + n0] = c[2]; y[(size_t) (m0 + g + 8) * R + n0 + 1] = c[3]; }
}

// ---- block-scaled E2M1: mma.kind::mxf4nvf4.block_scale m16n8k64, same operands as prefill::fp4 (moe_fp4.cu) ------
__device__ __forceinline__ void mma_fp4(float* c, const unsigned* a, unsigned b0, unsigned b1, unsigned sfa, unsigned sfb) {
    constexpr unsigned short kId = 0;
    asm volatile("mma.sync.aligned.kind::mxf4nvf4.block_scale.scale_vec::4X.m16n8k64.row.col.f32.e2m1.e2m1.f32.ue4m3 "
                 "{%0,%1,%2,%3}, {%4,%5,%6,%7}, {%8,%9}, {%0,%1,%2,%3}, {%10}, {%11,%12}, {%13}, {%14,%15};\n"
                 : "+f"(c[0]), "+f"(c[1]), "+f"(c[2]), "+f"(c[3])
                 : "r"(a[0]), "r"(a[1]), "r"(a[2]), "r"(a[3]), "r"(b0), "r"(b1), "r"(sfa), "h"(kId), "h"(kId), "r"(sfb), "h"(kId), "h"(kId));
}
__global__ void fp4_kernel(const uint8_t* __restrict__ wc, const uint8_t* __restrict__ ws, const uint8_t* __restrict__ xc,
                           const uint8_t* __restrict__ xs, float* __restrict__ y, int M, int R, int K) {
    const int lane = threadIdx.x & 31, g = lane >> 2, t = lane & 3;
    const int wrow = (blockIdx.x * (blockDim.x >> 5) + (threadIdx.x >> 5)) * 8;
    const int m0 = blockIdx.y * 16;
    const int sfa_row = ((lane & 1) << 3) | (lane >> 2);   // as in moe_fp4.cu
    float c[4] = {};
    for (int k0 = 0; k0 < K; k0 += 64) {
        const uint8_t* ap = xc + (size_t) (m0 + g) * (K / 2) + k0 / 2 + 4 * t;
        const uint8_t* bp = xc + (size_t) (m0 + g + 8) * (K / 2) + k0 / 2 + 4 * t;
        unsigned a[4] = {*(const unsigned*) ap, *(const unsigned*) bp, *(const unsigned*) (ap + 16), *(const unsigned*) (bp + 16)};
        const uint8_t* wp = wc + (size_t) (wrow + g) * (K / 2) + k0 / 2 + 4 * t;
        const unsigned b0 = *(const unsigned*) wp, b1 = *(const unsigned*) (wp + 16);
        const unsigned sfa = *(const unsigned*) (xs + (size_t) (m0 + sfa_row) * (K / 16) + k0 / 16);
        const unsigned sfb = *(const unsigned*) (ws + (size_t) (wrow + g) * (K / 16) + k0 / 16);
        mma_fp4(c, a, b0, b1, sfa, sfb);
    }
    const int n0 = wrow + 2 * t;
    if (m0 + g < M) { y[(size_t) (m0 + g) * R + n0] = c[0]; y[(size_t) (m0 + g) * R + n0 + 1] = c[1]; }
    if (m0 + g + 8 < M) { y[(size_t) (m0 + g + 8) * R + n0] = c[2]; y[(size_t) (m0 + g + 8) * R + n0 + 1] = c[3]; }
}

// ---- host ------------------------------------------------------------------------------------------------------
static uint64_t rng_state = 0x9e3779b97f4a7c15ull;
static uint32_t rnd() { rng_state = rng_state * 6364136223846793005ull + 1442695040888963407ull; return (uint32_t) (rng_state >> 33); }
static float urand() { return (float) rnd() / 1073741824.f - 1.f; }   // [-1, 1)

static unsigned best_ue4m3(float v) {
    unsigned best = 1; float bd = 1e30f;
    for (unsigned b = 1; b < 0x7f; ++b) { const float d = std::fabs(ue4m3(b) - v); if (d < bd) { bd = d; best = b; } }
    return best;
}
static unsigned best_e2m1(float v) {
    const float a = std::fabs(v); unsigned best = 0; float bd = 1e30f;
    for (unsigned c = 0; c < 8; ++c) { const float d = std::fabs(kE2M1[c] - a); if (d < bd) { bd = d; best = c; } }
    return best | (v < 0 ? 8u : 0u);
}
static float deq(unsigned c) { return (c & 8u) ? -kE2M1[c & 7u] : kE2M1[c & 7u]; }

struct Dev { void* p = nullptr; template <class T> T* as() const { return (T*) p; } };
static Dev dalloc(size_t n) { Dev d; CK(cudaMalloc(&d.p, n)); return d; }

static double pct(std::vector<float>& v, double q) { std::sort(v.begin(), v.end()); return v[(size_t) std::min<double>(v.size() - 1, q * (v.size() - 1) + 0.5)]; }

int main(int argc, char** argv) {
    std::string shape = "all"; int iters = 200, warmup = 20, experts = 256; bool check = true;
    for (int i = 1; i < argc; ++i) {
        const std::string a = argv[i];
        if (a == "--shape" && i + 1 < argc) shape = argv[++i];
        else if (a == "--iters" && i + 1 < argc) iters = std::atoi(argv[++i]);
        else if (a == "--warmup" && i + 1 < argc) warmup = std::atoi(argv[++i]);
        else if (a == "--experts" && i + 1 < argc) experts = std::atoi(argv[++i]);
        else if (a == "--no-check") check = false;
        else { std::fprintf(stderr, "unknown argument %s\n", a.c_str()); return 2; }
    }
    cudaDeviceProp prop; CK(cudaGetDeviceProperties(&prop, 0));
    if (prop.major * 10 + prop.minor < 120) { std::fprintf(stderr, "needs sm_120 or newer, found sm_%d%d\n", prop.major, prop.minor); return 3; }
    struct Shape { const char* name; int R, K; };
    std::vector<Shape> shapes;
    if (shape == "gate_up" || shape == "all") shapes.push_back({"gate_up", 1024, 2048});
    if (shape == "down" || shape == "all") shapes.push_back({"down", 2048, 512});
    const int ms[] = {1, 2, 4, 8, 16, 32, 64, 128};
    const int MMAX = 128;
    std::printf("{\"device\":\"%s\",\"sm\":%d%d,\"iters\":%d,\"warmup\":%d,\"experts_rotated\":%d,\"cells\":[", prop.name, prop.major, prop.minor, iters, warmup, experts);
    bool first = true;
    for (const Shape& sh : shapes) {
        const int R = sh.R, K = sh.K, ng = K / 16;
        const size_t wcb = (size_t) R * K / 2, wsb = (size_t) R * ng;
        std::vector<uint8_t> wc(wcb), ws(wsb);
        for (auto& b : wc) b = (uint8_t) rnd();
        for (auto& b : ws) b = (uint8_t) ((5 + rnd() % 5) << 3 | (rnd() & 7));
        std::vector<float> wd((size_t) R * K);
        for (int r = 0; r < R; ++r) for (int k = 0; k < K; ++k) {
            const unsigned c = (wc[(size_t) r * K / 2 + k / 2] >> (4 * (k & 1))) & 15u;
            wd[(size_t) r * K + k] = deq(c) * ue4m3(ws[(size_t) r * ng + k / 16]);
        }
        std::vector<float> x((size_t) MMAX * K);
        for (auto& v : x) v = urand();
        // activation formats
        std::vector<int8_t> xq((size_t) MMAX * K); std::vector<float> xd((size_t) MMAX * K / 32);
        std::vector<__nv_bfloat16> xb((size_t) MMAX * K);
        std::vector<uint8_t> xc((size_t) MMAX * K / 2), xs((size_t) MMAX * ng);
        std::vector<float> xq_deq((size_t) MMAX * K), xb_deq((size_t) MMAX * K), xf_deq((size_t) MMAX * K);
        for (int m = 0; m < MMAX; ++m) {
            for (int b = 0; b < K / 32; ++b) {
                float am = 0; for (int j = 0; j < 32; ++j) am = std::max(am, std::fabs(x[(size_t) m * K + b * 32 + j]));
                const float d = am / 127.f; xd[(size_t) m * (K / 32) + b] = d;
                for (int j = 0; j < 32; ++j) { const size_t i = (size_t) m * K + b * 32 + j; const int q = d > 0 ? (int) std::lrintf(x[i] / d) : 0; xq[i] = (int8_t) q; xq_deq[i] = q * d; }
            }
            for (int k = 0; k < K; ++k) { const size_t i = (size_t) m * K + k; xb[i] = __float2bfloat16(x[i]); xb_deq[i] = __bfloat162float(xb[i]); }
            for (int b = 0; b < ng; ++b) {
                float am = 0; for (int j = 0; j < 16; ++j) am = std::max(am, std::fabs(x[(size_t) m * K + b * 16 + j]));
                const unsigned sb = best_ue4m3(am / 6.f); const float s = ue4m3(sb);
                xs[(size_t) m * ng + b] = (uint8_t) sb;
                for (int j = 0; j < 16; ++j) {
                    const size_t i = (size_t) m * K + b * 16 + j; const unsigned c = best_e2m1(x[i] / s);
                    uint8_t& by = xc[(size_t) m * K / 2 + (b * 16 + j) / 2];
                    if (j & 1) by = (uint8_t) ((by & 0x0f) | (c << 4)); else by = (uint8_t) ((by & 0xf0) | c);
                    xf_deq[i] = deq(c) * s;
                }
            }
        }
        // float64 references: exact activations, and the dequantized values of each activation format
        auto ref = [&](const std::vector<float>& xa) {
            std::vector<double> y((size_t) MMAX * R);
            for (int m = 0; m < MMAX; ++m) for (int r = 0; r < R; ++r) {
                double s = 0; for (int k = 0; k < K; ++k) s += (double) xa[(size_t) m * K + k] * wd[(size_t) r * K + k];
                y[(size_t) m * R + r] = s;
            }
            return y;
        };
        std::vector<double> yex, yq8, ybf, yf4;
        if (check) { yex = ref(x); yq8 = ref(xq_deq); ybf = ref(xb_deq); yf4 = ref(xf_deq); }
        // device buffers: weights replicated `experts` times so launches rotate through cold weights
        Dev dwc = dalloc(wcb * experts), dws = dalloc(wsb * experts);
        for (int e = 0; e < experts; ++e) { CK(cudaMemcpy((uint8_t*) dwc.p + e * wcb, wc.data(), wcb, cudaMemcpyHostToDevice)); CK(cudaMemcpy((uint8_t*) dws.p + e * wsb, ws.data(), wsb, cudaMemcpyHostToDevice)); }
        Dev dxq = dalloc(xq.size()), dxd = dalloc(xd.size() * 4), dxb = dalloc(xb.size() * 2), dxc = dalloc(xc.size()), dxs = dalloc(xs.size()), dy = dalloc((size_t) MMAX * R * 4);
        CK(cudaMemcpy(dxq.p, xq.data(), xq.size(), cudaMemcpyHostToDevice)); CK(cudaMemcpy(dxd.p, xd.data(), xd.size() * 4, cudaMemcpyHostToDevice));
        CK(cudaMemcpy(dxb.p, xb.data(), xb.size() * 2, cudaMemcpyHostToDevice)); CK(cudaMemcpy(dxc.p, xc.data(), xc.size(), cudaMemcpyHostToDevice));
        CK(cudaMemcpy(dxs.p, xs.data(), xs.size(), cudaMemcpyHostToDevice));
        cudaEvent_t e0, e1; CK(cudaEventCreate(&e0)); CK(cudaEventCreate(&e1));
        for (int M : ms) {
            for (int kk = 0; kk < 3; ++kk) {
                const char* kn = kk == 0 ? "dp4a" : kk == 1 ? "bf16_window" : "block_scaled_fp4";
                auto launch = [&](int e) {
                    const uint8_t* w = dwc.as<uint8_t>() + (size_t) e * wcb; const uint8_t* s = dws.as<uint8_t>() + (size_t) e * wsb;
                    if (kk == 0) dp4a_kernel<<<dim3(R / 4, (M + kMTileDp - 1) / kMTileDp), 128>>>(w, s, dxq.as<int8_t>(), dxd.as<float>(), dy.as<float>(), M, R, K);
                    else if (kk == 1) bf16_kernel<<<dim3(R / 32, (M + 15) / 16), 128>>>(w, s, dxb.as<__nv_bfloat16>(), dy.as<float>(), M, R, K);
                    else fp4_kernel<<<dim3(R / 32, (M + 15) / 16), 128>>>(w, s, dxc.as<uint8_t>(), dxs.as<uint8_t>(), dy.as<float>(), M, R, K);
                };
                CK(cudaMemset(dy.p, 0, (size_t) MMAX * R * 4));
                launch(0); CK(cudaGetLastError()); CK(cudaDeviceSynchronize());
                double rel_exact = -1, rel_own = -1;
                if (check) {
                    std::vector<float> yh((size_t) M * R); CK(cudaMemcpy(yh.data(), dy.p, yh.size() * 4, cudaMemcpyDeviceToHost));
                    const std::vector<double>& own = kk == 0 ? yq8 : kk == 1 ? ybf : yf4;
                    double ne = 0, de = 0, no = 0, dn = 0;
                    for (size_t i = 0; i < yh.size(); ++i) { const double a = yex[i], b = own[i], v = yh[i]; ne += (v - a) * (v - a); de += a * a; no += (v - b) * (v - b); dn += b * b; }
                    rel_exact = std::sqrt(ne / de); rel_own = std::sqrt(no / dn);
                }
                for (int i = 0; i < warmup; ++i) launch(i % experts);
                CK(cudaDeviceSynchronize());
                std::vector<float> ts(iters);
                for (int i = 0; i < iters; ++i) { CK(cudaEventRecord(e0)); launch(i % experts); CK(cudaEventRecord(e1)); CK(cudaEventSynchronize(e1)); CK(cudaEventElapsedTime(&ts[i], e0, e1)); }
                CK(cudaGetLastError());
                std::printf("%s{\"shape\":\"%s\",\"R\":%d,\"K\":%d,\"M\":%d,\"kernel\":\"%s\",\"median_us\":%.3f,\"p10_us\":%.3f,\"p90_us\":%.3f,\"rel_err_vs_exact_fp64\":%.6g,\"rel_err_vs_own_format_fp64\":%.6g}",
                            first ? "" : ",", sh.name, R, K, M, kn, 1e3 * pct(ts, 0.5), 1e3 * pct(ts, 0.1), 1e3 * pct(ts, 0.9), rel_exact, rel_own);
                first = false;
            }
        }
        cudaFree(dwc.p); cudaFree(dws.p); cudaFree(dxq.p); cudaFree(dxd.p); cudaFree(dxb.p); cudaFree(dxc.p); cudaFree(dxs.p); cudaFree(dy.p);
    }
    std::printf("]}\n");
    return 0;
}

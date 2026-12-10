// AS-04 tiered sparse KV: PCIe bandwidth and latency on esnixi (RTX 5090, PCIe link as negotiated).
// 1) pinned cudaMemcpyAsync H2D / D2H at sizes 4 KiB .. 256 MiB (bandwidth, median of reps)
// 2) small-copy latency: one 4 KiB H2D copy, synchronized, median (round trip as the host sees it) and back-to-back
//    pipelined copies (GPU-side per-copy cost from events)
// 3) scattered gather, the tiered-KV access pattern: a kernel reads N random blocks of B bytes from mapped pinned host memory
//    (zero-copy) into device memory, B in {768, 3072, 12288} bytes, N in {512, 2048, 8192}; reports GB/s and us per launch.
// Output: one JSON object on stdout.
#include <cuda_runtime.h>
#include <algorithm>
#include <chrono>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>
#define CK(x) do { cudaError_t e = (x); if (e != cudaSuccess) { std::fprintf(stderr, "%s: %s\n", #x, cudaGetErrorString(e)); std::exit(1); } } while (0)
static double med(std::vector<double> v) { std::sort(v.begin(), v.end()); return v[v.size() / 2]; }
__global__ void gather(const uint4* __restrict__ host, uint4* __restrict__ dev, const int* __restrict__ blocks, int words) {
    const int b = blockIdx.x;
    const uint4* src = host + (size_t) blocks[b] * words;
    uint4* dst = dev + (size_t) b * words;
    for (int i = threadIdx.x; i < words; i += blockDim.x) dst[i] = src[i];
}
int main() {
    const size_t MAXB = 256u << 20;
    void *h, *d; CK(cudaHostAlloc(&h, MAXB, cudaHostAllocMapped)); CK(cudaMalloc(&d, MAXB));
    std::memset(h, 1, MAXB);
    cudaStream_t s; CK(cudaStreamCreateWithFlags(&s, cudaStreamNonBlocking));
    cudaEvent_t a, b; CK(cudaEventCreate(&a)); CK(cudaEventCreate(&b));
    std::printf("{\"copy\": [");
    bool first = true;
    for (size_t sz = 4096; sz <= MAXB; sz *= 4) {
        for (int dir = 0; dir < 2; ++dir) {
            std::vector<double> t;
            const int reps = sz < (1u << 20) ? 200 : 20;
            for (int r = 0; r < reps; ++r) {
                CK(cudaEventRecord(a, s));
                if (dir == 0) CK(cudaMemcpyAsync(d, h, sz, cudaMemcpyHostToDevice, s)); else CK(cudaMemcpyAsync(h, d, sz, cudaMemcpyDeviceToHost, s));
                CK(cudaEventRecord(b, s)); CK(cudaEventSynchronize(b));
                float ms; CK(cudaEventElapsedTime(&ms, a, b)); t.push_back(ms * 1e3);
            }
            const double us = med(t);
            std::printf("%s{\"dir\": \"%s\", \"bytes\": %zu, \"us\": %.2f, \"GBps\": %.2f}", first ? "" : ", ", dir ? "d2h" : "h2d", sz, us, sz / us / 1e3);
            first = false;
        }
    }
    // host-observed latency of one small synchronized copy, and pipelined per-copy cost
    std::vector<double> lat;
    for (int r = 0; r < 2000; ++r) {
        auto t0 = std::chrono::steady_clock::now();
        CK(cudaMemcpyAsync(d, h, 4096, cudaMemcpyHostToDevice, s)); CK(cudaStreamSynchronize(s));
        lat.push_back(std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t0).count());
    }
    CK(cudaEventRecord(a, s));
    for (int r = 0; r < 1000; ++r) CK(cudaMemcpyAsync((char*) d + (size_t) r * 4096, (char*) h + (size_t) r * 4096, 4096, cudaMemcpyHostToDevice, s));
    CK(cudaEventRecord(b, s)); CK(cudaEventSynchronize(b));
    float pms; CK(cudaEventElapsedTime(&pms, a, b));
    std::printf("], \"small_copy_4k_sync_us_median\": %.2f, \"small_copy_4k_sync_us_p99\": %.2f, \"small_copy_4k_pipelined_us\": %.3f, \"gather\": [",
                med(lat), [&] { auto v = lat; std::sort(v.begin(), v.end()); return v[v.size() * 99 / 100]; }(), pms * 1e3 / 1000);
    first = true;
    std::mt19937 rng(7);
    int* dblk; CK(cudaMalloc(&dblk, 8192 * 4));
    void* hdev; CK(cudaHostGetDevicePointer(&hdev, h, 0));
    for (int B : {768, 3072, 12288}) {
        const int words = B / 16, nblk_host = (int) (MAXB / B);
        for (int N : {512, 2048, 8192}) {
            std::vector<int> ids(N);
            for (auto& x : ids) x = (int) (rng() % (unsigned) nblk_host);
            CK(cudaMemcpy(dblk, ids.data(), N * 4, cudaMemcpyHostToDevice));
            std::vector<double> t;
            for (int r = 0; r < 50; ++r) {
                CK(cudaEventRecord(a, s));
                gather<<<N, 128, 0, s>>>((const uint4*) hdev, (uint4*) d, dblk, words);
                CK(cudaEventRecord(b, s)); CK(cudaEventSynchronize(b));
                float ms; CK(cudaEventElapsedTime(&ms, a, b)); t.push_back(ms * 1e3);
            }
            const double us = med(t);
            std::printf("%s{\"block_bytes\": %d, \"blocks\": %d, \"us\": %.2f, \"GBps\": %.2f}", first ? "" : ", ", B, N, us, (double) B * N / us / 1e3);
            first = false;
        }
    }
    std::printf("]}\n");
    return 0;
}

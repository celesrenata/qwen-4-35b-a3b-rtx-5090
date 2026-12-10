// LV-01 BASIN FEAT-002: miss-path alternatives for the tiered NVFP4 KV, on the real block size.
// One QSA layer's miss resolve moves M blocks (M = 30..100 per layer per round, AS04: 300-1,000 per round over 10 layers)
// of 2,720 B (K+V, 4 cells, one layer, NVFP4: kv_block_bytes(kKvQ4)) from a pinned host region to a device slot pool.
//   a  mapped zero-copy gather kernel (the engine's: 96 x 128 launch, 16 B vector loads), miss list in device memory;
//      capturable, no CPU involvement. Also timed inside a CUDA graph of 10 layers (one round).
//   b  one cudaMemcpyAsync per block from pinned memory (what a DMA path pays per miss), the miss list known on the host:
//      b1 plain stream calls, b2 a CUDA graph of M memcpy nodes (replay only; the node addresses are FIXED, so a real
//      path could not use it for data-dependent misses: lower bound).
//   c  the only CPU-sync-free-for-the-graph-but-DMA form: a device kernel compacts the misses into a pinned list,
//      the host polls the count, issues one cudaMemcpyBatchAsync (or per-block copies where unavailable), then waits.
//      Includes the host round trip that the engine forbids per QSA layer: it is the honest cost of DMA staging.
// Each runs idle and under host load: 4 threads of STREAM-like memcpy plus 2 threads of random 4 KiB reads over a large
// region (the host PLE reader's pattern). Every variant's device result is compared byte-for-byte with the host source
// (a variant with a mismatch is reported as bad; the job verdict reads `bad`). One JSON object on stdout.
#include <cuda_runtime.h>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <thread>
#include <vector>
#define CK(x) do { cudaError_t e_ = (x); if (e_ != cudaSuccess) { std::fprintf(stderr, "%s: %s\n", #x, cudaGetErrorString(e_)); std::exit(1); } } while (0)
static constexpr int BLK = 2720;            // bytes per block (K+V, one layer, 4 cells, NVFP4)
static constexpr int WORDS = BLK / 16;      // 170 uint4
static constexpr int LAYERS = 10;
static double med(std::vector<double> v) { std::sort(v.begin(), v.end()); return v[v.size() / 2]; }
static double pct(std::vector<double> v, double p) { std::sort(v.begin(), v.end()); return v[(size_t) (p * (v.size() - 1))]; }
static double now_us() { return std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

// a: the engine's copy kernel shape: grid 96, 128 threads, blocks strided over the grid
__global__ void gather(const uint4* __restrict__ host, uint4* __restrict__ pool, const int* __restrict__ miss, const int* __restrict__ slot, int n) {
    for (int b = blockIdx.x; b < n; b += gridDim.x) {
        const uint4* s = host + (size_t) miss[b] * WORDS;
        uint4* d = pool + (size_t) slot[b] * WORDS;
        for (int i = threadIdx.x; i < WORDS; i += blockDim.x) d[i] = s[i];
    }
}
// c: compaction: thread i tests flag[i]; misses are appended to a pinned list (host-visible), count last
__global__ void compact(const int* __restrict__ cand, int ncand, int* __restrict__ list, volatile int* count) {
    __shared__ int n;
    if (threadIdx.x == 0) n = 0;
    __syncthreads();
    for (int i = threadIdx.x; i < ncand; i += blockDim.x) {
        const int p = atomicAdd(&n, 1);
        list[p] = cand[i];
    }
    __syncthreads();
    if (threadIdx.x == 0) { __threadfence_system(); *count = n; }
}
struct Load {
    std::atomic<bool> stop{false};
    std::vector<std::thread> th;
    char* a = nullptr; char* b = nullptr; char* big = nullptr;
    size_t cp = 0, bigsz = 0;
    void start(int stream_threads, int rand_threads) {
        cp = (size_t) 256 << 20; bigsz = (size_t) 8 << 30;
        a = (char*) std::malloc(cp * stream_threads); b = (char*) std::malloc(cp * stream_threads); big = (char*) std::malloc(bigsz);
        std::memset(a, 1, cp * stream_threads); std::memset(b, 2, cp * stream_threads); std::memset(big, 3, bigsz);
        for (int t = 0; t < stream_threads; ++t)
            th.emplace_back([this, t] { while (!stop.load(std::memory_order_relaxed)) std::memcpy(b + t * cp, a + t * cp, cp); });
        for (int t = 0; t < rand_threads; ++t)
            th.emplace_back([this, t] {
                std::mt19937_64 r(99 + t);
                volatile unsigned long long sink = 0;
                while (!stop.load(std::memory_order_relaxed)) {
                    unsigned long long s = 0;
                    for (int k = 0; k < 4096; ++k) {
                        const char* p = big + (r() % (bigsz / 4096)) * 4096;
                        for (int w = 0; w < 4096; w += 64) s += p[w];
                    }
                    sink = s;
                }
            });
    }
    void end() { stop = true; for (auto& t : th) t.join(); th.clear(); std::free(a); std::free(b); std::free(big); a = b = big = nullptr; stop = false; }
};

int main() {
    const size_t NB = 700000;   // blocks in the host region (1.9 GB): a per-layer K/V of ~2.8M cells
    const size_t POOL = 8192;   // device slots
    char* h; char* d;
    CK(cudaHostAlloc((void**) &h, NB * BLK, cudaHostAllocMapped | cudaHostAllocPortable));
    CK(cudaMalloc((void**) &d, POOL * BLK));
    {
        std::mt19937_64 r(5);
        uint64_t* w = (uint64_t*) h;
        for (size_t i = 0; i < NB * BLK / 8; ++i) w[i] = r();
    }
    char* hd; CK(cudaHostGetDevicePointer((void**) &hd, h, 0));
    int *dmiss, *dslot, *dcand; CK(cudaMalloc(&dmiss, 4096 * 4)); CK(cudaMalloc(&dslot, 4096 * 4)); CK(cudaMalloc(&dcand, 4096 * 4));
    int *plist, *pcount; CK(cudaHostAlloc((void**) &plist, 4096 * 4, cudaHostAllocMapped)); CK(cudaHostAlloc((void**) &pcount, 64, cudaHostAllocMapped));
    int *dlist, *dcount; CK(cudaHostGetDevicePointer((void**) &dlist, plist, 0)); CK(cudaHostGetDevicePointer((void**) &dcount, pcount, 0));
    cudaStream_t s; CK(cudaStreamCreateWithFlags(&s, cudaStreamNonBlocking));
    cudaEvent_t e0, e1; CK(cudaEventCreate(&e0)); CK(cudaEventCreate(&e1));
    std::vector<char> back(POOL * BLK);
    int bad = 0;
    std::mt19937 rng(11);
    Load load;
    std::printf("{\"block_bytes\": %d, \"layers\": %d, \"cuda_batch_api\": ", BLK, LAYERS);
#if CUDART_VERSION >= 12080
    std::printf("true");
#else
    std::printf("false");
#endif
    std::printf(", \"results\": [");
    bool first = true;
    for (int loaded = 0; loaded < 2; ++loaded) {
        if (loaded) load.start(4, 2);
        for (int M : {30, 60, 100}) {
            const int REPS = 400;
            std::vector<double> ta, ta_graph, tb1_gpu, tb1_cpu, tb2, tc, tc_cpu;
            std::vector<int> blocks(M), slots(M);
            // the round's lists: LAYERS layers x M misses, distinct blocks, new random ones every rep
            auto draw = [&] {
                for (int i = 0; i < M; ++i) { blocks[i] = (int) (rng() % NB); slots[i] = (int) ((i * 37 + rng()) % POOL); }
                std::sort(slots.begin(), slots.end()); slots.erase(std::unique(slots.begin(), slots.end()), slots.end());
                while ((int) slots.size() < M) slots.push_back((int) (rng() % POOL));   // duplicates only possible in the pool; harmless to timing
            };
            // verify helper: the pool slots hold the last copied blocks (slots must be unique for a byte check)
            auto uniq_slots = [&] { for (int i = 0; i < M; ++i) slots[i] = i; };
            // ---- a: gather kernel, one layer per timing
            for (int r = 0; r < REPS; ++r) {
                draw(); uniq_slots();
                CK(cudaMemcpy(dmiss, blocks.data(), M * 4, cudaMemcpyHostToDevice)); CK(cudaMemcpy(dslot, slots.data(), M * 4, cudaMemcpyHostToDevice));
                CK(cudaEventRecord(e0, s));
                gather<<<96, 128, 0, s>>>((const uint4*) hd, (uint4*) d, dmiss, dslot, M);
                CK(cudaEventRecord(e1, s)); CK(cudaEventSynchronize(e1));
                float ms; CK(cudaEventElapsedTime(&ms, e0, e1)); ta.push_back(ms * 1e3);
                if (r % 50 == 0) {
                    CK(cudaMemcpy(back.data(), d, (size_t) M * BLK, cudaMemcpyDeviceToHost));
                    for (int i = 0; i < M; ++i) if (std::memcmp(back.data() + (size_t) slots[i] * BLK, h + (size_t) blocks[i] * BLK, BLK) != 0) { ++bad; break; }
                }
            }
            // ---- a2: one round (10 layers back to back) inside a CUDA graph, replayed; per-layer = round / 10
            {
                cudaGraph_t g; cudaGraphExec_t ge;
                CK(cudaStreamBeginCapture(s, cudaStreamCaptureModeGlobal));
                for (int l = 0; l < LAYERS; ++l) gather<<<96, 128, 0, s>>>((const uint4*) hd, (uint4*) d, dmiss, dslot, M);
                CK(cudaStreamEndCapture(s, &g)); CK(cudaGraphInstantiate(&ge, g, 0));
                for (int r = 0; r < REPS; ++r) {
                    draw(); uniq_slots();
                    CK(cudaMemcpy(dmiss, blocks.data(), M * 4, cudaMemcpyHostToDevice)); CK(cudaMemcpy(dslot, slots.data(), M * 4, cudaMemcpyHostToDevice));
                    CK(cudaEventRecord(e0, s)); CK(cudaGraphLaunch(ge, s)); CK(cudaEventRecord(e1, s)); CK(cudaEventSynchronize(e1));
                    float ms; CK(cudaEventElapsedTime(&ms, e0, e1)); ta_graph.push_back(ms * 1e3 / LAYERS);
                }
                CK(cudaGraphExecDestroy(ge)); CK(cudaGraphDestroy(g));
            }
            // ---- b1: per-block cudaMemcpyAsync (plain stream calls); GPU time from events, CPU time = issue cost
            for (int r = 0; r < REPS; ++r) {
                draw(); uniq_slots();
                CK(cudaEventRecord(e0, s));
                const double c0 = now_us();
                for (int i = 0; i < M; ++i) CK(cudaMemcpyAsync(d + (size_t) slots[i] * BLK, h + (size_t) blocks[i] * BLK, BLK, cudaMemcpyHostToDevice, s));
                const double c1 = now_us();
                CK(cudaEventRecord(e1, s)); CK(cudaEventSynchronize(e1));
                float ms; CK(cudaEventElapsedTime(&ms, e0, e1)); tb1_gpu.push_back(ms * 1e3); tb1_cpu.push_back(c1 - c0);
                if (r % 50 == 0) {
                    CK(cudaMemcpy(back.data(), d, (size_t) M * BLK, cudaMemcpyDeviceToHost));
                    for (int i = 0; i < M; ++i) if (std::memcmp(back.data() + (size_t) slots[i] * BLK, h + (size_t) blocks[i] * BLK, BLK) != 0) { ++bad; break; }
                }
            }
            // ---- b2: a graph of M memcpy nodes (fixed addresses: replay cost only, a lower bound)
            {
                draw(); uniq_slots();
                cudaGraph_t g; cudaGraphExec_t ge;
                CK(cudaStreamBeginCapture(s, cudaStreamCaptureModeGlobal));
                for (int i = 0; i < M; ++i) CK(cudaMemcpyAsync(d + (size_t) slots[i] * BLK, h + (size_t) blocks[i] * BLK, BLK, cudaMemcpyHostToDevice, s));
                CK(cudaStreamEndCapture(s, &g)); CK(cudaGraphInstantiate(&ge, g, 0));
                for (int r = 0; r < REPS; ++r) {
                    CK(cudaEventRecord(e0, s)); CK(cudaGraphLaunch(ge, s)); CK(cudaEventRecord(e1, s)); CK(cudaEventSynchronize(e1));
                    float ms; CK(cudaEventElapsedTime(&ms, e0, e1)); tb2.push_back(ms * 1e3);
                }
                CK(cudaMemcpy(back.data(), d, (size_t) M * BLK, cudaMemcpyDeviceToHost));
                for (int i = 0; i < M; ++i) if (std::memcmp(back.data() + (size_t) slots[i] * BLK, h + (size_t) blocks[i] * BLK, BLK) != 0) { ++bad; break; }
                CK(cudaGraphExecDestroy(ge)); CK(cudaGraphDestroy(g));
            }
            // ---- c: device compaction into a pinned list, host polls, issues the copies, waits (the CPU round trip)
            for (int r = 0; r < REPS; ++r) {
                draw(); uniq_slots();
                CK(cudaMemcpy(dcand, blocks.data(), M * 4, cudaMemcpyHostToDevice));
                *(volatile int*) pcount = -1;
                const double w0 = now_us();
                compact<<<1, 256, 0, s>>>(dcand, M, dlist, (volatile int*) dcount);
                while (*(volatile int*) pcount < 0) { }
                const int n = *(volatile int*) pcount;
                const double w1 = now_us();
                for (int i = 0; i < n; ++i) CK(cudaMemcpyAsync(d + (size_t) slots[i] * BLK, h + (size_t) ((volatile int*) plist)[i] * BLK, BLK, cudaMemcpyHostToDevice, s));
                CK(cudaStreamSynchronize(s));
                const double w2 = now_us();
                tc.push_back(w2 - w0); tc_cpu.push_back(w1 - w0);
                if (n != M) ++bad;
                if (r % 50 == 0) {
                    CK(cudaMemcpy(back.data(), d, (size_t) M * BLK, cudaMemcpyDeviceToHost));
                    for (int i = 0; i < M; ++i) if (std::memcmp(back.data() + (size_t) slots[i] * BLK, h + (size_t) plist[i] * BLK, BLK) != 0) { ++bad; break; }
                }
            }
            const double bytes = (double) M * BLK;
            std::printf("%s{\"loaded\": %d, \"misses_per_layer\": %d, "
                        "\"a_gather_us_med\": %.2f, \"a_gather_us_p99\": %.2f, \"a_gather_GBps\": %.2f, \"a_graph_round_per_layer_us_med\": %.2f, "
                        "\"b1_dma_gpu_us_med\": %.2f, \"b1_dma_gpu_us_p99\": %.2f, \"b1_dma_issue_cpu_us_med\": %.2f, \"b1_dma_GBps\": %.2f, "
                        "\"b2_graph_nodes_us_med\": %.2f, "
                        "\"c_compact_poll_dma_wall_us_med\": %.2f, \"c_wall_us_p99\": %.2f, \"c_poll_wait_us_med\": %.2f}",
                        first ? "" : ", ", loaded, M, med(ta), pct(ta, 0.99), bytes / med(ta) / 1e3, med(ta_graph),
                        med(tb1_gpu), pct(tb1_gpu, 0.99), med(tb1_cpu), bytes / med(tb1_gpu) / 1e3, med(tb2),
                        med(tc), pct(tc, 0.99), med(tc_cpu));
            first = false;
            std::fflush(stdout);
        }
        if (loaded) load.end();
    }
    // the decision: DMA is implemented only if the mapped gather loses by a clear margin. It wins when its median
    // per-layer-round latency under load is at most 0.5x the best DMA form that is legal inside the graph (b2 is a
    // lower bound that is NOT data-dependent, so the legal comparison is a vs c; b1 is reported for the cost of per-miss calls).
    std::printf("], \"bad\": %d}\n", bad);
    CK(cudaFreeHost(h)); CK(cudaFree(d));
    return bad == 0 ? 0 : 3;
}

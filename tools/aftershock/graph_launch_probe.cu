// AS-02 unprofiled graph launch-to-start probe (no CUPTI, no nsys): CUDA events and wall clock only.
// A captured chain of NODES kernels (each spins about SPIN_NS) stands in for the 708-node one-row decode window (about 2.86 ms of device time).
// serial: launch graph, cudaStreamSynchronize, HOST_US of host work, repeat (the control decode loop's shape).
// ahead : launch graph i+1 (second executable) before synchronizing graph i, then HOST_US of host work (launch-ahead's shape, depth 1).
// Per iteration it reports the wall time, and the event time e0->e1 around each graph. On an idle stream e0 fires at enqueue, so e1-e0 = launch-to-start + graph;
// in the chain the same pair brackets only the graph. launch_to_start = median(serial event) - median(ahead event). Output: one JSON object.
#include <cuda_runtime.h>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>
#define CK(x) do { cudaError_t e = (x); if (e != cudaSuccess) { std::fprintf(stderr, "%s: %s\n", #x, cudaGetErrorString(e)); std::exit(1); } } while (0)
static double med(std::vector<double> v) { std::sort(v.begin(), v.end()); return v[v.size() / 2]; }
__global__ void spin(unsigned long long ns, float* sink) {
    unsigned long long t0; asm volatile("mov.u64 %0, %%globaltimer;" : "=l"(t0));
    for (;;) { unsigned long long t; asm volatile("mov.u64 %0, %%globaltimer;" : "=l"(t)); if (t - t0 >= ns) break; }
    if (threadIdx.x == 0 && ns == 0) sink[0] = 1.f;
}
static double now_us() { return std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
static void host_work(double us) { double t = now_us(); while (now_us() - t < us) {} }
int main(int argc, char** argv) {
    const int NODES = argc > 1 ? std::atoi(argv[1]) : 708; const unsigned long long SPIN_NS = argc > 2 ? std::atoll(argv[2]) : 3800; // 708 x (3.8 us + ~0.25 us launch) ~ 2.86 ms
    const double HOST_US = argc > 3 ? std::atof(argv[3]) : 20.0; const int ITERS = argc > 4 ? std::atoi(argv[4]) : 400;
    float* sink; CK(cudaMalloc(&sink, 4));
    cudaStream_t s; CK(cudaStreamCreateWithFlags(&s, cudaStreamNonBlocking));
    cudaGraph_t g; cudaGraphExec_t ex[2];
    for (int k = 0; k < 2; ++k) {
        CK(cudaStreamBeginCapture(s, cudaStreamCaptureModeGlobal));
        for (int i = 0; i < NODES; ++i) spin<<<1, 128, 0, s>>>(SPIN_NS, sink);
        CK(cudaStreamEndCapture(s, &g)); CK(cudaGraphInstantiate(&ex[k], g, 0)); CK(cudaGraphDestroy(g));
    }
    cudaEvent_t e0[2], e1[2]; for (int k = 0; k < 2; ++k) { CK(cudaEventCreate(&e0[k])); CK(cudaEventCreate(&e1[k])); }
    for (int i = 0; i < 20; ++i) { CK(cudaGraphLaunch(ex[0], s)); CK(cudaStreamSynchronize(s)); }
    std::vector<double> wall_s, ev_s, wall_a, ev_a, dev;
    for (int rep = 0; rep < 3; ++rep) {   // interleave the modes, 3 blocks
        double t0 = now_us();
        for (int i = 0; i < ITERS; ++i) {
            CK(cudaEventRecord(e0[0], s)); CK(cudaGraphLaunch(ex[0], s)); CK(cudaEventRecord(e1[0], s)); CK(cudaStreamSynchronize(s));
            float ms; CK(cudaEventElapsedTime(&ms, e0[0], e1[0])); ev_s.push_back(ms * 1000.0); host_work(HOST_US);
        }
        wall_s.push_back((now_us() - t0) / ITERS);
        t0 = now_us();
        CK(cudaEventRecord(e0[0], s)); CK(cudaGraphLaunch(ex[0], s)); CK(cudaEventRecord(e1[0], s));
        for (int i = 0; i < ITERS; ++i) {
            int c = i & 1, n = c ^ 1;
            if (i + 1 < ITERS) { CK(cudaEventRecord(e0[n], s)); CK(cudaGraphLaunch(ex[n], s)); CK(cudaEventRecord(e1[n], s)); }
            CK(cudaEventSynchronize(e1[c]));
            float ms; CK(cudaEventElapsedTime(&ms, e0[c], e1[c])); ev_a.push_back(ms * 1000.0); host_work(HOST_US);
        }
        CK(cudaStreamSynchronize(s)); wall_a.push_back((now_us() - t0) / ITERS);
    }
    // ev_a[0] of each block is an idle-stream launch; drop it from the chain median
    std::vector<double> chain; for (size_t i = 0; i < ev_a.size(); ++i) if (i % ITERS != 0) chain.push_back(ev_a[i]);
    std::printf("{\"nodes\": %d, \"spin_ns\": %llu, \"host_us\": %.1f, \"iters\": %d, \"serial_wall_us_per_iter\": [%.1f, %.1f, %.1f], \"ahead_wall_us_per_iter\": [%.1f, %.1f, %.1f], "
                "\"serial_event_us_median\": %.1f, \"ahead_event_us_median\": %.1f, \"launch_to_start_us\": %.1f, \"wall_saving_us_per_iter_median\": %.1f}\n",
                NODES, SPIN_NS, HOST_US, ITERS, wall_s[0], wall_s[1], wall_s[2], wall_a[0], wall_a[1], wall_a[2], med(ev_s), med(chain), med(ev_s) - med(chain), med(wall_s) - med(wall_a));
}

#define exl3_pair_bands_v8_dev_kernel clone_exl3_pair_bands_v8_dev_kernel
#include <cstdlib>
#define launch_pair clone_launch_pair
#define load_pair clone_load_pair
#include "exl3_pair_w4.cu"
#undef launch_pair
#undef load_pair
#include "basalt/kernels/cuda_launch.hpp"
#include <cstdio>

namespace basalt::kernels {
extern "C" void __real__ZN6basalt7kernels11launch_pairILi4EEEvRKNS0_13PairV8DevArgsE4dim3bP11CUstream_st(const PairV8DevArgs&, dim3, bool, cudaStream_t);
extern "C" void __wrap__ZN6basalt7kernels11launch_pairILi4EEEvRKNS0_13PairV8DevArgsE4dim3bP11CUstream_st(const PairV8DevArgs& a, dim3 grid, bool bands, cudaStream_t s) {
    if (bands && !a.is_down && a.n_mat == 2 && a.n_in == 2048 && a.n_out == 512 && grid.x == 32) {
        static const char mode = std::getenv("GU_MODE") ? *std::getenv("GU_MODE") : 'A';
        if (mode != 'A') {
            static const int loaded = [](){
                cudaFuncAttributes attr{};
                if(cudaFuncGetAttributes(&attr,clone_exl3_pair_bands_v8_dev_kernel<4>)!=cudaSuccess) std::abort();
                return std::fprintf(stderr,"preloaded GU regs %d\n",attr.numRegs);
            }();
            (void) loaded;
        }
        if (mode != 'C') return __real__ZN6basalt7kernels11launch_pairILi4EEEvRKNS0_13PairV8DevArgsE4dim3bP11CUstream_st(a,grid,bands,s);
        static const int logged = std::fprintf(stderr, "STARFIRE GU clone gridX=%u\n", grid.x);
        (void) logged;
        launch_pdl(clone_exl3_pair_bands_v8_dev_kernel<4>, grid, dim3(128), 0, s, a);
        return;
    }
    __real__ZN6basalt7kernels11launch_pairILi4EEEvRKNS0_13PairV8DevArgsE4dim3bP11CUstream_st(a, grid, bands, s);
}
} // namespace basalt::kernels

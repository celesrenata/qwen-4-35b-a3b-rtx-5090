#include <cstdlib>
#include "exl3_band_pair.cuh"
#include "basalt/kernels/cuda_launch.hpp"
#include <cstdio>

namespace basalt::kernels {
namespace {
// Device-planned band-pair multi-rate PAIR1 stage for exl3_expert_grouped_v8_dev (W16 and W18).
template<int NWARP, bool GU = false>
__device__ __forceinline__ void isolated_exl3_pair_bands_v8_dev_stage(const PairV8DevArgs& a, unsigned bx, unsigned by,
                                                             float (*part)[NWARP][8][16],
                                                             uint32_t (*wsmem)[2][256], uint32_t (*sm_meta)[3]) {
    const int nin = GU ? 2048 : a.n_in, nout = GU ? 512 : a.n_out;
    const bool down = !GU && a.is_down;
    const int warp = threadIdx.x >> 5, lane = threadIdx.x & 31, nb = nin / kHad;
    pdl_launch_dependents();
    pdl_wait();
    const int ng = *a.n_groups;
    for (int g = (int) by; g < ng; g += (int) gridDim.y) {
        const int e0 = a.grp_start[g], e1 = a.grp_start[g + 1];
        if (e0 >= e1) continue;
        const int ex = a.ent_expert_ids[a.ent_dst[e0]];
        if (ex < 0) continue;
        const Exl3ExpertDesc& d = a.descs[ex];
        const int n = down ? (int) d.d_n : (int) d.gu_n;
        const int window = down ? (int) d.d_window : (int) d.gu_window;
        if (lane == 0) {
            sm_meta[warp][0] = down ? d.d_mult : d.gu_mult;
            sm_meta[warp][1] = down ? d.d_mask0 : d.gu_mask0;
            sm_meta[warp][2] = down ? d.d_mask1 : d.gu_mask1;
        }
        __syncwarp();
        const int pbands = nout / 32, m = (int) bx / pbands, pb = (int) bx % pbands, kt_n = nin / 16;
        const size_t moff = down ? (size_t) d.down_off : (size_t) m * (size_t) d.up_off;
        const uint32_t* tiles = (const uint32_t*) (a.grp_ptr[g] + moff) + (size_t) pb * (size_t) kt_n * (size_t) n;
        const ActRef xm{a.x.hi + (size_t) m * a.cap * nin, a.x.lo + (size_t) m * a.cap * nin,
                        a.x.inv + (size_t) m * a.cap * (nin / kHad)};
        float* om = a.out + (size_t) m * a.cap * nout;
        const bool more_groups = g + (int) gridDim.y < ng;
        const int b0 = warp * nb / NWARP, b1 = (warp + 1) * nb / NWARP;
        auto get_masks = [&](uint32_t& mult, uint32_t& mask0, uint32_t& mask1) {
            mult = sm_meta[warp][0]; mask0 = sm_meta[warp][1]; mask1 = sm_meta[warp][2];
        };
        for (int e = e0; e < e1; e += 8) {
            const int nc = min(8, e1 - e);
            if (GU && n == 64 && window == 16 && nc > 4) {
                band_pair_cpasync_wide_impl<64, 2, 256, false, 16>(
                    tiles, 64, 0u, 0u, 0u, b0, b1, xm, e, nc, nin,
                    part[0][warp], part[1][warp], nullptr, wsmem[warp], lane, false);
            } else if (window == cpu::kStqPairW18Window) {
                uint32_t mult, mask0, mask1;
                get_masks(mult, mask0, mask1);
#pragma unroll 1
                for (int sub = 0; sub < nc; sub += 4) {
                    band_pair_cpasync_narrow<2, 256, 18>(tiles, n, mult, mask0, mask1, b0, b1, xm, e + sub,
                                                         min(4, nc - sub), nin, part[0][warp] + sub,
                                                         part[1][warp] + sub, wsmem[warp], lane, false);
                }
            } else {
                band_pair_high<256, 16, true>(tiles, n, get_masks, b0, b1, xm, e, nc,
                                              nin, part[0][warp], part[1][warp], wsmem[warp], lane, false);
            }
            __syncthreads();
            for (int idx = (int) threadIdx.x; idx < 32 * nc; idx += 32 * NWARP) {
                const int c = idx >> 5, o = idx & 31, s2 = o >> 4, o16 = o & 15;
                float v = part[s2][0][c][o16];
#pragma unroll
                for (int w = 1; w < NWARP; ++w) v += part[s2][w][c][o16];
                om[(size_t) (e + c) * nout + 32 * pb + o] = v;
            }
            if (e + 8 < e1 || more_groups) __syncthreads();
        }
    }
}

template<int NWARP, bool GU = false>
__global__ void __launch_bounds__(32 * NWARP, NWARP == 4 ? 6 : (NWARP == 5 ? 4 : 3))
isolated_exl3_pair_bands_v8_dev_kernel(PairV8DevArgs a) {
    __shared__ float part[2][NWARP][8][16];
    alignas(16) __shared__ uint32_t wsmem[NWARP][2][256];
    __shared__ uint32_t sm_meta[NWARP][3];
    isolated_exl3_pair_bands_v8_dev_stage<NWARP, GU>(a, blockIdx.x, blockIdx.y, part, wsmem, sm_meta);
}

}  // namespace
extern "C" void __real__ZN6basalt7kernels11launch_pairILi4EEEvRKNS0_13PairV8DevArgsE4dim3bP11CUstream_st(const PairV8DevArgs&, dim3, bool, cudaStream_t);
extern "C" void __wrap__ZN6basalt7kernels11launch_pairILi4EEEvRKNS0_13PairV8DevArgsE4dim3bP11CUstream_st(const PairV8DevArgs& a, dim3 grid, bool bands, cudaStream_t s) {
    if (bands && !a.is_down && a.n_mat == 2 && a.n_in == 2048 && a.n_out == 512 && grid.x == 32) {
        static const char mode = std::getenv("GU_MODE") ? *std::getenv("GU_MODE") : 'A';
        if (mode != 'A') {
            static const int loaded = [](){
                cudaFuncAttributes attr{};
                if(cudaFuncGetAttributes(&attr,isolated_exl3_pair_bands_v8_dev_kernel<4,true>)!=cudaSuccess) std::abort();
                return std::fprintf(stderr,"preloaded GU regs %d\n",attr.numRegs);
            }();
            (void) loaded;
        }
        if (mode != 'C') return __real__ZN6basalt7kernels11launch_pairILi4EEEvRKNS0_13PairV8DevArgsE4dim3bP11CUstream_st(a,grid,bands,s);
        static const int logged = std::fprintf(stderr, "STARFIRE GU isolated gridX=%u\n", grid.x);
        (void) logged;
        launch_pdl(isolated_exl3_pair_bands_v8_dev_kernel<4, true>, grid, dim3(128), 0, s, a);
        return;
    }
    __real__ZN6basalt7kernels11launch_pairILi4EEEvRKNS0_13PairV8DevArgsE4dim3bP11CUstream_st(a, grid, bands, s);
}
} // namespace basalt::kernels

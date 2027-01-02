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
static bool special=false;
extern "C" void __real__ZN6basalt7kernels11launch_pairILi4EEEvRKNS0_13PairV8DevArgsE4dim3bP11CUstream_st(const PairV8DevArgs&, dim3, bool, cudaStream_t);
extern "C" void __wrap__ZN6basalt7kernels11launch_pairILi4EEEvRKNS0_13PairV8DevArgsE4dim3bP11CUstream_st(const PairV8DevArgs& a, dim3 grid, bool bands, cudaStream_t s) {
    if (special && bands && !a.is_down && a.n_mat == 2 && a.n_in == 2048 && a.n_out == 512 && grid.x == 32) {
        static const int logged = std::fprintf(stderr, "STARFIRE GU isolated gridX=%u\n", grid.x);
        (void) logged;
        launch_pdl(isolated_exl3_pair_bands_v8_dev_kernel<4, true>, grid, dim3(128), 0, s, a);
        return;
    }
    __real__ZN6basalt7kernels11launch_pairILi4EEEvRKNS0_13PairV8DevArgsE4dim3bP11CUstream_st(a, grid, bands, s);
}
} // namespace basalt::kernels
#include <cuda_profiler_api.h>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <algorithm>
using namespace basalt::kernels;
#define CHECK(x) do{if(!(x)){fprintf(stderr,"fixed failed %d %s\n",__LINE__,#x);abort();}}while(0)
#define CU(x) do{cudaError_t err=(x);if(err){fprintf(stderr,"%s line %d\n",cudaGetErrorString(err),__LINE__);abort();}}while(0)
using U=unsigned long long;
struct Plan {
    int index,cap,grid,ng,rows,nt,starts[257],dst[4096],tok[4096],ids[4096];
    float limit;
    U ptr[256];
    Exl3ExpertDesc desc[256];
    float x[512*2048];
};
__device__ __align__(16) unsigned char saved[2*sizeof(Plan)];
__device__ int calls;
__global__ void snapshot(const Exl3ExpertDesc* desc,const int* ids,const U* ptr,const int* start,const int* ng,
                         const int* dst,const int* tok,int cap,const float* x,int grid,float limit){
    __shared__ int seq;
    int i=threadIdx.x;
    if(i==0)seq=atomicAdd(&calls,1);
    __syncthreads();
    if(seq!=8017 && seq!=16017)return;
    auto& a=reinterpret_cast<Plan*>(saved)[seq==8017?0:1];
    if(*ng<1||*ng>256||cap>4096)return;
    int rows=start[*ng];
    if(rows<1||rows>cap)return;
    if(!i){a.ng=*ng;a.rows=rows;a.index=seq;a.grid=grid;a.cap=cap;a.limit=limit;}
    if(i<*ng){a.ptr[i]=ptr[i];a.starts[i]=start[i];}
    if(!i)a.starts[*ng]=rows;
    for(int j=i;j<rows;j+=256){
        int d=dst[j];a.dst[j]=d;a.tok[j]=tok[j];
        if(d>=0&&d<4096)a.ids[d]=ids[d];
        atomicMax(&a.nt,tok[j]+1);
    }
    __syncthreads();
    if(a.nt>512)return;
    if(i<*ng && start[i]<start[i+1]){
        int e=ids[dst[start[i]]];
        if(e>=0&&e<256)a.desc[e]=desc[e];
    }
    for(int j=i;j<a.nt*2048;j+=256)a.x[j]=x[j];
}
#define PARAMS long ne,long nf,const Exl3ExpertDesc* desc,const int* ids,const U* ptr,const int* start,const int* ng,const int* dst,const int* tok,long cg,long cap,const float* x,void* scratch,float* out,void* s,long grid,float limit
extern "C" void __real__ZN6basalt7kernels26exl3_expert_grouped_v8_devEllPKNS0_14Exl3ExpertDescEPKiPKyS5_S5_S5_S5_llPKfPvPfSA_lf(PARAMS);
extern "C" void __wrap__ZN6basalt7kernels26exl3_expert_grouped_v8_devEllPKNS0_14Exl3ExpertDescEPKiPKyS5_S5_S5_S5_llPKfPvPfSA_lf(PARAMS){
    snapshot<<<1,256,0,(cudaStream_t)s>>>(desc,ids,ptr,start,ng,dst,tok,cap,x,grid,limit);
    __real__ZN6basalt7kernels26exl3_expert_grouped_v8_devEllPKNS0_14Exl3ExpertDescEPKiPKyS5_S5_S5_S5_llPKfPvPfSA_lf(ne,nf,desc,ids,ptr,start,ng,dst,tok,cg,cap,x,scratch,out,s,grid,limit);
}
static size_t bytes(Plan& a,int g){
    int e=a.ids[a.dst[a.starts[g]]];CHECK(e>=0&&e<256);
    auto d=a.desc[e];CHECK(d.gu_n==64&&d.d_n==64&&d.vec_off<2000000);
    return std::max(d.vec_off+15360u,d.down_off+524288u);
}
extern "C" void dump_fixed(){
    CU(cudaDeviceSynchronize());
    auto plans=new Plan[2];
    CU(cudaMemcpyFromSymbol(plans,saved,sizeof(saved)));
    auto f=fopen(getenv("FIXED_DATA"),"wb");CHECK(f);
    for(int j=0;j<2;j++){
        auto& a=plans[j];
        fprintf(stderr,"plan %d groups %d rows %d nt %d cap %d grid %d\n",a.index,a.ng,a.rows,a.nt,a.cap,a.grid);
        CHECK(a.ng>0&&a.nt>0&&a.nt<=512);
        CHECK(fwrite(&a,sizeof a,1,f)==1);
        for(int g=0;g<a.ng;g++){
            CHECK(a.starts[g]<a.starts[g+1]);
            std::vector<char> buf(bytes(a,g));
            CU(cudaMemcpy(buf.data(),(void*)a.ptr[g],buf.size(),cudaMemcpyDeviceToHost));
            CHECK(fwrite(buf.data(),buf.size(),1,f)==1);
        }
    }
    CHECK(!fclose(f));delete[] plans;
}
static int replay(){
    auto f=fopen(getenv("FIXED_DATA"),"rb");CHECK(f);
    auto h=new Plan;
    Plan* d;float* out;void* scratch;char* weights;
    CU(cudaMalloc(&d,sizeof(Plan)));CU(cudaMalloc(&out,4096*8192));CU(cudaMalloc(&scratch,4096*40000));
    CU(cudaMalloc(&weights,256ull*2100000));
    cudaStream_t s;CU(cudaStreamCreate(&s));
    cudaEvent_t begin,end;CU(cudaEventCreate(&begin));CU(cudaEventCreate(&end));
    bool ncu=getenv("COUNTERS");
    bool single=getenv("ONE_ARM");
    for(int j=0;j<2;j++){
        CHECK(fread(h,sizeof *h,1,f)==1);
        size_t off=0;
        printf("plan %d %d %d %d %d sizes",h->index,h->ng,h->rows,h->cap,h->nt);
        for(int g=0;g<h->ng;g++){
            printf(" %d",h->starts[g+1]-h->starts[g]);
            std::vector<char> buf(bytes(*h,g));
            CHECK(fread(buf.data(),buf.size(),1,f)==1);
            h->ptr[g]=(U)(weights+off);
            CU(cudaMemcpy(weights+off,buf.data(),buf.size(),cudaMemcpyHostToDevice));
            off+=(buf.size()+255)&~size_t(255);
        }
        puts("");
        CU(cudaMemcpy(d,h,sizeof *h,cudaMemcpyHostToDevice));
        CU(cudaMemset(out,0,4096*8192));
        size_t sz=4096*8192;
        std::vector<char> ref(sz),test(sz);
        auto launch=[&](bool overlap){
            PdlScope scope(overlap);
            __real__ZN6basalt7kernels26exl3_expert_grouped_v8_devEllPKNS0_14Exl3ExpertDescEPKiPKyS5_S5_S5_S5_llPKfPvPfSA_lf(2048,512,d->desc,d->ids,d->ptr,d->starts,&d->ng,d->dst,d->tok,h->cap,h->cap,d->x,scratch,out,s,h->grid,h->limit);
        };
        special=false;launch(false);CU(cudaStreamSynchronize(s));
        CU(cudaMemcpy(ref.data(),out,sz,cudaMemcpyDeviceToHost));
        for(int mode=0;mode<2;mode++){
            cudaGraphExec_t graphs[2];
            for(int arm=0;arm<2;arm++){
                special=arm;
                CU(cudaMemset(out,0,sz));
                launch(mode);CU(cudaStreamSynchronize(s));
                cudaGraph_t graph;
                long before=pdl_count();
                CU(cudaStreamBeginCapture(s,cudaStreamCaptureModeThreadLocal));
                launch(mode);
                CU(cudaStreamEndCapture(s,&graph));
                printf("graph %d %d pdl %ld\n",mode,arm,pdl_count()-before);
                CHECK((pdl_count()>before)==bool(mode));
                CU(cudaGraphInstantiate(graphs+arm,graph,0));
                CU(cudaGraphDestroy(graph));
                CU(cudaGraphLaunch(graphs[arm],s));CU(cudaStreamSynchronize(s));
                CU(cudaMemcpy(test.data(),out,sz,cudaMemcpyDeviceToHost));
                CHECK(test==ref);
            }
            if(ncu){
                if(mode==0){
                    for(int arm:{0,1,1,0}){
                        for(int i=0;i<12;i++)CU(cudaGraphLaunch(graphs[arm],s));
                        CU(cudaStreamSynchronize(s));
                        CU(cudaProfilerStart());
                        CU(cudaGraphLaunch(graphs[arm],s));CU(cudaStreamSynchronize(s));
                        CU(cudaProfilerStop());
                    }
                }
            }else{
                for(int r=0;r<(single?1:4);r++)for(int arm:{0,1,1,0,1,0,0,1}){
                    if(single&&atoi(getenv("ONE_ARM"))!=arm)continue;
                    for(int i=0;i<16;i++)CU(cudaGraphLaunch(graphs[arm],s));
                    CU(cudaEventRecord(begin,s));
                    for(int i=0;i<128;i++)CU(cudaGraphLaunch(graphs[arm],s));
                    CU(cudaEventRecord(end,s));CU(cudaEventSynchronize(end));
                    float ms;CU(cudaEventElapsedTime(&ms,begin,end));
                    printf("time %d %d %d %.6f\n",j,mode,arm,ms*1000/128);
                }
            }
            for(auto g:graphs)CU(cudaGraphExecDestroy(g));
        }
    }
    puts("exact");return 0;
}
extern "C" int __real_main(int,char**);
extern "C" int __wrap_main(int argc,char**argv){
    if(getenv("REPLAY_FIXED"))return replay();
    return __real_main(argc,argv);
}

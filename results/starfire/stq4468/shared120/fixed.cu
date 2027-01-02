#include "exl3_pair.cuh"
#include "basalt/kernels/pdl.hpp"
#include <cstdio>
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
    FILE* output=fopen(getenv("FIXED_OUTPUT"),"wb");CHECK(output);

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
        launch(false);CU(cudaStreamSynchronize(s));
        CU(cudaMemcpy(ref.data(),out,sz,cudaMemcpyDeviceToHost));
        CHECK(fwrite(ref.data(),sz,1,output)==1);
        for(int mode=0;mode<2;mode++){
            cudaGraphExec_t graphs[1];
            for(int arm=0;arm<1;arm++){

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
            for(int r=0;r<8;r++){
                for(int i=0;i<16;i++)CU(cudaGraphLaunch(graphs[0],s));
                CU(cudaEventRecord(begin,s));
                for(int i=0;i<128;i++)CU(cudaGraphLaunch(graphs[0],s));
                CU(cudaEventRecord(end,s));CU(cudaEventSynchronize(end));
                float ms;CU(cudaEventElapsedTime(&ms,begin,end));
                printf("time %d %d %.6f\n",j,mode,ms*1000/128);
            }
            for(auto g:graphs)CU(cudaGraphExecDestroy(g));
        }
    }
    CHECK(!fclose(output));puts("exact");return 0;
}
extern "C" int __real_main(int,char**);
extern "C" int __wrap_main(int argc,char**argv){
    if(getenv("REPLAY_FIXED"))return replay();
    return __real_main(argc,argv);
}

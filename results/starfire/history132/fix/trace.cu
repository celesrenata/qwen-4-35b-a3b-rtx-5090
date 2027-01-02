#include "pool28.cuh"
#include <cuda_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <vector>
namespace {
constexpr int limit=48000;
struct Trace {
    int pos,layer,token,n,row,width,blocks,cells;
    int ids[2052];
    float query[512];
};
__device__ Trace records[limit];
__device__ int used;
struct Focus {
    int pos,first,row,n,token,ps,blocks,index;
    float keys[256],tail[384],pair[2];
};
__device__ Focus focus[512];
__device__ int count_focus;
__device__ float full[64][65000];
__device__ int count_full;
__global__ void capture(int layer,int n,int pitch,int cap,const int* steps,const int* tokens,const int* ids,const float* scores,const float* q,const float* pool,int ps,const float* tail) {
    int t=threadIdx.x;
    if (steps[0]<131060 || steps[0]>259100) return;
    __shared__ int start;
    if (t==0) start=atomicAdd(&used,n);
    __syncthreads();
    if(start+n>limit)return;
    for(int i=0;i<n;i++) {
        Trace& r=records[start+i];
        const int* s=steps+i*4;
        int blocks=s[2], count=s[3];
        if(layer==23 && s[0]>=258167 && s[0]<=258187) {
            __shared__ int ix,fx;
            if(t==0){ix=atomicAdd(&count_focus,1);fx=s[0]==258179?atomicAdd(&count_full,1):-1;}
            __syncthreads();
            if(ix<512 && fx<64) {
                Focus &f=focus[ix];
                if(!t){
                    f.pos=s[0];f.first=steps[0];f.row=i;f.n=n;f.token=tokens?tokens[i]:-1;
                    f.ps=ps;f.blocks=blocks;f.index=start+i;
                    f.pair[0]=scores[i*pitch+1895];f.pair[1]=blocks>64543?scores[i*pitch+64543]:0;
                }
                int b=t<128?1895:64543;
                if(blocks>b){
#ifdef PACKED
                    f.keys[t]=pool28::one(pool,b*ps,t%128);
#else
                    f.keys[t]=pool[b*ps+t%128];
#endif
                }else f.keys[t]=0;
                for(int k=t;k<384;k+=256)f.tail[k]=tail[k];
                if(fx>=0)for(int k=t;k<blocks;k+=256)full[fx][k]=scores[i*pitch+k];
            }
            __syncthreads();
        }
        if(t==0){
            r.pos=s[0];r.layer=layer;r.token=tokens?tokens[i]:-1;r.n=n;r.row=i;
            r.width=count;r.blocks=blocks;r.cells=s[1];
        }
        for(int j=t;j<count && j<2052 && j<cap;j+=blockDim.x)r.ids[j]=ids[i*cap+j];
        for(int j=t;j<512;j+=blockDim.x)r.query[j]=q[i*512+j];
    }
}
}
extern "C" void trace_blocks(int layer,int n,int pitch,int cap,const int* steps,const int* tokens,const int* ids,const float* scores,const float* q,const float* pool,int ps,const float* tail,void* cs){
    capture<<<1,256,0,(cudaStream_t)cs>>>(layer,n,pitch,cap,steps,tokens,ids,scores,q,pool,ps,tail);
}
extern "C" void trace_finish(){
    static int serial=0;
    int count=0;
    if(cudaMemcpyFromSymbol(&count,used,sizeof(int))!=cudaSuccess || count<0 || count>limit)std::abort();
    char path[1024];
    std::snprintf(path,sizeof(path),"%s/%d.bin",std::getenv("TRACE_DIR"),serial++);
    auto f=std::fopen(path,"wb");
    if (!f)std::abort();
    std::vector<Trace> buf(64);
    for(int i=0;i<count;i+=64){
        int n=count-i<64?count-i:64;
        if(cudaMemcpyFromSymbol(buf.data(),records,n*sizeof(Trace),i*sizeof(Trace))!=cudaSuccess ||
           std::fwrite(buf.data(),sizeof(Trace),n,f)!=(size_t)n)std::abort();
    }
    if(std::fclose(f)!=0)std::abort();
    int nf=0,ns=0;
    if(cudaMemcpyFromSymbol(&nf,count_focus,4)!=cudaSuccess || cudaMemcpyFromSymbol(&ns,count_full,4)!=cudaSuccess || nf>512 || ns>64)std::abort();
    if(nf){
        std::vector<Focus> v(nf);
        std::vector<float> a(ns*65000);
        if(cudaMemcpyFromSymbol(v.data(),focus,nf*sizeof(Focus))!=cudaSuccess||cudaMemcpyFromSymbol(a.data(),full,a.size()*4)!=cudaSuccess)std::abort();
        std::snprintf(path,sizeof(path),"%s/%d.keys",std::getenv("TRACE_DIR"),serial-1);
        f=std::fopen(path,"wb");
        if(!f||fwrite(&nf,4,1,f)!=1||fwrite(v.data(),sizeof(Focus),nf,f)!=nf||fwrite(a.data(),4,a.size(),f)!=a.size()||fclose(f))std::abort();
    }
    count=0;
    if(cudaMemcpyToSymbol(count_focus,&count,4)!=cudaSuccess||cudaMemcpyToSymbol(count_full,&count,4)!=cudaSuccess)std::abort();
    if(cudaMemcpyToSymbol(used,&count,sizeof(int))!=cudaSuccess)std::abort();
}

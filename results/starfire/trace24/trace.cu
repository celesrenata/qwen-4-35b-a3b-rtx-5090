#include <cuda_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <vector>
namespace {
constexpr int limit=4800, cols=33100;
struct Trace {
    int pos,layer,token,n,row,width,blocks,cells;
    int ids[2052];
    float query[512],scores[cols];
};
__device__ Trace records[limit];
__device__ int used;
__global__ void capture(int layer,int n,int pitch,int cap,const int* steps,const int* tokens,const int* ids,const float* scores,const float* q) {
    int t=threadIdx.x;
    if (steps[0]<32760 || steps[0]>131350) return;
    __shared__ int start;
    if (t==0) start=atomicAdd(&used,n);
    __syncthreads();
    if(start+n>limit)return;
    for(int i=0;i<n;i++) {
        Trace& r=records[start+i];
        const int* s=steps+i*4;
        int blocks=s[2], count=s[3];
        if(t==0){
            r.pos=s[0];r.layer=layer;r.token=tokens?tokens[i]:-1;r.n=n;r.row=i;
            r.width=count;r.blocks=blocks;r.cells=s[1];
        }
        for(int j=t;j<count && j<2052 && j<cap;j+=blockDim.x)r.ids[j]=ids[i*cap+j];
        for(int j=t;j<512;j+=blockDim.x)r.query[j]=q[i*512+j];
        for(int j=t;j<blocks && j<cols;j+=blockDim.x)r.scores[j]=scores[i*pitch+j];
    }
}
}
extern "C" void trace_blocks(int layer,int n,int pitch,int cap,const int* steps,const int* tokens,const int* ids,const float* scores,const float* q,void* cs){
    capture<<<1,256,0,(cudaStream_t)cs>>>(layer,n,pitch,cap,steps,tokens,ids,scores,q);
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
    count=0;
    if(cudaMemcpyToSymbol(used,&count,sizeof(int))!=cudaSuccess)std::abort();
}

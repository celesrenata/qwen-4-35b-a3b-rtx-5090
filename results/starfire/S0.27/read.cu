#include <cuda_runtime.h>
#include <cuda_bf16.h>
#include "basalt/kernels/kv_fp4.cuh"
using namespace basalt::kernels;
// One thread per element. Read only the accepted query's selections.
// Preserve a contiguous tail. The older portion samples the sorted indexer result.
__global__ void unpack(const unsigned char* key,const unsigned char* val,
 const unsigned char* hk,const unsigned char* hv,const int* table,
 const int* ids,int pageSize,int p,int cap,__nv_bfloat16* out,int* error){
 int row=blockIdx.x,head=blockIdx.y&1,v=blockIdx.y>>1,d=threadIdx.x;
 if(row>=p)return;
 int cell=row;
 if(p>2048){
  if(row>=1536)cell=p-2048+row;
  else cell=ids[row*(min(cap,p)-512)/1536];
 }
 if(cell<0||cell>=p||(p>2048 && row<1536 && cell>=p-512)){
  if(d==0)atomicOr(error,1);
  return;
 }
 int page=table[cell/pageSize];
 const unsigned char* pool=v?val:key;
 if(page<0){
  pool=v?hv:hk;
  if(!pool){if(d==0)atomicOr(error,2);return;}
  page=cell/pageSize;
 }
 long long id=((long long)page*2+head)*pageSize+cell%pageSize;
 const unsigned char* b=pool+id*144+(d/32)*18;
 int code=(b[2+d%16]>>((d%32>=16)*4))&15;
 float x=kv4_e2m1_value14(code)*(16384.f*kv4_e4m3_value(b[(d%32)/16]));
 __shared__ float tmp[256];
 x=kv4_hadamard256(x,tmp,d);
 out[((v*5*2048+row)*2+head)*256+d]=__float2bfloat16(x);
}
extern "C" void gather27(const unsigned char* k,const unsigned char* v,const unsigned char* hk,const unsigned char* hv,const int* pages,const int* ids,int ps,int p,int cap,void* out,int* error,cudaStream_t s){
 unpack<<<dim3(min(p,2048),4),256,0,s>>>(k,v,hk,hv,pages,ids,ps,p,cap,(__nv_bfloat16*)out,error);
}

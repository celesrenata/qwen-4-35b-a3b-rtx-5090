#pragma once
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include <cuda_runtime.h>
// Diagnostic only. Each synthetic request gets a new private output directory.
inline bool sf25_capture(int64_t p,int64_t n){
 return std::getenv("SF25_CAPTURE") && p==0 && n>=3 && n<=2048;
}
inline void sf25_write(const char* key,int layer,const float* data,size_t count,cudaStream_t stream){
 std::vector<float> host(count);
 if(cudaMemcpyAsync(host.data(),data,count*sizeof(float),cudaMemcpyDeviceToHost,stream)!=cudaSuccess ||
    cudaStreamSynchronize(stream)!=cudaSuccess) std::abort();
 auto path=std::string(std::getenv("SF25_CAPTURE"))+"/"+key+std::to_string(layer)+".f32";
 auto* f=std::fopen(path.c_str(),"wb");
 if(!f || std::fwrite(host.data(),sizeof(float),count,f)!=count || std::fclose(f)) std::abort();
}

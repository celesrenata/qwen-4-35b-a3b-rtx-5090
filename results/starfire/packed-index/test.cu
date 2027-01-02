#include "pool28.cuh"
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <random>
#define CHECK(expr) do { cudaError_t e=(expr); if (e!=cudaSuccess) { fprintf(stderr,"%d %s\n",__LINE__,cudaGetErrorString(e)); return 1; } } while (0)
// Check rows at stride 1,280 in a ten-layer arena, against independent host bit arithmetic.
constexpr int rows=8192, stride=1280, words=stride*7/8, width=128, n=rows*width;
__global__ void exercise(const unsigned* x, float* p, unsigned* y) {
    int d=threadIdx.x, i=blockIdx.x;
    size_t offset=(size_t)i*stride+width*(i%10);
    pool28::store(p,offset,d,__uint_as_float(x[i*width+d]));
    __syncthreads();
    if(d<32) reinterpret_cast<float4*>(y+i*width)[d]=pool28::read(p,offset,d);
}
unsigned expected(unsigned x) {
    unsigned e=(x>>23)&255u;
    int shift=e>=119 && e<=133 ? 0 : e>=104 && e<=118 ? 4 : 12;
    unsigned mask=(1u<<shift)-1;
    return (x&~mask) | ((x&mask)?1u<<shift:0u);
}
unsigned bf(unsigned x) {return (x+32767+((x>>16)&1))>>16;}
int main(){
    std::vector<unsigned> x(n),y(n),z(rows*words+8);
    std::mt19937 rng(4468);
    for(int i=0;i<n;i++){
        unsigned frac=rng()&0x7fffff;
        if(i<512*8){unsigned special[]={0,1,32767,32768,32769,0x7fffff,0x400000,0x7f8000};frac=special[i/512];}
        x[i]=((i%512u)<<23)|frac;
    }
    unsigned *a,*b,*p;
    CHECK(cudaMalloc(&a,n*4)); CHECK(cudaMalloc(&b,n*4)); CHECK(cudaMalloc(&p,z.size()*4));
    CHECK(cudaMemset(p,0xa5,z.size()*4)); CHECK(cudaMemcpy(a,x.data(),n*4,cudaMemcpyHostToDevice));
    exercise<<<rows,128>>>(a,reinterpret_cast<float*>(p+4),b);
    CHECK(cudaGetLastError()); CHECK(cudaMemcpy(y.data(),b,n*4,cudaMemcpyDeviceToHost));
    CHECK(cudaMemcpy(z.data(),p,z.size()*4,cudaMemcpyDeviceToHost));
    for(int i=0;i<n;i++){
        if(expected(x[i])!=y[i]){fprintf(stderr,"mismatch %d %08x -> %08x\n",i,x[i],y[i]);return 2;}
        if(((x[i]>>23)&255)!=255 && bf(x[i])!=bf(y[i]))return 3;
    }
    size_t checked=0;
    for(size_t j=0;j<z.size();j++){
        size_t i=(j-4)/words, start=4+i*words+(i%10)*112;
        if(j<4 || j>=z.size()-4 || j<start || j>=start+112){
            if(z[j]!=0xa5a5a5a5u)return 4;
            checked++;
        }
    }
    CHECK(cudaFree(a));CHECK(cudaFree(b));CHECK(cudaFree(p));
    printf("%d values, %zu guard words, all passed\n",n,checked);
}

// Host-only exercise of the real layout, pool table, page-span and paged transfer code.
// Substitute byte moves, no CUDA runtime linked or device discovery.
#include "basalt/core/device_copy.hpp"
#include "basalt/core/checkpoint_transfer.hpp"
#include "basalt/models/qwen4exp/decode/conversation_snapshot.hpp"
#include "basalt/models/qwen4exp/decode/layer.hpp"
#include <cuda_runtime.h>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
namespace basalt::log { void error(const char*, const char*, ...) { std::abort(); } }
namespace basalt::core {
void map_copy_target(void*,size_t) {}
cudaError_t mock_copy(void* d,const void* s,size_t n,cudaMemcpyKind){ std::memcpy(d,s,n); return cudaSuccess; }
}
cudaError_t mock_copy2d(void* d,size_t ds,const void* s,size_t ss,size_t w,size_t h,cudaMemcpyKind){
    assert(ds>=w && ss>=w);
    for(size_t i=0;i<h;i++)std::memcpy((char*)d+i*ds,(const char*)s+i*ss,w);
    return cudaSuccess;
}
#define device_copy mock_copy
#define cudaMemcpy2D mock_copy2d
#define cudaGetErrorString(x) "mock transfer failure"
#include "src/src/models/qwen4exp/conversation/conversation_snapshot.cpp"
using namespace basalt::core;
int main(){
    unsigned checks=0;
    for(int dim:{128,256})for(int mult:{1,2,7})for(int n:{0,1,3,4,5,7,8,9,31,127,128,129,257})for(bool indexed:{false,true}) {
        ModelGeometry g; g.idx_key_dim=dim;
        QsaState st;
        st.max_cells=257; st.idx_pooled_stride=dim*mult; st.idx_pooled_rows=257/4+2;
        Layout base{}; std::string err;
        assert(layout(st,g,n,indexed,base,err));
        for(bool fp8:{false,true}){
            st.idx_fp8=fp8;
            Layout l{};
            assert(layout(st,g,n,indexed,l,err));
            size_t rows=indexed && n ? n/4+1:0;
            size_t bytes=dim*(fp8?1:4);
            assert(l.pooled==rows*bytes && l.format==base.format+(fp8?64:0));
            assert(l.data==base.data && l.scales==base.scales);
            size_t page,stride;page_span(st,l,l.pooled,4,page,stride);
            assert(page==(rows?bytes:0) && stride==mult*page);
            if(!rows)continue;
            std::vector<uint8_t> device(stride*rows+32,0x7b),src(l.pooled),out(l.pooled);
            for(size_t i=0;i<src.size();++i)src[i]=(uint8_t)(i*13+i/bytes);
            st.idx_pooled=fp8?nullptr:(float*)device.data();st.idx_pooled_fp8=fp8?device.data():nullptr;
            assert(pools(st)[4]==device.data());
            for(size_t chunk:{size_t(1),bytes-1,bytes,bytes+7,3*bytes+5,src.size()}) {
                std::fill(device.begin(),device.end(),0x7b);
                std::fill(out.begin(),out.end(),0);
                for(size_t p=0;p<src.size();p+=chunk)
                    assert(paged_transfer(true,device.data(),page,stride,src.data()+p,std::min(chunk,src.size()-p),p,err));
                for(size_t p=0;p<src.size();p+=chunk+1)
                    assert(paged_transfer(false,device.data(),page,stride,out.data()+p,std::min(chunk+1,src.size()-p),p,err));
                assert(out==src);
                for(size_t p=0;p<device.size();++p)if(p>=stride*rows||p%stride>=page)assert(device[p]==0x7b);
                ++checks;
            }
        }
    }
    printf("PASS %u snapshot transfer round trips + format/size and padding invariants\n",checks);
}

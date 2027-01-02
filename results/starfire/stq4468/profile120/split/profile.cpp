#include <cupti.h>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <mutex>
#include <string>
#include <vector>
#include <unordered_map>
#include <cstdint>
struct Event { uint64_t start, end; unsigned key; };
struct Rec {
    std::mutex lock;
    std::vector<Event> kernels;
    std::unordered_map<std::string,unsigned> keys;
    std::vector<std::pair<uint64_t,int>> marks;
    size_t dropped=0, bad=0;
};
static Rec* data_;
extern "C" uint64_t sf_mark(int phase){
    uint64_t t=0;
    if(cuptiGetTimestamp(&t)!=CUPTI_SUCCESS) std::abort();
    data_->marks.emplace_back(t,phase);
    return t;
}
static void CUPTIAPI allocate(uint8_t** p,size_t* n,size_t* max) {
    *n=16<<20; *p=(uint8_t*)malloc(*n); *max=0;
}
static void CUPTIAPI complete(CUcontext ctx,uint32_t stream,uint8_t* buf,size_t,size_t n) {
    Rec& d=*data_;
    std::lock_guard<std::mutex> g(d.lock);
    CUpti_Activity* r=nullptr;
    CUptiResult status;
    while ((status=cuptiActivityGetNextRecord(buf,n,&r))==CUPTI_SUCCESS) {
        if(r->kind!=CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL) continue;
        auto k=(CUpti_ActivityKernel13*)r;
        if(!k->start || k->end<k->start || !k->name) {++d.bad;continue;}
        std::string name(k->name);
        if(name.find("exl3_pair_")!=std::string::npos)
            name += "_x"+std::to_string(k->gridX);
        auto i=d.keys.try_emplace(name,d.keys.size()).first->second;
        d.kernels.push_back({k->start,k->end,i});
    }
    if(status!=CUPTI_ERROR_MAX_LIMIT_REACHED) ++d.bad;
    size_t dropped=0;
    if(cuptiActivityGetNumDroppedRecords(ctx,stream,&dropped)!=CUPTI_SUCCESS) ++d.bad;
    d.dropped+=dropped;
    free(buf);
}
static void finish(){
    if(cuptiActivityFlushAll(CUPTI_ACTIVITY_FLAG_FLUSH_FORCED)!=CUPTI_SUCCESS)std::abort();
    Rec& d=*data_;
    std::lock_guard<std::mutex> g(d.lock);
    FILE* f=fopen(getenv("SF_KERNELS"),"w");
    if(!f)std::abort();
    fprintf(f,"# %zu %zu %zu\n",d.dropped,d.bad,d.kernels.size());
    for(auto& it:d.keys)fprintf(f,"K %u %s\n",it.second,it.first.c_str());
    using Pair=std::pair<unsigned long long,unsigned long long>;
    std::map<std::pair<int,unsigned>,Pair> byname;
    std::map<int,Pair> bygroup;
    std::sort(d.kernels.begin(),d.kernels.end(),[](const Event& a,const Event& b){return a.start<b.start;});
    uint64_t last=0;
    std::map<int,uint64_t> busy;
    std::vector<std::string> names(d.keys.size());
    for(auto& it:d.keys) names[it.second]=it.first;
    int stage=0;
    for(auto& k:d.kernels){
        auto it=std::upper_bound(d.marks.begin(),d.marks.end(),std::make_pair(k.start,INT32_MAX));
        int id=it==d.marks.begin()?0:std::prev(it)->second;
        if(!id)continue;
        const auto& name=names[k.key];
        if(id%10==1 && name.find("exl3_")!=std::string::npos){
            if(name.find("exl3_in_v8_dev_kernel")!=std::string::npos){if(stage!=0)fprintf(f,"X %d\n",stage);stage=1;}
            if(name.find("exl3_mid_v8_dev_kernel")!=std::string::npos){if(stage!=2)fprintf(f,"X %d\n",stage);stage=3;}
            if(name.find("exl3_out_v8_dev_kernel")!=std::string::npos){if(stage!=4)fprintf(f,"X %d\n",stage);stage=0;}
            if(name.find("exl3_pair_")!=std::string::npos){
                if(stage==1 || stage==3) fprintf(f,"P %d %d %u %llu\n",id/10,stage,k.key,(unsigned long long)(k.end-k.start));
                ++stage;
            }
        }
        if(k.end>last){busy[id%10]+=k.end-std::max(last,k.start);last=k.end;}
        auto& t=byname[{id%10,k.key}];++t.first;t.second+=k.end-k.start;
        auto& u=bygroup[id];++u.first;u.second+=k.end-k.start;
    }
    for(auto& [key,t]:byname)fprintf(f,"N %d %u %llu %llu\n",key.first,key.second,t.first,t.second);
    for(auto& [key,t]:bygroup)fprintf(f,"G %d %llu %llu\n",key,t.first,t.second);
    for(auto& it:busy)fprintf(f,"B %d %llu\n",it.first,(unsigned long long)it.second);
    fclose(f);
}
extern "C" int InitializeInjection(){
    if(data_)return 1;
    data_=new Rec;
    if(cuptiActivityRegisterCallbacks(allocate,complete)!=CUPTI_SUCCESS ||
       cuptiActivityEnable(CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL)!=CUPTI_SUCCESS)std::abort();
    atexit(finish);
    return 1;
}

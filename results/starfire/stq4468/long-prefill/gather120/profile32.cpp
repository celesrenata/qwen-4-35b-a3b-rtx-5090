#include <vector>
#include <algorithm>
#include <cupti.h>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <mutex>
#include <string>
#include <utility>
struct Span { uint64_t start,end; unsigned stream,id,x,y,z,corr; };
struct Records {
    std::map<std::string,unsigned> ids;
    std::vector<Span> spans;
    std::vector<std::pair<uint64_t,uint64_t>> intervals;
    std::mutex lock;
    std::map<std::string,std::pair<unsigned long long,unsigned long long>> time;
    size_t dropped=0;
};
static Records* events;
static void CUPTIAPI allocate(uint8_t** p,size_t* n,size_t* max) {
    *n=32<<20; *p=(uint8_t*)malloc(*n); *max=0;
}
static void CUPTIAPI complete(CUcontext ctx,uint32_t stream,uint8_t* buf,size_t,size_t n) {
    std::lock_guard<std::mutex> g(events->lock);
    CUpti_Activity* record=nullptr;
    while (cuptiActivityGetNextRecord(buf,n,&record)==CUPTI_SUCCESS) {
        if (record->kind!=CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL) continue;
        auto k=(CUpti_ActivityKernel13*)record;
        events->intervals.emplace_back(k->start,k->end);
        unsigned id=events->ids.try_emplace(k->name,events->ids.size()).first->second;
        events->spans.push_back({k->start,k->end,k->streamId,id,unsigned(k->gridX),unsigned(k->gridY),unsigned(k->gridZ),k->correlationId});
        auto& t=events->time[k->name];
        ++t.first; t.second+=k->end-k->start;
    }
    size_t dropped=0;
    cuptiActivityGetNumDroppedRecords(ctx,stream,&dropped);
    events->dropped+=dropped;
    free(buf);
}
static void finish() {
    cuptiActivityFlushAll(CUPTI_ACTIVITY_FLAG_FLUSH_FORCED);
    std::lock_guard<std::mutex> g(events->lock);
    FILE* f=fopen(getenv("STARFIRE_PROFILE"),"w");
    if(!f) return;
    fprintf(f,"# dropped %zu\n",events->dropped);
    for (const auto& [key,t]:events->time) fprintf(f,"%llu %llu %s\n",t.first,t.second,key.c_str());
    fclose(f);
    auto base=std::string(getenv("STARFIRE_PROFILE"));
    if(auto b=fopen((base+".names").c_str(),"w")) {
        for(const auto& [key,id]:events->ids) fprintf(b,"%u %s\n",id,key.c_str());
        fclose(b);
    }
    if(auto b=fopen((base+".trace").c_str(),"w")) {
        for(auto k:events->spans) fprintf(b,"%llu %llu %u %u %u %u %u %u\n",
            (unsigned long long)k.start,(unsigned long long)k.end,k.stream,k.id,k.x,k.y,k.z,k.corr);
        fclose(b);
    }
    auto& v=events->intervals; std::sort(v.begin(),v.end()); uint64_t end=0,busy=0; for(auto [s,e]:v){ if(e>std::max(s,end)) busy+=e-std::max(s,end); end=std::max(end,e); }
    auto path=std::string(getenv("STARFIRE_PROFILE"))+".busy"; if(auto b=fopen(path.c_str(),"w")){fprintf(b,"%llu\n",(unsigned long long)busy);fclose(b);}
}
extern "C" int InitializeInjection() {
    events=new Records;
    if(cuptiActivityRegisterCallbacks(allocate,complete)!=CUPTI_SUCCESS ||
       cuptiActivityEnable(CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL)!=CUPTI_SUCCESS) return 0;
    atexit(finish);
    return 1;
}

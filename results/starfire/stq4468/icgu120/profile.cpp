#include <vector>
#include <cstring>
struct Stamp { unsigned long long a,b; int x; };
#include <cupti.h>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <mutex>
#include <string>
#include <utility>
struct Records {
    std::vector<Stamp> stamps;
    std::mutex lock;
    std::map<std::string,std::pair<unsigned long long,unsigned long long>> time;
    size_t dropped=0;
};
static Records* events;
static void CUPTIAPI allocate(uint8_t** p,size_t* n,size_t* max) {
    *n=8<<20; *p=(uint8_t*)malloc(*n); *max=0;
}
static void CUPTIAPI complete(CUcontext ctx,uint32_t stream,uint8_t* buf,size_t,size_t n) {
    std::lock_guard<std::mutex> g(events->lock);
    CUpti_Activity* record=nullptr;
    while (cuptiActivityGetNextRecord(buf,n,&record)==CUPTI_SUCCESS) {
        if (record->kind!=CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL) continue;
        auto k=(CUpti_ActivityKernel13*)record;
        int x=strstr(k->name,"exl3_pair_bands_v8_dev_kernel")? k->gridX : strstr(k->name,"exl3_mid_v8_dev_kernel")? -1 : strstr(k->name,"exl3_out_v8_dev_kernel")? -2 : 0;
        if(x)events->stamps.push_back({k->start,k->end,x});
        auto& t=events->time[std::string(k->name)+"_x"+std::to_string(k->gridX)];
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
    for (auto s:events->stamps) fprintf(f,"T %llu %llu %d\n",s.a,s.b,s.x);
    fclose(f);
}
extern "C" int InitializeInjection() {
    events=new Records;
    if(cuptiActivityRegisterCallbacks(allocate,complete)!=CUPTI_SUCCESS ||
       cuptiActivityEnable(CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL)!=CUPTI_SUCCESS) return 0;
    atexit(finish);
    return 1;
}

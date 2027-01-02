#include <algorithm>
#pragma once
#include <cuda_runtime.h>
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <dlfcn.h>
#include <cstring>
namespace spine {
inline uintptr_t io[8]{};
inline bool on(){return io[0]!=0;}
inline float* buf(int i){return reinterpret_cast<float*>(io[i]);}
inline bool adaptive=false,profile=false;
inline cudaEvent_t ev[3]{};
inline void timing(int i,cudaStream_t s){
 if(!profile)return;
 if(!ev[0])for(auto& e:ev)cudaEventCreate(&e);
 if(i<2)cudaEventRecord(ev[i],s);
 else {
  float prep=0,graph=0;
  cudaEventElapsedTime(&prep,ev[0],ev[1]);
  cudaEventElapsedTime(&graph,ev[1],ev[2]);
  std::fprintf(stderr,"SF27 timing %.5f %.5f\n",prep,graph);
 }
}
inline int committed=-1;
inline int stride=0;
constexpr int cap=263168, width=2048, rows=8, state=128*128*32;
inline void ck(cudaError_t rc){
 if(rc!=cudaSuccess){std::fprintf(stderr,"DSpine CUDA %s\n",cudaGetErrorString(rc));std::abort();}
}
// Only a separate rollback run sets SF26_FORCE. Never used for timing.
inline bool first=false;
inline int expected=-1;
inline FILE* forced=nullptr;
inline void before_accept(int n,int total){
 if(!forced || expected<0)return;
 std::fprintf(stderr,"SF26 rollback expected=%d kept=%d width=%d\n",expected,n-1,total);
 if(total!=8 || n!=expected+1) std::abort();
 expected=-1;
}
inline void test_proposal(int32_t* tokens,int anchor){
 if(!first)return;
 first=false;
 if(!forced)return;
 int id;
 if(std::fscanf(forced,"%d%d",&expected,&id)!=2 || anchor!=id || expected<0 || expected>7)std::abort();
 for(int j=0;j<7;++j)
   if(std::fscanf(forced,"%d",tokens+j)!=1 || tokens[j]<0 || tokens[j]>=248320)std::abort();
 if(expected<7) tokens[expected]=(tokens[expected]+1)%248320;
}
inline void init(){
 profile=std::getenv("TRACE")!=nullptr;
 adaptive=std::getenv("ADAPT")!=nullptr;
 if(const char* test=std::getenv("SF26_FORCE")){
    forced=std::fopen(test,"r");if(!forced)std::abort();
 }
 if(!std::getenv("SF26"))std::abort();
 void* lib=dlopen(std::getenv("SF26_PYLIB"),RTLD_NOW|RTLD_GLOBAL);
 if(!lib){std::fprintf(stderr,"%s\n",dlerror());std::abort();}
 auto boot=(void(*)())dlsym(lib,"Py_Initialize");
 auto run=(int(*)(const char*,void*))dlsym(lib,"PyRun_SimpleStringFlags");
 if(!boot||!run)std::abort();
 boot();
 char code[512];
 std::snprintf(code,sizeof code,"import sys,os;sys.executable=os.environ['PY'];sys.path.insert(0,os.getcwd());import graph26; graph26.bind(%llu)",(unsigned long long)(uintptr_t)io);
 if(run(code,nullptr)||!on())std::abort();
 for(auto addr:io)if(!addr)std::abort();
}
inline void copy(float* d,const float* s,size_t n,cudaStream_t stream){
 ck(cudaMemcpyAsync(d,s,n*sizeof(float),cudaMemcpyDeviceToDevice,stream));
}
inline int plane(int l){
 switch(l){case 20:return 0;case 24:return 1;case 28:return 2;case 32:return 3;case 36:return 4;case 34:return 5;case 38:return 6;case 39:return 7;default:return -1;}
}
constexpr int pitch=12, maxsel=4128;
inline int selwidth=0,ps=0,last=0;
using Kernel=void(*)(const unsigned char*,const unsigned char*,const unsigned char*,const unsigned char*,const int*,const int*,int,int,int,void*,int*,cudaStream_t);
inline Kernel reader=nullptr;
inline float* hidden(int l,int pos){return buf(1)+(plane(l)*pitch+pos)*width;}
inline void ring(int dst,int n,const float* src,int count,cudaStream_t s){
 int end=dst+n;
 int len=std::min(n,4),start=(end-len)%4;
 int firstn=std::min(4-start,len);
 auto move=[&](int off,int at,int size){
   ck(cudaMemcpy2DAsync(buf(1)+off*width,pitch*width*4,src+at*width,pitch*width*4,size*width*4,count,cudaMemcpyDeviceToDevice,s));
 };
 move(start,n-len,firstn);
 if(firstn<len)move(0,n-len+firstn,len-firstn);
}
inline void prompt(int l,const float* x,int n,int p,cudaStream_t s){
 if(!on()||plane(l)<0)return;
 if(p<0||n<1||p+n>cap)std::abort();
 if(l==20){
   if(p==0){committed=0;first=true;}
   if(committed!=p){std::fprintf(stderr,"SF27 noncontiguous prompt %d vs %d\n",committed,p);std::abort();}
   committed=p+n;
 }
 if(l!=34&&l!=38)return;
 for(int j=std::max(0,n-3);j<n;++j)copy(hidden(l,(p+j)%4),x+j*width,width,s);
}
inline void stage(int l,const float* x,int n,cudaStream_t s){
 if(!on()||plane(l)<0)return;
 if(n>rows)std::abort();
 copy(hidden(l,4),x,n*width,s);
}
inline void selection(int l,int n,int w,int page,const int* ids,cudaStream_t s){
 if(!on()||l<23)return;
 if(n>8||w>maxsel||w<2048)std::abort();
 selwidth=w;ps=page;
 ck(cudaMemcpy2DAsync((int*)io[6]+(l-23)/4*8*maxsel,maxsel*4,ids,w*4,w*4,n,cudaMemcpyDeviceToDevice,s));
}
inline void accept(int p,int n,cudaStream_t s){
 if(n<1||n>rows||p!=committed||p+n>cap){
   std::fprintf(stderr,"DSpine invalid prefix p=%d n=%d cursor=%d\n",p,n,committed);std::abort();}
 ring(p,n,buf(1)+4*width,8,s);
 last=n-1;committed+=n;
}
template<class Session> inline void launch(int token,int pos,Session* st,cudaStream_t s){
 if(pos!=committed||!stride||pos>=cap||pos<3||!ps||!selwidth)std::abort();
 if(!reader) {
  auto lib=dlopen("/tmp/sf27-celes/read.so",RTLD_NOW|RTLD_LOCAL);
  if(!lib){std::fprintf(stderr,"%s\n",dlerror());std::abort();}
  reader=(Kernel)dlsym(lib,"gather27");if(!reader)std::abort();
 }
 for(int j=0;j<5;j++){
   auto& a=st->qsa_states[5+j];
   if(!a.kv_fp4||!a.kv_rot||!a.k_q4||!a.v_q4||!a.page_table)std::abort();
   reader(a.k_q4,a.v_q4,a.host.k_q4,a.host.v_q4,a.page_table,(int*)io[6]+(j*8+last)*maxsel,ps,pos,selwidth,(uint16_t*)io[2]+j*2048*512,(int*)io[7],s);
 }
 ck(cudaGetLastError());
 auto gdn=st->gdn_state;

 copy(buf(3),gdn+26*stride,state,s);
 copy(buf(3)+state,gdn+29*stride,state,s);
 int64_t meta[2]={token,pos};
 ck(cudaMemcpyAsync((void*)io[4],meta,sizeof(meta),cudaMemcpyHostToDevice,s));
 timing(1,s);
 ck(cudaGraphLaunch((cudaGraphExec_t)io[0],s));
 if(profile)ck(cudaEventRecord(ev[2],s));
}
}


#pragma once
#include <cuda_runtime.h>
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <dlfcn.h>
#include <cstring>
namespace spine {
inline uintptr_t io[6]{};
inline bool on(){return io[0]!=0;}
inline float* buf(int i){return reinterpret_cast<float*>(io[i]);}
inline int committed=-1;
inline int stride=0;
constexpr int cap=2048, width=2048, rows=8, state=128*128*32;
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
inline float* hidden(int l,int pos){return buf(1)+(plane(l)*(cap+rows)+pos)*width;}
inline float* kv(int l,int v,int pos){return buf(2)+(((l-23)/4+5*v)*(cap+rows)+pos)*512;}
inline void prompt(int l,const float* x,int n,int p,cudaStream_t s){
 if(!on()||plane(l)<0)return;
 if(p!=0||n<3||n>=cap)std::abort();
 copy(hidden(l,p),x,n*width,s);
 if(l==20){committed=n;first=true;}
}
inline void stage(int l,const float* x,int n,cudaStream_t s){
 if(!on()||plane(l)<0)return;
 if(n>rows)std::abort();
 copy(hidden(l,cap),x,n*width,s);
}
inline void accept(int p,int n,cudaStream_t s){
 if(n<1||n>rows||p!=committed||p+n>cap){
   std::fprintf(stderr,"DSpine invalid prefix p=%d n=%d cursor=%d\n",p,n,committed);std::abort();}
 for(int i=1;i<=2;i++){
   size_t w=i==1?width:512;
   size_t pitch=(cap+rows)*w*sizeof(float);
   ck(cudaMemcpy2DAsync(buf(i)+p*w,pitch,buf(i)+cap*w,pitch,n*w*sizeof(float),i==1?8:10,cudaMemcpyDeviceToDevice,s));
 }
 committed+=n;
}
inline void launch(int token,int pos,const float* gdn,cudaStream_t s){
 if(pos!=committed||!stride||pos>=cap){std::fprintf(stderr,"DSpine launch pos %d committed %d stride %d\n",pos,committed,stride);std::abort();}
 copy(buf(3),gdn+26*stride,state,s);
 copy(buf(3)+state,gdn+29*stride,state,s);
 int64_t meta[2]={token,pos};
 ck(cudaMemcpyAsync((void*)io[4],meta,sizeof(meta),cudaMemcpyHostToDevice,s));
 ck(cudaGraphLaunch((cudaGraphExec_t)io[0],s));
}
}


#include "ff66.hpp"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <random>
#include <vector>
using namespace basalt::core;
int main() {
    std::mt19937 rng(66);
    auto rate=[&](){return (rng()%1001)*.001f;};
    constexpr auto table=DraftCumTable::Dflash2;
    for(int k=0;k<100000;++k) {
        float p[7];
        for(float& v:p) v=rate();
        const int n=rng()%8, cap=1+rng()%8;
        const float th=rate();
        int ref=1,orig=1;
        while(ref<cap && ref<=n && draft_keep(table,p,ref-1,.7f*th)) ++ref;
        while(orig<cap && orig<=n && draft_keep(table,p,orig-1,th)) ++orig;
        const int t=df16_window(p,n,cap,th);
        assert(t==ref && t>=orig && t<=cap && t<=n+1);
    }
    Df16Budget b;
    float p[7]={1,1,1,1,1,1,1};
    assert(!b.add(0,9,p) && !b.add(16,1,p));
    for(int i=0;i<16;++i) assert(b.add(i, i==0?8:1,p));
    p[0]=.50f;
    assert(b.add(1,2,p) && b.trim(1) && b.width[0]==8 && b.width[1]==1);
    assert(!b.trim(8));
    for(float bad:{-1.f,2.f,float(NAN)}) {p[0]=bad;assert(!b.add(0,2,p));}
    for(int k=0;k<25000;++k){
        std::vector<float> marginal;
        int initial[16];
        for(int i=0;i<16;++i) {
            initial[i]=1+rng()%8;
            for(float& v:p) v=rate();
            assert(b.add(i,initial[i],p));
            float c=1;
            for(int j=1;j<initial[i];++j) {
                c*=draft_cum_acc(table,p[j-1]);
                marginal.push_back(c);
            }
        }
        std::sort(marginal.begin(),marginal.end());
        int drop=rng()%(1+marginal.size());
        assert(b.trim(drop));
        std::vector<float> kept;
        for(int i=0;i<16;++i){
            assert(b.width[i]>=1 && b.width[i]<=initial[i]);
            for(int j=1;j<b.width[i];++j) kept.push_back(b.joint[i][j]);
        }
        std::sort(kept.begin(),kept.end());
        assert(kept.size()+drop==marginal.size());
        assert(std::equal(kept.begin(),kept.end(),marginal.begin()+drop));
    }
    puts("PASS 100000 window comparisons, 25000 exact allocation checks, bounds and invalid probability cases");
}

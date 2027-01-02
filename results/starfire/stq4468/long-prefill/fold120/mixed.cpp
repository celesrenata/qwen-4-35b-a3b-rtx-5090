#include "basalt/spec/draft_policy.hpp"
#include <cmath>
#include <cstdio>
int main() {
    using basalt::spec::DraftPolicy;
    const float sure[7]={.99,.99,.99,.99,.99,.99,.99};
    for(bool stable: {false,true}) {
        DraftPolicy p(8,0.03,true,0.0,stable);
        for(int i=0;i<3000000;i++) {
            int width=1+(i/400)%8;
            p.observe_cost(width,(i%2?11.:44.)+width);
            if(i%257==0) {
                double prev[9]={};
                for(int t=1;t<=8;t++) {
                    prev[t]=p.cost_ms(t);
                    if(!(prev[t]>0 && std::isfinite(prev[t]))) return 1;
                }
                for(int k=0;k<90;k++) p.observe_cost(2,0.);
                for(int t=1;t<=8;t++) if(p.cost_ms(t)!=prev[t]) return 2;
            }
        }
        for(int i=0;i<800;i++) p.observe_cost(i%8+1,25.);
        for(int t=1;t<=8;t++) if(std::abs(p.cost_ms(t)-25.)>0.1) return 3;
        if(p.window(sure,7)!=8) return 4;
        std::printf("mixed resident 3M stable=%d window=8 PASS\n",stable);
    }
}

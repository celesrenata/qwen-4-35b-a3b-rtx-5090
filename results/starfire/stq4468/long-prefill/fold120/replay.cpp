#include "basalt/spec/draft_policy.hpp"
#include <cmath>
#include <cstdio>
int run_draft_policy_test();
int run_wide_copy_test();
int main(){
 if (run_draft_policy_test() || run_wide_copy_test()) return 2;
 basalt::spec::DraftPolicy p(6);
 for(int i=1;i<=12000000;++i){
   p.observe_cost(4,i%2?23.0:27.0);
   double v=p.cost_ms(4);
   if(!std::isfinite(v)||v<10||v>45){printf("bad cost at %d: %g\n",i,v);return 1;}
 }
 printf("12M stable %.8f\n",p.cost_ms(4));
}

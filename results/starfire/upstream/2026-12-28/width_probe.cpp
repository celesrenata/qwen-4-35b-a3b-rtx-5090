#include "basalt/models/qwen4exp/kernels/qsa.hpp"
#include <iostream>
#include <algorithm>
int main(){
  using namespace basalt::kernels;
  auto s=qsa_real_shapes();
  std::cout<<"budget,visible,local_width,complete_plus_tail,extra\n";
  for(int budget:{2048,4096}){
    s.idx_top_k=budget;
    if(s.idx_block!=4) return 1;
    for(int n=0;n<=1048576;n++){
      auto actual=qsa_selection_width(n,s);
      int ref=4*std::min(n/4,budget/4)+n%4;
      if(actual<ref||actual>ref+3) return 2;
      if((n>=budget-1&&n<=budget+8)||n==262144||n==1048576)
        std::cout<<budget<<','<<n<<','<<actual<<','<<ref<<','<<actual-ref<<'\n';
    }
  }
}

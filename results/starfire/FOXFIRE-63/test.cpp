#include "basalt/models/qwen4exp/kernels/kv_stream.hpp"
#include <cassert>
#include <iostream>
using namespace basalt::kernels;
int main(){
 auto q=qsa_real_shapes(); q.idx_top_k*=2;
 auto w=qsa_selection_width(kTopkMaxCells,q);
 assert(w==4099 && q.page_size==4);
 for(int h:{20480,24576}){
  assert(kv_small_fp8_window(12,4,h,false,true));
  assert(kv_small_fp8_window(12,0,h,false,true));
  assert(!kv_small_fp8_window(12,8,h,false,true));
  assert(!kv_small_fp8_window(12,4,h,true,true));
  assert(!kv_small_fp8_window(16,4,h,false,true));
  assert(!kv_small_fp8_window(12,4,h,false,false));
  assert(kv_stream_refusal(h/4,4,w,4).empty());
  assert(!kv_stream_refusal(h/4,8,w,4).empty());
 }
 for(int rows:{1,4,8})std::cout<<rows<<" rows require "<<4*kv_stream_window_slots(rows,w,4)<<" cells\n";
}

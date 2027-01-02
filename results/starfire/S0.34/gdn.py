from pathlib import Path
base=Path('/tmp/sf33-celes/frozen/engine')
out=Path('/tmp/sf33-celes/engine')
def edit(f,*pairs):
 s=(base/f).read_text()
 for a,b in pairs:
  assert s.count(a)==1,(a,s.count(a))
  s=s.replace(a,b)
 if (out/f).read_text()!=s:(out/f).write_text(s)
edit('include/basalt/kernels/gdn_window.hpp',('size_t off_hv, const float* gates);','size_t off_hv, const float* gates, bool chain_only=false);'))
edit('tests/kernels/gdn_seg_split_parity.cpp',('dd[1], 0, 0, gates);','dd[1], 0, 0, gates, !tree);'))
edit('src/models/qwen4exp/decode/verify/record_gdn.cpp',('                              v_.gab_);','                              v_.gab_, true);'))
edit('src/kernels/cuda/gdn_window.cu',
('template<int MAXT>\n__global__ void __launch_bounds__(S) seg_conv_kernel','template<int MAXT, bool CHAIN=false>\n__global__ void __launch_bounds__(S) seg_conv_kernel'),
('    const bool is_tree = a.tree_parent != nullptr;\n    const auto conv =', '    const bool is_tree = !CHAIN && a.tree_parent != nullptr;\n    const auto conv ='),
('template<int MAXT>\n__global__ void __launch_bounds__(S, 4) rec_split_seg_kernel','template<int MAXT, bool CHAIN=false>\n__global__ void __launch_bounds__(S, 4) rec_split_seg_kernel'),
('if (a.tree_parent != nullptr) {   // rec_block\'s factorized tree recurrence','if (!CHAIN && a.tree_parent != nullptr) {   // rec_block\'s factorized tree recurrence'),
('size_t off_hv, const float* gates) {','size_t off_hv, const float* gates, bool chain_only) {'),
('    if (max_n <= 2) launch(seg_conv_kernel<2>', '''    // Only callers guaranteeing a linear draft may opt into the chain kernel.
    if (chain_only && std::getenv("SF34_CHAIN") && max_n<=8) {
        if(max_n<=2) launch(seg_conv_kernel<2,true>, rec_split_seg_kernel<2,true>);
        else if(max_n<=4) launch(seg_conv_kernel<4,true>, rec_split_seg_kernel<4,true>);
        else launch(seg_conv_kernel<8,true>, rec_split_seg_kernel<8,true>);
    } else if (max_n <= 2) launch(seg_conv_kernel<2>'''),
('// one warp per (token, value head):','''// A full CTA handles one head. Preserve the four independent warp reductions and rank order.
__global__ void __launch_bounds__(128) head_norm34(const DecRecArgs a, int heads) {
    if(a.early_trigger) pdl_launch_dependents();
    const int t=blockIdx.x/heads, h=blockIdx.x%heads, rank=threadIdx.x/32, lane=threadIdx.x%32;
    const size_t off=(size_t)blockIdx.x*S+threadIdx.x;
    __shared__ float sq[4];
    pdl_wait();
    const float v=a.o[off];
    const float sum=sq32(v);
    if(!lane) sq[rank]=sum;
    __syncthreads();
    const float ss=sq[0]+sq[1]+sq[2]+sq[3];
    norm_q8(a,t,h,heads,rank,lane,v,ss,a.gamma[threadIdx.x],a.z[off]);
}

// one warp per (token, value head):'''),
('    launch_pdl(rec_norm_kernel, dim3(blocks)', '''    if (const char* x=std::getenv("SF34_NORM"); x && n_tok<=std::atoi(x))
        launch_pdl(head_norm34,dim3(n_tok*mapped_heads(a)),dim3(128),0,(cudaStream_t)stream,a,mapped_heads(a));
    else launch_pdl(rec_norm_kernel, dim3(blocks)'''))


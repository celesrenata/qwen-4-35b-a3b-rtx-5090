from pathlib import Path as P
s=P('ports/tests/kernels/dense_conv_norm_parity.cpp').read_text()
s='#include "basalt/kernels/window_gemm.hpp"\n'+s[s.index('#include'):]
s=s.replace('basalt::kernels::rms_norm_rows(dr0 + (size_t) r0 * Hc, dw, dxn0, Tn, Hc, 1e-6f, S);','basalt::kernels::wgemm::norm_pack(dr0 + (size_t) r0 * Hc, dw, 1e-6f, Hc, Tn, do0, dxn0, S);').replace('basalt::kernels::rms_norm_rows(dr, dw, dxn, Tc, Hc, 1e-6f, S);','basalt::kernels::wgemm::norm_pack(dr, dw, 1e-6f, Hc, Tc, do16, dxn, S);')
s='\n'.join(l for l in s.splitlines() if 'basalt::kernels::to_bf16(' not in l and 'bitwise vs' not in l.replace('{   //','//X'))+'\n'
s=s.replace('        int bad =','    {\n        int bad =').replace('dyn_conv2_add+rms+bf16','dyn_conv2_add+wg_norm_pack').replace('{8, 320}', '{8, 32, 128, 320}').replace('for (int pass = 0; pass < 2; ++pass) {','for (int block=0;block<5;++block) for (int pass : {0,1,1,0}) {')
assert s.count('wgemm::norm_pack')==2 and s.count('{')==s.count('}')
P('engine/tests/kernels/actual_draft_parity.cpp').write_text(s)
with P('engine/CMakeLists.txt').open('a') as f:f.write('\nadd_executable(actual_draft_parity tests/kernels/actual_draft_parity.cpp)\ntarget_link_libraries(actual_draft_parity PRIVATE window_gemm kernels core CUDA::cudart)\n')

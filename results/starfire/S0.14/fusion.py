import json,re
from pathlib import Path
parts=json.load(open("fusion.json"))
def change(name,old,new):
 p=Path('ports')/name
 s=p.read_text()
 assert s.count(old)==1,(name,old)
 p.write_text(s.replace(old,new))
def before(name,needle,content):change(name,needle,content+'\n\n'+needle)
before('include/basalt/kernels/dense_ops.hpp','void dyn_conv2_add(',parts['header'])
before('src/kernels/cuda/dense_ops.cu','// Mode 0: out = the convolution',parts['kernel'])
before('src/kernels/cuda/dense_ops.cu','void dyn_conv2_add(',parts['entry'])
Path("ports/tests/kernels/dense_conv_norm_parity.cpp").write_text(parts["test"]+'\n')
before('CMakeLists.txt','add_executable(dense_ops_parity','''add_executable(dense_conv_norm_parity tests/kernels/dense_conv_norm_parity.cpp)
target_link_libraries(dense_conv_norm_parity PRIVATE kernels ${_gpu_runtime_target})
basalt_gpu_test(NAME dense_conv_norm_parity COMMAND dense_conv_norm_parity)''')
df='src/models/qwen4exp/decode/dflash2.cpp'
before(df,'#include "basalt/models/qwen4exp/decode/dflash2.hpp"','#include "basalt/core/diag.hpp"')
for n in ['B','RB']:
 a=f'kernels::dyn_conv2_add(tmp_, dyn_ + 2 * groups, 4LL * groups, D.base_a + 2 * N, x_, {n}, N, c_.conv_group, s, &segs);'
 z=f'wg::norm_pack(x_, D.post_norm, c_.eps, N, {n}, act_, xn_, s);'
 old=a+('\n        // the MLP, likewise' if n=='B' else '')+'\n        '+z
 change(df,old,f'''if (basalt::core::exp_flag("sf_fuse", 0) == 1) {{
            kernels::dyn_conv2_add_norm_pack(tmp_, dyn_ + 2 * groups, 4LL * groups, D.base_a + 2 * N, x_,
                                              D.post_norm, c_.eps, act_, xn_, {n}, N, c_.conv_group, 0, s, &segs);
        }} else {{
            {a}
            {z}
        }}''')
rt='src/models/qwen4exp/prefill/routing.cpp'
before(rt,'#include "experts.hpp"','#include "basalt/core/diag.hpp"')
change(rt,'&& needs_route_guess(m.host_res, l + 1, g.n_expert)', '&&\n        (core::exp_flag("sf_route", 0) != 1 || !m.host_res || needs_route_guess(m.host_res, l + 1, g.n_expert))')

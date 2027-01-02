import re
def sector(s,name):
    stride,blocks=re.search(r'sector(\d+)b(\d+)',name).groups()
    s=s.replace('__launch_bounds__(128,10) stq_moe_in_kernel_plan',f'__launch_bounds__(128,{blocks}) stq_moe_in_kernel_plan')
    i=s.index('    if (warp < cnt)',s.index('void in_stage('))
    s=s[:i]+f'''    constexpr int pitch={stride};
    __shared__ uint2 transpose[Reuse==2 ? 16 : 1][pitch];
'''+s[i:]
    a='reinterpret_cast<uint2*>(hi)[(tile * T_TILE + lt0 + warp) * 4 + slot] = pair;'
    assert a in s
    s=s.replace(a,'''if constexpr (Reuse==2)
                transpose[m*8+kt_loc_w][(t*Warps+warp)*4+slot] = pair;
            else '''+a)
    a=s.index('\n}',s.index('        scale_store(vu, 1);'))
    s=s[:a]+'''
    if constexpr (Reuse==2) {
        static_assert(Warps==4 && T_TILE==64);
        __syncthreads();
        // Each warp now writes the eight rows of a K fragment in one contiguous span.
#pragma unroll
        for (int step=0;step<4;++step) {
            const int fragment=step*4+warp;
            const int m=fragment>>3, kt=fragment&7;
            const size_t tile=((size_t)tid*2+m)*128+blk*8+kt;
            if (start+lane/4<tw.n_tok)
                reinterpret_cast<uint2*>(hi)[(tile*64+start)*4+lane]=transpose[fragment][lane];
        }
    }'''+s[a:]
    if 'flip' in name:
        s=s.replace('step*4+warp','warp*4+step')
    return s

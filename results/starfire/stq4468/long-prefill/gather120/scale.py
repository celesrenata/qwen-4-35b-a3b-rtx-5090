import re
def scale(s,name):
    b=re.search(r'scale(\d+)',name)[1]
    s=s.replace('__launch_bounds__(128,10) stq_moe_in_kernel_plan',f'__launch_bounds__(128,{b}) stq_moe_in_kernel_plan')
    a=s.index('        // Expert signs')
    j=s.index('\n    }\n\n}',a)
    z='        float inverse[2][2]={};\n'+s[a:j]
    z=z.replace('const int lt0=start+t*Warps;', 'const int lt0=start+t+warp*(Reuse-1);')
    z=z.replace('if (lane == 0) {','''if constexpr(Reuse==2) {
                inverse[m][t]=live ? __uint_as_float(power - (5u << 23)) : 0.f;
            } else if (lane == 0) {''')
    if 'cache' in name.lower():z=z.replace('const uint2 words = *reinterpret_cast<const uint2*>(row);','const uint2 words = __ldcg(reinterpret_cast<const uint2*>(row));')
    if 'vec' in name:
        z=z.replace('const int tok = src_ids[tw.row0 + lt0 + warp];','const int tok = __ldg(src_ids+tw.row0+lt0+warp);')
    z+='''
        if constexpr (Reuse==2) {
            const int first=start+2*warp;
            if(lane<2 && first<tw.n_tok) {
                const int m=lane;
                const size_t tm=size_t(tid)*2+m;
                // Each 64-token scale tile includes space for odd tails.
                *reinterpret_cast<float2*>(inv+(tm*nb+blk)*64+first)=make_float2(inverse[m][0],inverse[m][1]);
            }
        }'''
    return s[:a]+z+s[j:]

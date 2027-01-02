from build import *
def change(_,name):
    base=long/'gather120/tile4Limit'
    write(root/name,expert,(base/expert).read_text())
    s=(base/cu).read_text()
    f=s.index('__device__ __forceinline__ void fold_f16_block')
    end=s.index('\n}',f)+2
    packed=s[f:s.index('    rh0[0]',f)].replace('fold_f16_block','fold_pair')
    packed+='''
    const float2 scale=make_float2(s0,s1);
    auto pair = [&](float* a, float2 v) {
        const float2 prior=make_float2(a[0],a[1]);
        float2 next;
        asm("fma.rn.f32x2 %0, %1, %2, %3;" : "=l"(__double_as_longlong_dummy) :
            "l"(__float2_as_longlong_v), "l"(__float2_as_longlong_scale), "l"(__float2_as_longlong_prior));
        a[0]=next.x; a[1]=next.y;
    };
    pair(rh0,p0a);pair(rh0+2,p0b);pair(rh1,p1a);pair(rh1+2,p1b);
}
'''.replace('__double_as_longlong_dummy','*reinterpret_cast<unsigned long long*>(&next)')
    for k in ['v','scale','prior']:
        packed=packed.replace('__float2_as_longlong_'+k,'*reinterpret_cast<const unsigned long long*>(&'+k+')')
    s=s[:end]+'\n'+packed+s[end:]
    s=s.replace('fold_f16_block(rh0[g], rh1[g], dh0[g], dh1[g], inv2.x, inv2.y);','fold_pair(rh0[g], rh1[g], dh0[g], dh1[g], inv2.x, inv2.y);')
    if name=='paired':return s
    raise ValueError(name)

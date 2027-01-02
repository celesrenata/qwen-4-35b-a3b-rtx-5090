from build import *
def change(_,name):
    base=long/'gather120/tile4Limit'
    write(root/name,expert,(base/expert).read_text())
    s=(base/cu).read_text()
    if name=='wave':
        # Sort only partial CTAs, preserving row and expert identities.
        k=s.index('        bk::launch_pdl(stq_moe_in_kernel_plan')
        return s[:k]+'''        // Run expensive residuals together before the steady full-tile wave.
        for (int i=1; i<partial; ++i) {
            const TileWork item=plan.tile[i];
            int j=i;
            while(j>0 && plan.tile[j-1].n_tok<item.n_tok) {
                plan.tile[j]=plan.tile[j-1];
                --j;
            }
            plan.tile[j]=item;
        }
'''+s[k:]
    a=s.index('            const float* inv_b = inv_m')
    b=s.index('        }\n    }',a)
    old=s[a:b]
    new=old[:old.index('#pragma')]+'''            if constexpr (Full) {
                // Share each scale between the two channel bands for its tokens.
#pragma unroll
                for(int g=0;g<4;++g) {
                    const float2 scale = __ldg(reinterpret_cast<const float2*>(inv_b+first+8*g+2*tig));
                    fold_f16_block(rh0[g],rh1[g],dh0[g],dh1[g],scale.x,scale.y);
                    fold_f16_block(rh0[g+4],rh1[g+4],dh0[g+4],dh1[g+4],scale.x,scale.y);
                }
            } else {
'''+old[old.index('#pragma'):old.index('                if constexpr (Full)')]+'                '+old.split('} else ')[-1]+'            }\n'
    s=s[:a]+new+s[b:]
    if name=='early':
        x='const float2 scale = __ldg(reinterpret_cast<const float2*>(inv_b+first+8*g+2*tig));'
        s=s.replace(x,'const float2 scale = scales[g];')
        pos=s.index('            uint32_t dh0[G_MAX]')
        s=s[:pos]+'''            float2 scales[4];
            if constexpr (Full) {
#pragma unroll
                for(int g=0;g<4;++g)
                    scales[g]=__ldg(reinterpret_cast<const float2*>(inv_m+b*T_TILE+first+8*g+2*tig));
            }
'''+s[pos:]
    return s

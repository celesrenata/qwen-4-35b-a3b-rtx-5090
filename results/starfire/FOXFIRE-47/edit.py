from pathlib import Path
p=Path('engine/src/models/qwen4exp/kernels/native_router.cu')
s=p.read_text()
a=s.index('    float selected =')
b=s.index('    selected_sum = max',a)
s=s[:a]+'''    // FOXFIRE 47, adapted from Basalt #5325. Softmax outputs are nonnegative
    // except the -FLT_MAX NaN sentinel. Preserve the original lane sum order.
    unsigned key[REG];
#pragma unroll
    for (int i=0;i<REG;i++)
        key[i] = values[i] < 0.f ? 1u : (__float_as_uint(values[i]) | 0x80000000u);
    float selected = 0.f, selected_sum = 0.f;
    int mine = 0;
#pragma unroll
    for (int rank=0;rank<KT;rank++) {
        unsigned local=0;
#pragma unroll
        for(int i=0;i<REG;i++) local=max(local,key[i]);
        const unsigned top=__reduce_max_sync(0xffffffffu,local);
        unsigned matches=0;
#pragma unroll
        for(int i=0;i<REG;i++) matches |= key[i]==local ? (1u<<i) : 0u;
        const int id=lane+32*(__ffs(matches)-1);
        const int expert=__reduce_min_sync(0xffffffffu, local==top ? id : 0x7fffffff);
        const float best=top==1u ? -FLT_MAX : __uint_as_float(top & 0x7fffffffu);
#pragma unroll
        for(int i=0;i<REG;i++) if (expert==lane+32*i) key[i]=0u;
        if ((expert&31)==lane) { ids[rank]=expert; selected_sum+=best; }
        if (rank==lane) { selected=best; mine=expert; }
    }
'''+s[b:]
p.write_text(s)

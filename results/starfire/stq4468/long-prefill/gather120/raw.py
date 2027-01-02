from sector import sector
def raw(s,name):
    s=sector(s,name)
    i=s.index('            const unsigned peer =',s.index('void in_stage('))
    j=s.index('            if (lane == 0)',i)
    z=s[i:j]
    z=z[:z.index('            if constexpr (Reuse==2)')]+'            '+z.split('            else ')[1]
    return s[:i]+'''            if constexpr (Reuse==2) {
                const unsigned base=((t*Warps+warp)*4+(q&1)*2)*2+(q>>1);
                unsigned* row=reinterpret_cast<unsigned*>(transpose[m*8+kt_loc_w]);
                row[base]=lower;
                row[base+2]=upper;
            } else {
'''+z+'''            }
'''+s[j:]

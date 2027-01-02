"""Exercise the simulation's integer rounding on the host without constructing a cache."""
from pathlib import Path
import tempfile,subprocess
kernel=Path('narrow.cuh').read_text().split('__device__ __forceinline__ ')[1]
test="""
#include <cstdio>
#include <bit>
unsigned __float_as_uint(float x){return std::bit_cast<unsigned>(x);}
float __uint_as_float(unsigned x){return std::bit_cast<float>(x);}
"""+kernel+"""
unsigned bf(unsigned u){return (u+32767+((u>>16)&1))>>16;}
int main(){
    unsigned long long total=0, overflow=0;
    for(unsigned sign: {0u,0x80000000u})
    for(unsigned e: {0u,103u,104u,118u,119u,127u,133u,134u,254u,255u})
    for(unsigned frac=0;frac<(1u<<23);frac++){
        unsigned x=sign|(e<<23)|frac;
        unsigned y=__float_as_uint(narrow_sim(__uint_as_float(x)));
        if(e==255){ if(x!=y)return 1; }
        else{
            if(bf(x)!=bf(y))return 2;
            unsigned z=(y>>23)&255;
            unsigned mask=z>=119 && z<=133?15:z>=104 && z<=118?255:65535;
            if(y&mask)return 3;
            if(z==255)overflow++;
        }
        total++;
    }
    printf("%llu patterns across range boundaries. No BF16 changes. %llu finite extremes rounded to infinity.\\n",total,overflow);
}
"""
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/'check'
    subprocess.run(['g++','-O3','-std=c++20','-include','initializer_list','-x','c++','-','-o',exe],input=test.encode(),check=True)
    subprocess.run([exe],check=True)

#pragma once
#include <cuda_runtime.h>
// Simulation of a variable exponent prefix. Sign + three-bit tag + 20 fraction
// bits for -4..2. Tag 0 extends by four bits for -16..-5 and 3..5.
// The last escape uses eight exponent bits and eight fraction bits.
__device__ __forceinline__ float refine_sim(float x) {
    const unsigned u=__float_as_uint(x), mag=u&0x7fffffffu, e=mag>>23;
    if (e==255) return x;
    const unsigned shift=e>=123 && e<=129 ? 3 : e>=111 && e<=132 ? 7 : 15;
    const unsigned step=1u<<shift;
    const unsigned h=(mag+32767+((mag>>16)&1))>>16;
    unsigned r=(mag+step/2-1+((mag>>shift)&1))&~(step-1);
    // Stay in the original BF16 bin, even on a newly created tie.
    const unsigned got=(r+32767+((r>>16)&1))>>16;
    if (got!=h) r=got<h?r+step:r-step;
    return __uint_as_float((u&0x80000000u)|r);
}

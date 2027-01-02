#pragma once
#include <cuda_runtime.h>
// Logical 24-bit trial only. Normal range uses 1+4+19. Tag zero
// takes four more exponent bits for -23..-9, with a final escape
// for full exponents (1+4+4+8+7). Always keep the BF16 bin.
__device__ __forceinline__ float narrow_sim(float x) {
    const unsigned u=__float_as_uint(x), mag=u&0x7fffffffu, e=mag>>23;
    if (e==255) return x;
    const unsigned shift=e>=119 && e<=133 ? 4 : e>=104 && e<=118 ? 8 : 16;
    const unsigned step=1u<<shift;
    const unsigned h=(mag+32767+((mag>>16)&1))>>16;
    unsigned r=(mag+step/2)&~(step-1);
    // Do not let the rounded fraction carry into a different encoding
    // branch. The secondary range can carry into the main range.
    if(e==133 && r==(134u<<23)) r-=step;
    if(shift==16) r=h<<16;
    const unsigned got=(r+32767+((r>>16)&1))>>16;
    if (got!=h) r=got<h?r+step:r-step;
    return __uint_as_float((u&0x80000000u)|r);
}

#pragma once
#include <cuda_runtime.h>
// Physical layout: 8 consecutive keys' components in 7 words, little endian.
// The API stride stays in logical FP32 elements, including grouped arenas.
namespace pool28 {
__device__ __forceinline__ unsigned encode(float x) {
    const unsigned u = __float_as_uint(x);
    const unsigned e = (u >> 23) & 255;
    const unsigned sign = (u >> 31) << 23;
    // Exponents -8..6 preserve all 23 fraction bits. The low range
    // -23..-9 has 19. A sticky bit preserves BF16 round-to-nearest ties.
    if (e >= 119 && e <= 133)
        return ((e - 118) << 24) | sign | (u & 0x7fffff);
    if (e >= 104 && e <= 118)
        return sign | ((e-103) << 19) | ((u >> 4) & 0x7ffff) | unsigned((u & 15) != 0);
    // Escaped exponent, including signed zero and nonfinite values.
    return sign | (e << 11) | ((u >> 12) & 2047) | unsigned((u & 4095) != 0);
}
__device__ __forceinline__ float decode(unsigned v) {
    const unsigned sign = (v & 0x800000) << 8;
    const unsigned hi = (v >> 24) & 15, lo = (v >> 19) & 15;
    const unsigned mag = hi ? ((hi + 118) << 23) | (v & 0x7fffff)
                       : lo ? ((lo + 103) << 23) | ((v & 0x7ffff) << 4)
                            : (v & 0x7ffff) << 12;
    return __uint_as_float(sign | mag);
}
// All 32 lanes of a participating warp execute this routine. Each group of
// eight has seven independent word owners. No RMW or cross-warp handoff.
__device__ __forceinline__ void store(float* base, size_t offset, int d, float x) {
    unsigned code = encode(x), i = d & 7;
    unsigned next = __shfl_down_sync(0xffffffffu, code, 1, 8);
    if (i < 7)
        reinterpret_cast<unsigned*>(base)[(offset + d) / 8 * 7 + i] =
            (code >> (4*i)) | (next << (28 - 4*i));
}
__device__ __forceinline__ float4 read(const float* base, size_t offset, int group) {
    const unsigned* p = reinterpret_cast<const unsigned*>(base) + offset/8*7 + group*7/2;
    unsigned s = (group & 1) * 16;
    unsigned a = p[0], b = p[1], c = p[2], d = p[3];
    if (s) return make_float4(decode(__funnelshift_r(a,b,16)), decode(__funnelshift_r(b,c,12)),
                              decode(__funnelshift_r(c,d,8)), decode(d >> 4));
    return make_float4(decode(a), decode(__funnelshift_r(a,b,28)),
                       decode(__funnelshift_r(b,c,24)), decode(__funnelshift_r(c,d,20)));
}
__device__ __forceinline__ float one(const float* base, size_t offset, int i) {
    float4 v = read(base,offset,i/4);
    return (i&2) ? ((i&1) ? v.w : v.z) : ((i&1) ? v.y : v.x);
}
}

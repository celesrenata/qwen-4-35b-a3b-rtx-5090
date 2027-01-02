#pragma once
#include <cuda_runtime.h>
// Simulation only. Preserve nonfinite payloads. Finite BF16 overflow rounds
// to the infinity word as the integer anchor. Negative residuals can bring
// it back into the finite range. Do not perform arithmetic on the float.
__device__ __forceinline__ float split24_sim(float x) {
    const unsigned u = __float_as_uint(x);
    if ((u & 0x7f800000u) == 0x7f800000u) return x;
    const long long h = (static_cast<long long>(u) + 32767 + ((u >> 16) & 1)) >> 16;
    const long long d = static_cast<long long>(u) - (h << 16);
    const long long m = ((d < 0 ? -d : d) + 129) / 258;
    const long long result = (h << 16) + (d < 0 ? -258 : 258) * m;
    // A zero residual on a finite value in the overflow cell represents
    // the signed infinity anchor, exactly as the CPU integer reference does.
    if ((h & 0x7fff) == 0x7f80 && m == 0) return __uint_as_float(unsigned(h << 16));
    return __uint_as_float(unsigned(result));
}

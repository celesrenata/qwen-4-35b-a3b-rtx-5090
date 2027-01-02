// Host-only oracle for the unscaled pooled key codec in qsa_fp8.cuh.
#include <initializer_list>
#include <cuda_fp8.h>
#include <cassert>
#include <cmath>
#include <cstdio>

float positive(int code) {
    int exp = code >> 3;
    int fraction = code & 7;
    return exp ? std::ldexp(8 + fraction, exp - 10) : std::ldexp(fraction, -9);
}

int main() {
    for (int sign : {0, 128}) {
        auto check = [sign](float x, int expected) {
            float value = sign ? -x : x;
            assert(__nv_cvt_float_to_fp8(value, __NV_SATFINITE, __NV_E4M3) == (sign | expected));
        };
        for (int i = 0; i <= 126; ++i) {
            float x = positive(i);
            check(x, i);
            float y = __half2float(__half(__nv_cvt_fp8_to_halfraw(sign | i, __NV_E4M3)));
            assert(std::abs(y) == x && std::signbit(y) == bool(sign));
            if (i == 126) continue;
            float mid = (x + positive(i + 1)) / 2;
            check(std::nextafter(mid, x), i);
            check(mid, i + (i & 1));
            check(std::nextafter(mid, positive(i + 1)), i + 1);
        }
        check(449, 126);
        check(1e30f, 126);
    }
    puts("PASS 254 finite codes, 252 signed midpoints and their neighbors, signed saturation");
}

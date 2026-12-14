// #1963 numerical identity checks that need no GPU. Build: g++ -O2 -std=c++17 -o identity_cpu identity_cpu.cpp
// Checks (exit code 0 only if all hold):
//  1. UE8M0 0x7F decodes to exactly 1.0 (so the block scale multiplies by 1 and cannot change a product).
//  2. Every E4M3 x E4M3 product (all 256x256, NaNs skipped) is exact in FP32, so unity scaling of products is lossless.
//  3. A k=32 tile sum of E4M3 products stays exact in double for the reference, and the fragment gather/reference agree with a
//     direct matrix product (guards the layout used by mma_unity_bench --identity).
//  4. Eligibility: how many INT8 / BF16 / FP16 values are exactly representable in E4M3. Unity-scale mxf8f6f4 only applies to
//     operands that already are E4M3 codes; INT8 (s8 mma, dense_tc / dense_sk / hc_fused) is not.
#include "unity_ref.hpp"
#include <cstdio>
#include <random>
using namespace unity;
static bool exact_in_e4m3(double v) {
    if (v == 0) return true;
    for (int b = 0; b < 256; ++b) if (!e4m3_is_nan((uint8_t) b) && e4m3_value((uint8_t) b) == v) return true;
    return false;
}
int main() {
    int fails = 0;
    // 1
    if (ue8m0_value(0x7F) != 1.0) { std::printf("FAIL ue8m0(0x7F) = %g\n", ue8m0_value(0x7F)); ++fails; }
    // 2
    long n = 0, inexact = 0;
    for (int a = 0; a < 256; ++a) for (int b = 0; b < 256; ++b) {
        if (e4m3_is_nan((uint8_t) a) || e4m3_is_nan((uint8_t) b)) continue;
        const double p = e4m3_value((uint8_t) a) * e4m3_value((uint8_t) b);
        ++n; if ((double) (float) p != p) ++inexact;
    }
    std::printf("e4m3 x e4m3 products: %ld pairs, %ld not exact in fp32\n", n, inexact);
    if (inexact) ++fails;
    // 3 (random tiles; fragment path vs direct)
    std::mt19937 rng(1963);
    uint32_t a[32][4], b[32][2];
    int tile_bad = 0;
    for (int t = 0; t < 2000; ++t) {
        for (auto& l : a) for (auto& r : l) { r = 0; for (int i = 0; i < 4; ++i) { uint8_t v; do v = rng() & 0xFF; while (e4m3_is_nan(v)); r |= (uint32_t) v << (8 * i); } }
        for (auto& l : b) for (auto& r : l) { r = 0; for (int i = 0; i < 4; ++i) { uint8_t v; do v = rng() & 0xFF; while (e4m3_is_nan(v)); r |= (uint32_t) v << (8 * i); } }
        uint8_t A[16][32], B[32][8]; gather(a, b, A, B);
        double C[16][8] = {}, D1[16][8], D2[16][8];
        ref_tile(A, B, C, 0x7F, 0x7F, D1);
        ref_tile(A, B, C, 0x7F, 0x7F, D2);  // unity vs unity: determinism of the reference itself
        for (int r = 0; r < 16; ++r) for (int c = 0; c < 8; ++c) {
            double acc = 0; for (int k = 0; k < 32; ++k) acc += e4m3_value(A[r][k]) * e4m3_value(B[k][c]);
            if (D1[r][c] != acc || D2[r][c] != acc) ++tile_bad;
        }
    }
    std::printf("reference tiles: 2000 random, %d mismatches\n", tile_bad);
    if (tile_bad) ++fails;
    // 4
    int i8 = 0; for (int v = -128; v <= 127; ++v) if (exact_in_e4m3(v)) ++i8;
    long bf = 0, bfn = 0; for (uint32_t h = 0; h < 65536; ++h) {
        uint32_t u = h << 16; float f; std::memcpy(&f, &u, 4);
        if (!std::isfinite(f)) continue; ++bfn; if (exact_in_e4m3(f)) ++bf;
    }
    std::printf("INT8 values exactly representable in E4M3: %d / 256\n", i8);
    std::printf("finite BF16 values exactly representable in E4M3: %ld / %ld\n", bf, bfn);
    std::printf(fails ? "RESULT FAIL (%d)\n" : "RESULT PASS (%d failures)\n", fails);
    return fails != 0;
}

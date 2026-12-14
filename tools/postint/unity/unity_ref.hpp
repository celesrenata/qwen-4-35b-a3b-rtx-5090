// Host-only reference helpers for the unity-scale mxf8f6f4 identity test (#1963). No CUDA headers: builds with any C++17 compiler.
// Fragment layout is PTX ISA mma.m16n8k32 with e4m3 operands (4 A regs, 2 B regs, 4 C regs per thread, 32 threads).
#pragma once
#include <cmath>
#include <cstdint>
#include <cstring>
namespace unity {
// E4M3 (OCP FN): bias 7, no infinity, 0x7F / 0xFF are NaN, max finite 448.
inline bool e4m3_is_nan(uint8_t b) { return (b & 0x7F) == 0x7F; }
inline double e4m3_value(uint8_t b) {
    const int s = b >> 7, e = (b >> 3) & 15, m = b & 7;
    if (e4m3_is_nan(b)) return std::nan("");
    const double v = e == 0 ? std::ldexp(m / 8.0, -6) : std::ldexp(1.0 + m / 8.0, e - 7);
    return s ? -v : v;
}
// UE8M0: 2^(b-127), 0xFF is NaN.
inline double ue8m0_value(uint8_t b) { return b == 0xFF ? std::nan("") : std::ldexp(1.0, (int) b - 127); }
// Fragment element coordinates for lane `lane` (0..31), register r, byte i (0..3).
struct Rc { int row, col, k; };
inline Rc a_elem(int lane, int reg, int i) {  // A 16x32, row-major
    const int g = lane >> 2, t = lane & 3;
    return {g + ((reg & 1) ? 8 : 0), -1, t * 4 + i + ((reg & 2) ? 16 : 0)};
}
inline Rc b_elem(int lane, int reg, int i) {  // B 32x8, "col"
    const int g = lane >> 2, t = lane & 3;
    return {-1, g, t * 4 + i + (reg ? 16 : 0)};
}
inline Rc c_elem(int lane, int idx) {  // C 16x8
    const int g = lane >> 2, t = lane & 3;
    return {g + (idx >= 2 ? 8 : 0), t * 2 + (idx & 1), -1};
}
// Scatter fragments (per-lane registers) into dense matrices A[16][32], B[32][8] (as e4m3 bytes).
inline void gather(const uint32_t a[32][4], const uint32_t b[32][2], uint8_t A[16][32], uint8_t B[32][8]) {
    for (int l = 0; l < 32; ++l) {
        for (int r = 0; r < 4; ++r)
            for (int i = 0; i < 4; ++i) { const Rc p = a_elem(l, r, i); A[p.row][p.k] = (a[l][r] >> (8 * i)) & 0xFF; }
        for (int r = 0; r < 2; ++r)
            for (int i = 0; i < 4; ++i) { const Rc p = b_elem(l, r, i); B[p.k][p.col] = (b[l][r] >> (8 * i)) & 0xFF; }
    }
}
// Exact (double) reference D = C + sa * sb * A*B, scales as UE8M0 bytes. Products of two e4m3 values are exact in fp32 and
// double; the sum over k=32 in double is exact for the magnitudes used by the tests (checked by the caller via max exponent).
inline void ref_tile(const uint8_t A[16][32], const uint8_t B[32][8], const double C[16][8], uint8_t sfa, uint8_t sfb, double D[16][8]) {
    const double s = ue8m0_value(sfa) * ue8m0_value(sfb);
    for (int r = 0; r < 16; ++r)
        for (int c = 0; c < 8; ++c) {
            double acc = 0;
            for (int k = 0; k < 32; ++k) acc += e4m3_value(A[r][k]) * e4m3_value(B[k][c]);
            D[r][c] = C[r][c] + s * acc;
        }
}
}  // namespace unity

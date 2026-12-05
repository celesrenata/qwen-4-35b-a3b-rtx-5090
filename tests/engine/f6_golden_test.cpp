// tests/engine/f6_golden_test.cpp - host test of the Four Over Six writer rule (patch 0010, include/basalt/kernels/kv_f6.hpp).
//
// Compiled without CUDA (g++ or clang++ -std=c++17 -ffp-contract=off -I <engine>/include): the algorithm of kv_f6.hpp is instantiated with a host primitives
// class, and its output is compared with golden vectors made by tools/wildfire/f6_golden.py from the Python reference (kv_profiles.py,
// quantize_nvfp4_blocks): scale codes, the E2M1 codes stored, and the 18-byte block_q4_0 slots of a 32-value group (kv_q4.cu fp4_group layout).
// The nix flake check `basalt-f6-golden` builds this against the patched UPSTREAM source tree. The device instantiation (DevP) differs only in
// the primitives; the E4M3 and E2M1 conversions here are checked against the Python tables below.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include "basalt/kernels/kv_f6.hpp"
#include "f6_golden.inc"
namespace {
float from_bits(uint32_t b) {
    float f;
    std::memcpy(&f, &b, 4);
    return f;
}
// E4M3FN value of a code 0..126 (bias 7, subnormals m * 2^-9); 127 is NaN and never produced
float e4m3_value(uint32_t c) {
    const uint32_t e = (c >> 3) & 15u, m = c & 7u;
    return e == 0 ? (float) m * 0.001953125f : std::ldexp(1.0f + (float) m / 8.0f, (int) e - 7);
}
// nearest code in [1, 126], ties to the even code (saturating at 448)
uint32_t e4m3_code(float v) {
    if (!(v > 0.001953125f)) v = 0.001953125f;   // the codes are clamped to [1, 126] (2^-9 .. 448), as nvfp4_ref.e4m3_encode does
    uint32_t best = 1;
    double best_err = 1e300;
    for (uint32_t c = 1; c <= 126; ++c) {
        const double err = std::fabs((double) e4m3_value(c) - (double) v);
        if (err < best_err || (err == best_err && (c & 1u) == 0)) {
            best = c;
            best_err = err;
        }
    }
    return best;
}
uint32_t e2m1_mag(float a) {
    if (a <= 0.25f) return 0;
    if (a < 0.75f) return 1;
    if (a <= 1.25f) return 2;
    if (a < 1.75f) return 3;
    if (a <= 2.5f) return 4;
    if (a < 3.5f) return 5;
    if (a <= 5.0f) return 6;
    return 7;
}
uint32_t e2m1_code(float v) {   // the code of kv_fp4.cuh kv4_e2m1_code: sign in bit 3
    uint32_t b;
    std::memcpy(&b, &v, 4);
    return e2m1_mag(std::fabs(v)) | ((b >> 31) << 3);
}
struct HostP {
    static uint32_t legacy_scale(float amax) {
        const float a = amax > 6.0f * basalt::kernels::f6::kFloor ? amax : 6.0f * basalt::kernels::f6::kFloor;
        return e4m3_code(a / 6.0f);
    }
    static uint32_t e4m3_code(float v) { return ::e4m3_code(v); }
    static float e4m3_value(uint32_t c) { return ::e4m3_value(c); }
    static uint32_t group_code(float x, float s) {
        float q = x / s;
        q = q < -6.0f ? -6.0f : (q > 6.0f ? 6.0f : q);
        return e2m1_code(q);
    }
    static float e2m1_value(uint32_t q) {
        static const float mag[8] = {0.0f, 0.5f, 1.0f, 1.5f, 2.0f, 3.0f, 4.0f, 6.0f};
        return (q & 8u) ? -mag[q & 7u] : mag[q & 7u];
    }
};
int g_fail = 0;
void expect(bool ok, const char* what, unsigned i) {
    if (!ok) {
        if (g_fail < 20) std::printf("FAIL %s [%u]\n", what, i);
        ++g_fail;
    }
}
// the engine's group: scale byte then the E2M1 codes of the 16 values against the decoded scale (kv_q4.cu fp4_group)
void group_bytes(const float (&x)[16], bool f6, uint32_t& sc, uint32_t (&code)[16]) {
    using namespace basalt::kernels::f6;
    float amax = 0.0f;
    for (int i = 0; i < 16; ++i) amax = std::fabs(x[i]) > amax ? std::fabs(x[i]) : amax;
    sc = f6 ? group_scale16<HostP>(x) : clamp_code(HostP::legacy_scale(amax));
    const float s = HostP::e4m3_value(sc);
    for (int i = 0; i < 16; ++i) code[i] = HostP::group_code(x[i], s);
}
}  // namespace
int main() {
    for (unsigned i = 0; i < kNE4; ++i) expect(e4m3_code(from_bits(kE4X[i])) == kE4Code[i], "e4m3 encode", i);
    for (unsigned i = 0; i < kNE2; ++i) expect(e2m1_code(from_bits(kE2X[i])) == kE2Code[i], "e2m1 encode", i);
    unsigned took = 0;
    for (unsigned i = 0; i < kNVec; ++i) {
        float x[16];
        for (int j = 0; j < 16; ++j) x[j] = from_bits(kVecX[i][j]);
        uint32_t sc, code[16];
        group_bytes(x, false, sc, code);
        expect(sc == kVecLegacyScale[i], "legacy scale", i);
        for (int j = 0; j < 16; ++j) expect(code[j] == kVecLegacyCodes[i][j], "legacy code", i);
        group_bytes(x, true, sc, code);
        expect(sc == kVecF6Scale[i], "f6 scale", i);
        for (int j = 0; j < 16; ++j) expect(code[j] == kVecF6Codes[i][j], "f6 code", i);
        took += sc != kVecLegacyScale[i];
    }
    for (unsigned b = 0; b < kNBlocks; ++b) {
        float xa[16], xb[16];
        for (int j = 0; j < 16; ++j) {
            xa[j] = from_bits(kBlockX[b][j]);
            xb[j] = from_bits(kBlockX[b][16 + j]);
        }
        uint32_t sa, sb, ca[16], cb[16];
        group_bytes(xa, kBlockRule[b] != 0, sa, ca);
        group_bytes(xb, kBlockRule[b] != 0, sb, cb);
        uint8_t out[18];
        out[0] = (uint8_t) sa;   // block_q4_0.d = scale_a | scale_b << 8, little endian
        out[1] = (uint8_t) sb;
        for (int j = 0; j < 16; ++j) out[2 + j] = (uint8_t) (ca[j] | (cb[j] << 4));
        expect(std::memcmp(out, kBlockBytes[b], 18) == 0, "32-value block bytes", b);
    }
    // the rule's own properties on the host primitives: a tie keeps c0, c4 is taken only on a strictly smaller error
    using namespace basalt::kernels::f6;
    expect(choose(5, 9, 1.0f, 1.0f) == 5, "tie keeps c0", 0);
    expect(choose(5, 9, 1.0f, 0.5f) == 9, "strictly lower takes c4", 0);
    expect(choose(5, 5, 1.0f, 0.5f) == 5, "equal codes", 0);
    expect(clamp_code(0) == 1 && clamp_code(127) == 126 && clamp_code(60) == 60, "clamp [1,126]", 0);
    std::printf("f6 golden: %u vectors (%u took c4), %u blocks, %u e4m3, %u e2m1 samples, %d failures\n", kNVec, took, kNBlocks, kNE4, kNE2, g_fail);
    return g_fail == 0 ? 0 : 1;
}

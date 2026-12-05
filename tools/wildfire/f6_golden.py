#!/usr/bin/env python3
"""Golden vectors of the Four Over Six (f6) NVFP4 KV writer rule, from the Python reference (CPU only; FEAT-007, patch 0010).
Reference: tools/quantize/kv_profiles.py quantize_nvfp4_blocks(rule="f6"), SSE in float64 (the exact mathematical contract).
Device contract (include/basalt/kernels/kv_f6.hpp): the error of a group is a float32 butterfly sum of fl32(fl32(x - dq)^2) over its 16 lanes.
`device_f6` emulates that arithmetic in NumPy. A candidate vector is kept in the golden set only when both agree on the scale code; the number
of vectors where they differ (rounding-level near ties: a block whose two SSEs agree to float32 rounding) is recorded as `excluded_near_ties`.
Evidence class: source-derived reference + CPU-compiled host test; nothing here is a GPU result.
  f6_golden.py write      write results/wildfire/overdrive2/f6-golden.json and src include tests/engine/f6_golden.inc
  f6_golden.py check      exit 1 when either committed file differs from what the generator makes (drift)"""
import json
import pathlib
import struct
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import foxfire_env  # noqa: E402,F401
from foxfire_quantize import kv_profiles as kv  # noqa: E402
from foxfire_quantize import nvfp4_ref as nf  # noqa: E402

JSON_PATH = ROOT / "results" / "wildfire" / "overdrive2" / "f6-golden.json"
INC_PATH = ROOT / "tests" / "engine" / "f6_golden.inc"
SEED = 7
N_RANDOM = 640
MASKS = {"off": 0, "k": 1, "v": 2, "kv": 3}


def bits(a):
    """float32 bit patterns as 8-digit hex strings (compact, exact)."""
    return [f"{int(v):08x}" for v in np.asarray(a, np.float32).view(np.uint32).reshape(-1)]


def device_scale_codes(xb):
    """[N,16] float32 -> c0, c4 (the codes the device forms), c0 = the legacy rule."""
    amax = np.abs(xb).max(axis=1)
    return kv._legacy_scale_code(amax), kv._c4_scale_code(amax)


def device_f6(xb):
    """float32 emulation of kv4_f6_group_scale: SSE = butterfly(xor 1,2,4,8) float32 sum of fl32(e*e), e = fl32(x - dq), no fma."""
    xb = np.asarray(xb, np.float32)
    c0, c4 = device_scale_codes(xb)
    sums = []
    for c in (c0, c4):
        _, dq = kv._encode_blocks(xb, c)
        e = (xb - dq).astype(np.float32)
        t = (e * e).astype(np.float32)
        for o in (1, 2, 4, 8):
            t = (t + t[:, [i ^ o for i in range(16)]]).astype(np.float32)
        sums.append(t[:, 0])
    take = (c4 != c0) & (sums[1] < sums[0])
    return np.where(take, c4, c0).astype(np.uint8), take


def reference_f6(xb):
    codes, sc, dq = kv.quantize_nvfp4_blocks(xb, "f6", "f64")
    return codes, sc


def reference_legacy(xb):
    codes, sc, dq = kv.quantize_nvfp4_blocks(xb, "legacy")
    return codes, sc


def _candidates():
    rng = np.random.default_rng(SEED)
    out = []   # (class, row)

    def add(cls, rows):
        for r in np.asarray(rows, np.float32).reshape(-1, 16):
            out.append((cls, r))

    add("normal", rng.standard_normal((N_RANDOM // 4, 16)))
    add("normal_wide", rng.standard_normal((N_RANDOM // 8, 16)) * np.exp(rng.uniform(-6, 6, (N_RANDOM // 8, 1))))
    x = rng.standard_normal((N_RANDOM // 4, 16)).astype(np.float32)
    x[:, rng.integers(0, 16)] *= 12.0
    add("one_outlier", x)
    x = rng.standard_normal((N_RANDOM // 8, 16)).astype(np.float32) * 0.1
    x[:, :2] = rng.choice([-1.0, 1.0], (len(x), 2)) * rng.uniform(3, 9, (len(x), 2))
    add("two_outliers", x)
    add("laplace", rng.laplace(size=(N_RANDOM // 8, 16)))
    add("tiny", rng.standard_normal((N_RANDOM // 16, 16)) * 2.0 ** -11)   # near and under the 2^-9 scale floor
    add("huge", rng.standard_normal((N_RANDOM // 16, 16)) * 2000.0)       # amax / 6 near and over 448: satfinite
    add("sparse", rng.standard_normal((N_RANDOM // 16, 16)) * (rng.random((N_RANDOM // 16, 16)) < 0.2))
    # hand-built cases: ties and exact grids
    grid = np.array([0, .5, 1, 1.5, 2, 3, 4, 6], np.float32)
    add("zeros", np.zeros((1, 16)))
    add("neg_zero", np.full((1, 16), -0.0))
    t = np.zeros((1, 16), np.float32); t[0, 0] = 6.0
    add("tie_c0_exact", t)                      # c0 = 1 reproduces 6 exactly, c4 = 1.5 does too: SSE 0 = 0, c0 wins
    t = np.zeros((1, 16), np.float32); t[0, 0] = -6.0; t[0, 3] = 3.0
    add("tie_c0_exact", t)
    t = np.zeros((1, 16), np.float32); t[0, 0] = 1.0
    add("c4_exact", t)                          # amax 1: c4 = 0.25 reproduces it, c0 = e4m3(1/6) does not
    for m in grid[1:]:
        t = np.zeros((1, 16), np.float32); t[0, 0] = m; t[0, 5] = -m / 2
        add("grid", t)
    return out


def build():
    cands = _candidates()
    xs = np.stack([r for _, r in cands]).astype(np.float32)
    ref_codes, ref_sc = reference_f6(xs)
    dev_sc, dev_take = device_f6(xs)
    leg_codes, leg_sc = reference_legacy(xs)
    agree = ref_sc == dev_sc
    c0, c4 = device_scale_codes(xs)
    vectors = []
    per_class = {}
    for i, (cls, _) in enumerate(cands):
        if not agree[i]:
            continue
        per_class[cls] = per_class.get(cls, 0) + 1
        vectors.append({"id": f"{cls}-{per_class[cls]:04d}", "class": cls, "x_bits": bits(xs[i]), "legacy_scale": int(leg_sc[i]), "f6_scale": int(ref_sc[i]),
                        "took_c4": bool(ref_sc[i] != leg_sc[i]), "legacy_codes": [int(c) for c in leg_codes[i]], "f6_codes": [int(c) for c in ref_codes[i]]})
    # the engine's 32-value group blocks (kv_q4.cu fp4_group): d = scale_a | scale_b << 8 (little endian), qs[j] = code_a[j] | code_b[j] << 4
    pairs = [(a, b) for a, b in zip(vectors[0::2], vectors[1::2])]
    blocks = []
    for a, b in pairs[:40]:
        for rule in ("legacy", "f6"):
            sa, sb = a[f"{rule}_scale"], b[f"{rule}_scale"]
            ca, cb = a[f"{rule}_codes"], b[f"{rule}_codes"]
            blocks.append({"rule": rule, "x_bits": a["x_bits"] + b["x_bits"], "bytes": [sa, sb] + [ca[j] | (cb[j] << 4) for j in range(16)]})
    # primitives: E4M3 encode (RNE, saturating) of floats incl. exact midpoints, E2M1 magnitude thresholds
    vals = nf.E4M3[:127].astype(np.float64)
    mids = (vals[1:] + vals[:-1]) / 2
    e4_in = np.concatenate([vals.astype(np.float32), mids.astype(np.float32), np.array([500.0, 448.0, 447.9, 2.0 ** -9, 2.0 ** -10], np.float32)])
    e4_code = nf.e4m3_encode(e4_in)
    e2_in = np.array([0, .1, .25, .26, .5, .74, .75, .76, 1, 1.25, 1.26, 1.5, 1.74, 1.75, 1.76, 2, 2.5, 2.51, 3, 3.49, 3.5, 3.51, 4, 5, 5.01, 6, 7], np.float32)
    e2_in = np.concatenate([e2_in, -e2_in[1:]])
    e2_code = (np.signbit(e2_in).astype(np.uint8) << 3) | nf.e2m1_encode_magnitude(np.abs(e2_in))
    doc = {
        "schema": "foxfire.f6-golden.v1",
        "reference": "tools/quantize/kv_profiles.py quantize_nvfp4_blocks(rule='f6', sse_mode='f64'); legacy: rule='legacy'",
        "device_contract": "include/basalt/kernels/kv_f6.hpp: float32 butterfly SSE (no fma), c4 only when strictly lower, ties keep c0, codes clamped to [1,126]",
        "evidence_class": "source-derived reference, CPU-compiled host test; not a GPU result",
        "seed": SEED, "candidates": len(cands),
        "excluded_near_ties": int((~agree).sum()),
        "took_c4": int(sum(v["took_c4"] for v in vectors)), "vectors_total": len(vectors), "per_class": per_class,
        "kv_f6_mask": MASKS,
        "vectors": vectors, "blocks32": blocks,
        "e4m3": [{"x_bits": bits([x])[0], "code": int(c)} for x, c in zip(e4_in, e4_code)],
        "e2m1": [{"x_bits": bits([x])[0], "code": int(c)} for x, c in zip(e2_in, e2_code)],
    }
    return doc


def render_inc(doc):
    L = ["// GENERATED by tools/wildfire/f6_golden.py from results/wildfire/overdrive2/f6-golden.json: do not edit.",
         f"// {doc['vectors_total']} group vectors, {len(doc['blocks32'])} 32-value blocks, seed {doc['seed']}; reference {doc['reference']}",
         f"static const unsigned kNVec = {doc['vectors_total']};", "static const uint32_t kVecX[][16] = {"]
    L += ["  {" + ",".join(f"0x{b}u" for b in v["x_bits"]) + "}," for v in doc["vectors"]]
    L += ["};", "static const uint8_t kVecLegacyScale[] = {" + ",".join(str(v["legacy_scale"]) for v in doc["vectors"]) + "};",
          "static const uint8_t kVecF6Scale[] = {" + ",".join(str(v["f6_scale"]) for v in doc["vectors"]) + "};",
          "static const uint8_t kVecLegacyCodes[][16] = {"]
    L += ["  {" + ",".join(str(c) for c in v["legacy_codes"]) + "}," for v in doc["vectors"]]
    L += ["};", "static const uint8_t kVecF6Codes[][16] = {"]
    L += ["  {" + ",".join(str(c) for c in v["f6_codes"]) + "}," for v in doc["vectors"]]
    L += ["};", f"static const unsigned kNBlocks = {len(doc['blocks32'])};", "static const uint8_t kBlockRule[] = {" + ",".join("1" if b["rule"] == "f6" else "0" for b in doc["blocks32"]) + "};",
          "static const uint32_t kBlockX[][32] = {"]
    L += ["  {" + ",".join(f"0x{x}u" for x in b["x_bits"]) + "}," for b in doc["blocks32"]]
    L += ["};", "static const uint8_t kBlockBytes[][18] = {"]
    L += ["  {" + ",".join(str(x) for x in b["bytes"]) + "}," for b in doc["blocks32"]]
    L += ["};", f"static const unsigned kNE4 = {len(doc['e4m3'])};", "static const uint32_t kE4X[] = {" + ",".join(f"0x{e['x_bits']}u" for e in doc["e4m3"]) + "};",
          "static const uint8_t kE4Code[] = {" + ",".join(str(e["code"]) for e in doc["e4m3"]) + "};",
          f"static const unsigned kNE2 = {len(doc['e2m1'])};", "static const uint32_t kE2X[] = {" + ",".join(f"0x{e['x_bits']}u" for e in doc["e2m1"]) + "};",
          "static const uint8_t kE2Code[] = {" + ",".join(str(e["code"]) for e in doc["e2m1"]) + "};", ""]
    return "\n".join(L)


def rule_for(mask, is_v):
    """Which rule the writer applies to K (is_v False) or V rows under a BASALT_QWEN4_KV_F6 mask: the same selection as kv_q4.cu / qsa_dec_fused."""
    return "f6" if (mask >> (1 if is_v else 0)) & 1 else "legacy"


def main(argv):
    doc = build()
    js = json.dumps(doc, indent=0, separators=(",", ":")) + "\n"
    inc = render_inc(doc)
    if argv[:1] == ["write"]:
        JSON_PATH.write_text(js)
        INC_PATH.parent.mkdir(parents=True, exist_ok=True)
        INC_PATH.write_text(inc)
        print(f"wrote {JSON_PATH.name} ({len(js)} B) and {INC_PATH.name} ({len(inc)} B): {doc['vectors_total']} vectors, "
              f"{doc['took_c4']} took c4, {doc['excluded_near_ties']} near ties excluded")
        return 0
    if argv[:1] == ["check"]:
        bad = [p.name for p, t in ((JSON_PATH, js), (INC_PATH, inc)) if not p.exists() or p.read_text() != t]
        print("drift: " + ", ".join(bad) if bad else "no drift")
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

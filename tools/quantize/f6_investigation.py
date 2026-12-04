"""Numerical characterisation of the NVFP4 KV writers (IGNITION section 5). CPU only.

Compares this repo's writer (kv_profiles.quantize_nvfp4_blocks) with RATFIRE's NumPy reference
(inkling-2-mini-rtx-5090/tools/nvfp4-accuracy/nvfp4_eval.py, read-only) and with ml_dtypes' E4M3 conversion, and measures how
much the choice of error arithmetic (float64, float32 fma, float32 separate multiply-add) changes scale decisions.

    python3 tools/quantize/f6_investigation.py [--blocks N] [--out results/ignition_kv/f6_characterization.json]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from fractions import Fraction

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import foxfire_env  # noqa: E402,F401
from foxfire_quantize import kv_profiles as kv  # noqa: E402
from foxfire_quantize import nvfp4_ref as nf  # noqa: E402

RATFIRE_DIR = pathlib.Path(__import__("os").environ.get(
    "RATFIRE_NVFP4_ACCURACY_DIR", ROOT.parent / "inkling-2-mini-rtx-5090" / "tools" / "nvfp4-accuracy"))
F32 = np.float32


def load_ratfire():
    old = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(RATFIRE_DIR))
    try:
        import nvfp4_eval as ne
        return ne
    finally:
        sys.path.remove(str(RATFIRE_DIR))
        sys.dont_write_bytecode = old


def families(rng, n):
    """name -> [n,16] float32 blocks. Mixes ordinary activations with tie-heavy and edge-heavy constructions."""
    g = np.array([0, .25, .75, 1.25, 1.75, 2.5, 3.5, 5.0, .5, 1, 1.5, 2, 3, 4, 6, 7, 8, 9, 10, 12], F32)
    sgn = lambda shape: rng.choice([-1, 1], shape)
    pw = lambda lo, hi: F32(2.0) ** rng.integers(lo, hi, (n, 1))
    sparse = rng.standard_normal((n, 16)) * rng.lognormal(0, 1, (n, 1))
    sparse[rng.random((n, 16)) < 0.8] = 0
    outl = rng.standard_normal((n, 16))
    outl[:, 0] *= rng.lognormal(2, 1, n)
    return {
        "gaussian_lognormal_scale": (rng.standard_normal((n, 16)) * rng.lognormal(0, 1.0, (n, 1))).astype(F32),
        "student_t_heavy_tail": (rng.standard_t(2.5, (n, 16)) * rng.lognormal(0, 2, (n, 1))).astype(F32),
        "e2m1_midpoint_ties": (rng.choice(g[:15], (n, 16)) * sgn((n, 16)) * pw(-8, 6)).astype(F32),
        "small_integers": (rng.integers(-12, 13, (n, 16)) * pw(-6, 3)).astype(F32),
        "dyadic_grid": (rng.integers(1, 64, (n, 16)) / F32(64) * sgn((n, 16))).astype(F32),
        "tiny_underflow": (rng.standard_normal((n, 16)) * 1e-4 * rng.lognormal(0, 2, (n, 1))).astype(F32),
        "huge_saturating": (rng.standard_normal((n, 16)) * 1e3 * rng.lognormal(0, 1, (n, 1))).astype(F32),
        "sparse_80pct_zero": sparse.astype(F32),
        "one_outlier": (outl * rng.lognormal(0, 1, (n, 1))).astype(F32),
        "negative_zero_mix": np.where(rng.random((n, 16)) < 0.3, F32(-0.0), (rng.integers(-4, 5, (n, 16)) / F32(4))).astype(F32),
        "all_zero": np.zeros((n, 16), F32),
    }


def fma_f32_exact(a: float, b: float, c: float) -> np.float32:
    """Correctly rounded float32 fma(a, b, c), by exact rational arithmetic (the GPU's __fmaf_rn)."""
    exact = Fraction(float(a)) * Fraction(float(b)) + Fraction(float(c))
    return _round_f32(exact)


def _round_f32(x: Fraction) -> np.float32:
    """Round a rational to the nearest float32 (ties to even) without passing through float64."""
    if x == 0:
        return np.float32(0)
    sign = -1 if x < 0 else 1
    x = abs(x)
    e = x.numerator.bit_length() - x.denominator.bit_length()
    if Fraction(2) ** e > x:
        e -= 1
    e = max(e, -126)                       # subnormal floor
    q = x / Fraction(2) ** (e - 23)        # in units of the last place
    n = q.numerator // q.denominator
    r = q - n
    n += 1 if (r > Fraction(1, 2) or (r == Fraction(1, 2) and n % 2)) else 0
    return np.float32(sign * float(Fraction(n) * Fraction(2) ** (e - 23)))


def double_rounding_rate(n: int = 200_000, seed: int = 5) -> dict:
    """How often float32(fma in float64) differs from the correctly rounded float32 fma, on the operands the writer sees
    (e = fl32(v - dq), running sum p of earlier e*e)."""
    rng = np.random.default_rng(seed)
    e = (rng.standard_normal(n) * rng.lognormal(0, 1, n)).astype(F32)
    p = (rng.random(n) * rng.lognormal(0, 1, n)).astype(F32)
    dbl = (e.astype(np.float64) * e.astype(np.float64) + p.astype(np.float64)).astype(F32)
    bad = 0
    for i in range(n):
        if fma_f32_exact(e[i], e[i], p[i]) != dbl[i]:
            bad += 1
    return {"operand_triples": n, "double_rounding_differs": bad, "rate": bad / n}


def e4m3_vs_ml_dtypes(n: int = 400_000, seed: int = 3) -> dict:
    """The writer's E4M3 scale encoder against ml_dtypes float8_e4m3fn (round-to-nearest-even), inside the writer's range
    [2^-9, 448]. Includes every midpoint between adjacent positive codes (the ties)."""
    import ml_dtypes
    rng = np.random.default_rng(seed)
    pos = nf.E4M3[1:127].astype(np.float64)
    mids = ((pos[:-1] + pos[1:]) / 2).astype(F32)
    x = np.concatenate([np.exp(rng.uniform(np.log(2.0 ** -9), np.log(448.0), n)).astype(F32), mids, pos.astype(F32)])
    ours = nf.e4m3_encode(x.astype(np.float64))
    ref = x.astype(ml_dtypes.float8_e4m3fn).view(np.uint8)
    exact_midpoints = int(np.sum(mids.astype(np.float64) == (pos[:-1] + pos[1:]) / 2))
    return {"values": int(x.size), "midpoints_exactly_representable_in_f32": exact_midpoints, "midpoints": int(mids.size),
            "code_mismatches": int(np.sum(ours != ref)), "saturation": {
                "448": int(nf.e4m3_encode(np.array([448.0]))[0]), "above_448_clamps_to": int(nf.e4m3_encode(np.array([1e9]))[0]),
                "floor_2^-9_code": int(nf.e4m3_encode(np.array([2.0 ** -9]))[0])}}


def e2m1_ties() -> dict:
    """Round-half-to-even at each midpoint, our encoder vs the thresholds of kv_fp4.cuh:22-34 (as coded in RATFIRE)."""
    mid = np.array([0.25, 0.75, 1.25, 1.75, 2.5, 3.5, 5.0], F32)
    ours = nf.e2m1_encode_magnitude(mid)
    cuda = ((mid > 0.25).astype(np.uint8) + (mid >= 0.75) + (mid > 1.25) + (mid >= 1.75) + (mid > 2.5) + (mid >= 3.5) + (mid > 5.0))
    return {"midpoints": mid.tolist(), "ours": ours.tolist(), "cuda_thresholds": cuda.astype(int).tolist(),
            "match": bool(np.array_equal(ours, cuda)), "values_chosen": nf.E2M1[ours].tolist()}


def compare_writers(n: int, seed: int = 2026) -> dict:
    ne = load_ratfire() if RATFIRE_DIR.joinpath("nvfp4_eval.py").exists() else None
    rng = np.random.default_rng(seed)
    out = {}
    for name, xb in families(rng, n).items():
        row = {"blocks": int(len(xb))}
        for rule in ("legacy", "f6"):
            c64, s64, d64 = kv.quantize_nvfp4_blocks(xb, rule, "f64")
            cfm, sfm, dfm = kv.quantize_nvfp4_blocks(xb, rule, "f32fma")
            csp, ssp, dsp = kv.quantize_nvfp4_blocks(xb, rule, "f32sep")
            r = {"scale_diff_f64_vs_f32fma": int(np.sum(s64 != sfm)), "scale_diff_f32fma_vs_f32sep": int(np.sum(sfm != ssp)),
                 "scale_diff_f64_vs_f32sep": int(np.sum(s64 != ssp))}
            if ne is not None:
                rdq, rc, rsc = ne.quantize_blocks(rule, xb)
                for tag, (c, s, d) in {"f64": (c64, s64, d64), "f32fma": (cfm, sfm, dfm)}.items():
                    r[f"vs_ratfire_{tag}"] = {"scale_code_mismatch": int(np.sum(s != rsc)),
                                              "code_byte_mismatch": int(np.sum((c != rc).any(axis=1))),
                                              "dequantized_value_mismatch": int(np.sum((d != rdq).any(axis=1)))}
            if rule == "f6":
                amax = np.abs(xb).max(1)
                c0, c4 = kv._legacy_scale_code(amax), kv._c4_scale_code(amax)
                _, dq0 = kv._encode_blocks(xb, c0)
                _, dq4 = kv._encode_blocks(xb, c4)
                a, b = kv.block_sse(xb, dq0, "f64"), kv.block_sse(xb, dq4, "f64")
                cand = c0 != c4
                r["candidates_differ"] = int(cand.sum())
                r["exact_f64_sse_ties"] = int((cand & (a == b)).sum())
                r["f64_gap_within_1e-6_relative_not_tied"] = int((cand & (a != b) & (np.abs(a - b) <= 1e-6 * np.maximum(a, b))).sum())
                r["chose_c4"] = int(((s64 == c4) & cand).sum())
            row[rule] = r
        out[name] = row
    return out


def characterise(n_blocks: int = 100_000) -> dict:
    zero = np.zeros((2, 16), F32)
    zc, zs, zd = kv.quantize_nvfp4_blocks(zero, "f6")
    return {
        "reader": reader_identity(),
        "e2m1_ties": e2m1_ties(),
        "e4m3_scale_rounding": e4m3_vs_ml_dtypes(),
        "fma_double_rounding": double_rounding_rate(100_000),
        "zero_block": {"scale_code": int(zs[0]), "codes": zc[0].tolist(), "decoded": zd[0].tolist()},
        "nonfinite_policy": "this writer raises NonFiniteInputError; the GPU writer has no check (fmaxf drops NaN from amax and the code path writes a finite byte), so nonfinite K/V must be excluded upstream. Intentional, documented difference.",
        "global_scale": "none: the KV format has no second-level scale (scale = E4M3(amax/6), decoded as code x scale); weights use weight_scale_2 and must not share this path",
        "writer_comparison": compare_writers(n_blocks),
    }


def reader_identity() -> dict:
    """The native engine's and RATFIRE's NVFP4 KV readers are the same source file."""
    pin = ROOT / "third_party" / "basalt" / "include" / "basalt" / "kernels" / "kv_fp4.cuh"
    out = {"pinned_engine_file": str(pin.relative_to(ROOT)), "exists": pin.exists()}
    if not pin.exists():
        return out
    import hashlib
    h = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    out["sha256_pinned"] = h(pin)
    for cand in sorted((ROOT.parent / "inkling-2-mini-rtx-5090" / ".agents" / "tasks").glob("*/basalt-up/include/basalt/kernels/kv_fp4.cuh")):
        out.setdefault("ratfire_copies", {})[str(cand.relative_to(ROOT.parent))] = h(cand) == out["sha256_pinned"]
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--blocks", type=int, default=100_000)
    ap.add_argument("--out", default=str(ROOT / "results" / "ignition_kv" / "f6_characterization.json"))
    a = ap.parse_args()
    res = characterise(a.blocks)
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "writer_comparison"}, indent=1, default=str)[:3000])

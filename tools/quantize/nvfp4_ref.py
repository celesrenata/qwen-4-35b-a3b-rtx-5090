"""CPU reference NVFP4 quantizer and decoder (Phase II IGNITION-01). Implementation state: CPU-qualified.

Semantics follow NVIDIA Model Optimizer v0.48.0 (commit e2f328a19de789e73b91aca2908042388cf6d496),
`modelopt/torch/quantization/qtensor/nvfp4_tensor.py`, the producer of the RadixArk checkpoint's
`hf_quant_config.json`. The code is written from the format definition, not copied from ModelOpt or Basalt,
and its tables are built from bit-field arithmetic so tests can compare them with `ml_dtypes` independently.

Representation of one 2-D weight W [rows, cols]:
  s2        float32 scalar   = amax(W) / (6 * 448)                       ("weight_scale_2")
  scale     E4M3FN [rows, cols/16] = cast(clamp(block_amax / (6 * s2), 2**-9, 448)); an all-zero block uses 1.0
  codes     uint8  [rows, cols/2]  two E2M1 codes per byte, element 2i in the LOW nibble, 2i+1 in the HIGH nibble
  decode    value = E2M1[code] * float32(scale) * s2
E2M1 rounding is round-to-nearest, ties to the even code (0.25->0, 0.75->1.0, 1.25->1.0, 1.75->2.0, 2.5->2.0,
3.5->4.0, 5.0->4.0), saturating at 6.0. The sign bit comes from `x < 0`, so -0.0 encodes as +0 but a negative value
that rounds to zero encodes as code 8 (negative zero), which decodes to -0.0.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

BLOCK = 16
E2M1_MAX = 6.0
E4M3_MAX = 448.0
E4M3_MIN_SUBNORMAL = 2.0 ** -9


# ------------------------------------------------------------------ number formats (from bit fields)
def _build_e2m1() -> np.ndarray:
    """16 codes: sign(1) exp(2) man(1), bias 1, subnormal when exp == 0."""
    out = np.zeros(16, np.float64)
    for c in range(16):
        s, e, m = (c >> 3) & 1, (c >> 1) & 3, c & 1
        mag = m * 0.5 if e == 0 else (1 + m * 0.5) * 2.0 ** (e - 1)
        out[c] = -mag if s else mag
    return out


def _build_e4m3() -> np.ndarray:
    """256 codes: sign(1) exp(4) man(3), bias 7, no infinities, S.1111.111 = NaN (E4M3FN)."""
    out = np.zeros(256, np.float64)
    for c in range(256):
        s, e, m = (c >> 7) & 1, (c >> 3) & 15, c & 7
        if e == 15 and m == 7:
            out[c] = np.nan
            continue
        mag = (m / 8) * 2.0 ** -6 if e == 0 else (1 + m / 8) * 2.0 ** (e - 7)
        out[c] = -mag if s else mag
    return out


E2M1 = _build_e2m1()
E4M3 = _build_e4m3()
_E2M1_POS = E2M1[:8]
_E2M1_BOUNDS = (_E2M1_POS[:-1] + _E2M1_POS[1:]) / 2          # 0.25 0.75 1.25 1.75 2.5 3.5 5.0
_E4M3_POS = E4M3[:0x7F]                                       # finite non-negative values by code (0..126)
_E4M3_BOUNDS = (_E4M3_POS[:-1] + _E4M3_POS[1:]) / 2


class NonFiniteInputError(ValueError):
    """The input held NaN or Inf and policy is 'raise'."""


def e2m1_encode_magnitude(a: np.ndarray) -> np.ndarray:
    """Non-negative float -> E2M1 magnitude code 0..7, nearest, ties to the even code, saturating at 6.0."""
    a = np.asarray(a, np.float64)
    code = np.searchsorted(_E2M1_BOUNDS, a, side="left")        # exact tie lands on the lower code
    tie = np.isin(a, _E2M1_BOUNDS)
    code = np.where(tie & (code % 2 == 1), code + 1, code)       # tie on an odd lower code goes up to the even one
    return np.minimum(code, 7).astype(np.uint8)


def e4m3_encode(x: np.ndarray) -> np.ndarray:
    """Float -> E4M3FN code. Clamps to [2**-9, 448] first (as ModelOpt does), then rounds to nearest, ties to even."""
    x = np.clip(np.asarray(x, np.float32).astype(np.float64), E4M3_MIN_SUBNORMAL, E4M3_MAX)
    code = np.searchsorted(_E4M3_BOUNDS, x, side="left")
    tie = np.isin(x, _E4M3_BOUNDS)
    code = np.where(tie & (code % 2 == 1), code + 1, code)
    return code.astype(np.uint8)


# ------------------------------------------------------------------ quantize / dequantize
@dataclass(frozen=True)
class NVFP4Tensor:
    codes: np.ndarray          # uint8 [rows, ceil(cols/16)*16/2]
    scales: np.ndarray         # uint8 E4M3 codes [rows, ceil(cols/16)]
    scale2: np.float32
    shape: tuple[int, int]     # original (rows, cols), before padding
    stats: dict = field(default_factory=dict, compare=False)

    @property
    def padded_cols(self) -> int:
        return self.scales.shape[1] * BLOCK


def _pad_cols(w: np.ndarray) -> np.ndarray:
    rem = (-w.shape[1]) % BLOCK
    return np.pad(w, ((0, 0), (0, rem))) if rem else w


S2_RULES = ("div", "recip")


def global_scale(amax, rule: str = "div") -> np.float32:
    """weight_scale_2. 'div': amax / 2688 in float32 (ModelOpt v0.48.0 source). 'recip': amax * float32(1/2688), which
    reproduces every RadixArk tensor tested (24/24) where 'div' reproduces 17/24: the RadixArk producer differs by 1 ulp."""
    a = np.float32(amax)
    if rule == "div":
        return np.float32(a / np.float32(E2M1_MAX * E4M3_MAX))
    if rule == "recip":
        return np.float32(a * np.float32(1.0 / (E2M1_MAX * E4M3_MAX)))
    raise ValueError(f"unknown s2 rule {rule!r}")


def quantize(w: np.ndarray, *, nonfinite: str = "raise", scale2: float | None = None, s2_rule: str = "div") -> NVFP4Tensor:
    """Quantize a 2-D float tensor. `nonfinite`: 'raise' (default) or 'zero' (replace NaN/Inf with 0 and record it).
    A column count that is not a multiple of 16 is zero-padded on the right (ModelOpt `reduce_block_padding`)."""
    w = np.asarray(w, np.float32)
    if w.ndim != 2:
        raise ValueError(f"expected a 2-D tensor, got shape {w.shape}")
    bad = ~np.isfinite(w)
    n_bad = int(bad.sum())
    if n_bad:
        if nonfinite == "raise":
            raise NonFiniteInputError(f"{n_bad} non-finite values")
        if nonfinite != "zero":
            raise ValueError(f"unknown nonfinite policy {nonfinite!r}")
        w = np.where(bad, np.float32(0), w)
    rows, cols = w.shape
    wp = _pad_cols(w)
    pc = wp.shape[1]
    amax = np.float32(np.abs(wp).max()) if wp.size else np.float32(0)
    s2 = global_scale(amax, s2_rule) if scale2 is None else np.float32(scale2)
    if s2 == 0:                                   # an all-zero tensor: ModelOpt would divide 0/0; we pin s2 to 1
        s2 = np.float32(1)
    blocks = wp.reshape(rows, pc // BLOCK, BLOCK)
    bamax = np.abs(blocks).max(axis=-1)
    raw_scale = bamax / (np.float32(E2M1_MAX) * s2)
    raw_scale = np.where(raw_scale == 0, np.float32(1.0), raw_scale).astype(np.float32)
    sc_code = e4m3_encode(raw_scale)
    sc_val = E4M3[sc_code].astype(np.float32)
    scaled = blocks / (sc_val * s2)[..., None]
    mag = e2m1_encode_magnitude(np.abs(scaled))
    sign = (scaled < 0).astype(np.uint8)
    code = ((sign << 3) | mag).reshape(rows, pc)
    packed = (code[:, 0::2] | (code[:, 1::2] << 4)).astype(np.uint8)
    # statistics that need quantization-time information
    sat = float(np.mean(np.abs(scaled) > E2M1_MAX)) if scaled.size else 0.0
    clamp_lo = float(np.mean(raw_scale < E4M3_MIN_SUBNORMAL)) if raw_scale.size else 0.0
    clamp_hi = float(np.mean(raw_scale > E4M3_MAX)) if raw_scale.size else 0.0
    stats = {"nonfinite_replaced": n_bad, "padded_cols": pc - cols, "saturation_fraction": sat,
             "scale_clamped_low_fraction": clamp_lo, "scale_clamped_high_fraction": clamp_hi,
             "zero_block_fraction": float(np.mean(bamax == 0)) if bamax.size else 0.0}
    return NVFP4Tensor(packed, sc_code, s2, (rows, cols), stats)


def encode_with_scales(w: np.ndarray, scale_codes: np.ndarray, scale2) -> np.ndarray:
    """Encode `w` onto a given grid (E4M3 block-scale codes and s2), as when preserving a calibrated checkpoint's
    scales. Returns packed uint8 codes. `w` columns must already be a multiple of 16."""
    w = np.asarray(w, np.float32)
    rows, cols = w.shape
    if cols % BLOCK or scale_codes.shape != (rows, cols // BLOCK):
        raise ValueError("scale shape does not match the weight")
    sc = E4M3[np.asarray(scale_codes, np.uint8)].astype(np.float32)
    if not np.isfinite(sc).all() or (sc <= 0).any():
        raise ValueError("block scales must be finite and positive")
    scaled = w.reshape(rows, -1, BLOCK) / (sc * np.float32(scale2))[..., None]
    code = (((scaled < 0).astype(np.uint8) << 3) | e2m1_encode_magnitude(np.abs(scaled))).reshape(rows, cols)
    return (code[:, 0::2] | (code[:, 1::2] << 4)).astype(np.uint8)


def unpack_codes(packed: np.ndarray) -> np.ndarray:
    """uint8 [rows, n] -> E2M1 codes [rows, 2n]; low nibble is the even element."""
    p = np.asarray(packed, np.uint8)
    out = np.empty((p.shape[0], p.shape[1] * 2), np.uint8)
    out[:, 0::2] = p & 0x0F
    out[:, 1::2] = p >> 4
    return out


def dequantize_arrays(packed: np.ndarray, scale_codes: np.ndarray, scale2, shape: tuple[int, int] | None = None) -> np.ndarray:
    """Decode checkpoint tensors (codes U8, scales as E4M3 codes, scale2 float) to float32."""
    codes = unpack_codes(packed)
    vals = E2M1[codes].astype(np.float32)
    sc = E4M3[np.asarray(scale_codes, np.uint8)].astype(np.float32)
    if not np.isfinite(sc).all():
        raise ValueError("a block scale decodes to NaN")
    out = (vals.reshape(codes.shape[0], -1, BLOCK) * (sc * np.float32(scale2))[..., None]).reshape(codes.shape)
    return out[:, : shape[1]] if shape else out


def dequantize(t: NVFP4Tensor) -> np.ndarray:
    return dequantize_arrays(t.codes, t.scales, t.scale2, t.shape)


# ------------------------------------------------------------------ metrics
def error_metrics(ref: np.ndarray, dec: np.ndarray) -> dict:
    """Error of `dec` against `ref`, both float arrays of the same shape."""
    r, d = np.asarray(ref, np.float64).ravel(), np.asarray(dec, np.float64).ravel()
    diff = d - r
    rn, dn = np.linalg.norm(r), np.linalg.norm(d)
    return {
        "mse": float(np.mean(diff ** 2)) if r.size else 0.0,
        "rel_l2": float(np.linalg.norm(diff) / rn) if rn > 0 else (0.0 if np.linalg.norm(diff) == 0 else float("inf")),
        "max_abs_err": float(np.abs(diff).max()) if r.size else 0.0,
        "cosine": float(np.dot(r, d) / (rn * dn)) if rn > 0 and dn > 0 else (1.0 if rn == dn else 0.0),
        "n": int(r.size),
    }


def scale_distribution(t: NVFP4Tensor) -> dict:
    sc = E4M3[t.scales].astype(np.float64)
    return {"s2": float(t.scale2), "block_scale_min": float(sc.min()), "block_scale_max": float(sc.max()),
            "block_scale_mean": float(sc.mean()), "block_scale_p50": float(np.percentile(sc, 50)),
            "block_scale_p99": float(np.percentile(sc, 99)), "n_blocks": int(sc.size)}


def quantize_with_metrics(w: np.ndarray, **kw) -> tuple[NVFP4Tensor, dict]:
    t = quantize(w, **kw)
    m = error_metrics(np.asarray(w, np.float32)[:, : t.shape[1]] if kw.get("nonfinite") != "zero" else
                      np.where(np.isfinite(w), w, 0), dequantize(t))
    m.update(t.stats)
    m["scales"] = scale_distribution(t)
    return t, m


def per_expert_metrics(experts: dict[int, np.ndarray]) -> dict[int, dict]:
    """Quantize each expert's matrix independently (each expert has its own s2, as in the checkpoint)."""
    return {e: quantize_with_metrics(w)[1] for e, w in sorted(experts.items())}

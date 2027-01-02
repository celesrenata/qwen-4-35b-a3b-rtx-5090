"""NVFP4 attention-decode reference: block layout, group boundaries, accumulator and tail handling (CPU only).

Three layouts are modelled, all of them documented in this repository:

1. **Weight layout** (`tools/quantize/nvfp4_ref.py`, `docs/NVFP4_REFERENCE_FORMAT.md`): block of 16 along the last axis,
   one E4M3FN block scale per block, two E2M1 codes per byte with element 2i in the LOW nibble, per-tensor float32
   `weight_scale_2` = amax / (6 * 448). Decode = `E2M1[code] * E4M3[scale] * weight_scale_2`.
2. **KV / attention-decode window layout** (`docs/NVFP4_REFERENCE_FORMAT.md`, restated in
   `docs/phoenix/UPSTREAM_REPORT_631600e40.md` section "Reproduction"): a decode window row is 8 blocks of
   `[E4M3 scale lo, E4M3 scale hi, 16 code bytes]`; byte j of the block carries dim j in its low nibble and dim 16+j in
   its high nibble. That is 2 * 16 = 32 values per block over 8 blocks = 256 values = one head row of head_dim 256.
3. **Engine KV slot layout** (`tools/quantize/kv_alloc.py` `_CELL["nvfp4"]`, `docs/KV_ALLOCATION_MODEL.md`): 144 B per
   head row and array = 16 groups of (8 B codes + 1 B E4M3 scale), **no second-level scale**. This is the layout the
   `--kv nvfp4` engine stores, and it is the one the decode attention reads.

The last item is the one with a *tail*: 16 groups cover 256 values, but a group only covers 16, so a row whose length is
not a multiple of 16 leaves a tail group that is partially filled. The tail rule is stated below and is the only place
where this module makes a choice the repository does not state outright.

Arithmetic model of the decode attention (`docs/phoenix/ATTENTION_PRECISION.md`, `docs/phoenix/UPSTREAM_REPORT_631600e40.md`)
----------------------------------------------------------------------------------------------------------------------
The engine's `verify_attn<FP4>` path, read from source there, does the following. Each step is modelled separately here so
that a candidate emulation can turn steps on and off and attribute the error:

  decode      NVFP4 blocks -> FP16 tiles (exact: at most 6 significant bits)
  q round     q (FP32, rotated domain) -> FP16 as the MMA B operand of K.q        [default-off: `q16`]
  K.q         FP32 accumulation over four independent accumulators, added pairwise
  softmax     FP32 online softmax in the log2 domain, `ex2.approx`, score scale 1/16
  p round     probabilities -> FP16 as the B operand of V^T.P, while the running sum `l` adds the unrounded FP32 P
  V^T.P       FP32 accumulation
  merge       FP32 warp merge and span merge
  unrotate    FP32 `fwht256` inverse rotation

The candidate fixes (`BASALT_PHX_ATTN_FIX` bits) are modelled as `q_hi_lo`, `p_hi_lo` and `l_from_rounded`, each of which
is **default off**: `nvfp4_attention` reproduces the unfixed path unless asked. Nothing here measures a GPU; the module
computes what the arithmetic would produce, in float64 unless a rounding step is requested.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

# `tools/` is on sys.path for every test in this repository (tests/conftest.py inserts it, and tools/foxfire_env.py
# registers the hyphenated tool directories as aliases). The reference NVFP4 tables live in tools/quantize/nvfp4_ref.py
# and are reused rather than copied, so this module cannot drift from the qualified quantizer.
_TOOLS = str(Path(__file__).resolve().parents[1])
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)

from quantize.nvfp4_ref import E2M1, E4M3, BLOCK as REF_BLOCK, e2m1_encode_magnitude, e4m3_encode  # noqa: E402

from . import oracle

BLOCK = 16                 # values per NVFP4 group (weight layout and engine KV layout agree)
HEAD_DIM = 256             # qwen4exp KV head dimension (tools/quantize/kv_alloc.py HEAD_DIM)
CODES_PER_BYTE = 2
WINDOW_BLOCKS = 8          # blocks per decode-window row: 8 * 32 = 256 = HEAD_DIM
SCORE_SCALE = 1.0 / 16.0   # the engine's log2-domain score scale (docs/phoenix/ATTENTION_PRECISION.md)

# E2M1 / E4M3FN tables come from tools/quantize/nvfp4_ref.py (imported above); this module re-implements nothing.
assert BLOCK == REF_BLOCK

NIBBLE_MASK = 0x0F


# ------------------------------------------------------------------ layouts
def pack_kv_row(values: np.ndarray, scale_codes: np.ndarray | None = None, scale2: float | None = None) -> bytes:
    """Pack one head row (HEAD_DIM float values) into the engine KV slot layout: 16 groups of (8 B codes + 1 B E4M3 scale).

    Returns 144 bytes for a 256-value row. If `scale_codes` is None the scales are derived with the reference quantizer's
    rule (`tools/quantize/nvfp4_ref.py`); `scale2` is honoured only when a scale is supplied by the caller, because the
    engine's KV layout has no second-level scale (see the module docstring).
    """
    v = oracle.f64(values)
    if v.size != HEAD_DIM:
        raise ValueError(f"an engine KV head row is {HEAD_DIM} values, got {v.size}")
    groups = v.reshape(HEAD_DIM // BLOCK, BLOCK)
    amax = np.abs(groups).max(axis=-1)
    sc_out: np.ndarray
    if scale_codes is None:
        # Engine KV layout has no second-level scale, so s2 defaults to 1.0 and the block scale carries the whole range.
        s2 = 1.0 if scale2 is None else float(scale2)
        raw = np.where(amax == 0, 1.0, amax / (6.0 * 448.0 * s2))
        sc_out = np.asarray(e4m3_encode(np.asarray(raw, np.float32)), np.uint8)
    else:
        sc_out = np.asarray(scale_codes, np.uint8)
    sc = E4M3[sc_out]
    if not np.isfinite(sc).all():
        raise ValueError("an E4M3 block scale decoded to NaN")
    scaled = groups / sc[:, None]
    code = (((scaled < 0).astype(np.uint8) << 3) | e2m1_encode_magnitude(np.abs(scaled))).reshape(HEAD_DIM)
    packed = (code[0::2] | (code[1::2] << 4)).astype(np.uint8)     # element 2i in the LOW nibble
    out = bytearray()
    for g in range(HEAD_DIM // BLOCK):
        out.append(int(sc_out[g]))
        out += packed[g * (BLOCK // 2) : (g + 1) * (BLOCK // 2)].tobytes()
    assert len(out) == 144
    return bytes(out)


def unpack_kv_row(blob: bytes) -> np.ndarray:
    """Inverse of `pack_kv_row`: 144 bytes -> 256 float64 values (E2M1 value * E4M3 scale, no second-level scale)."""
    if len(blob) != (HEAD_DIM // BLOCK) * 9:
        raise ValueError(f"expected {(HEAD_DIM // BLOCK) * 9} bytes (16 groups x 9 B), got {len(blob)}")
    arr = np.frombuffer(blob, np.uint8)
    out = np.empty(HEAD_DIM, np.float64)
    for g in range(HEAD_DIM // BLOCK):
        sc_byte = arr[g * 9]
        codes = np.empty(BLOCK, np.uint8)
        packed = arr[g * 9 + 1 : g * 9 + 9]
        codes[0::2] = packed & NIBBLE_MASK
        codes[1::2] = packed >> 4
        out[g * BLOCK : (g + 1) * BLOCK] = E2M1[codes] * E4M3[np.array([sc_byte], np.uint8)][0]
    return out


def _window_code_bytes(g: np.ndarray, scale: float) -> bytes:
    """16 code bytes for one 16-value group quantised against `scale` (E2M1 value * E4M3 scale).

    Element 2i lands in the low nibble of byte i and element 2i+1 in the high nibble, the same rule the engine KV slot
    layout and `pack_kv_row` use.
    """
    sc = 1.0 if scale == 0.0 else float(scale)
    scaled = np.asarray(g, np.float64) / sc
    code = (((scaled < 0).astype(np.uint8) << 3) | e2m1_encode_magnitude(np.abs(scaled))).astype(np.uint8)
    return (code[0::2] | (code[1::2] << 4)).astype(np.uint8).tobytes()


def _window_block_scale(block_values: np.ndarray) -> float:
    """The E4M3 scale for one 32-value decode-window block: amax over the block / 6, rounded to E4M3FN.

    The block is expanded to FP16 tiles by one scale (`nv4_expand_block` in `fp4_cvt.cuh`: E2M1 value times its E4M3
    scale), so the layout's two scale bytes both carry that one block value. Rounding happens here, at pack time, so a
    decoded value is always exactly E2M1[code] * E4M3[stored scale].

    A 32-value block scale is *not* what the upstream Basalt 64-value NVFP4 packer does; that adapter is still open
    (check N2c, `baseline_64_adapter`). This is the reference packing for the 32-value decode-window layout the harness
    can state from source.
    """
    amax = float(np.abs(oracle.f64(block_values)).max())
    if amax == 0.0:
        return 1.0
    return float(E4M3[np.uint8(e4m3_encode(np.array([amax / 6.0], np.float32))[0])])


def decode_window_row(blob: bytes) -> np.ndarray:
    """Decode the *attention-decode window* layout: 8 blocks of [scale lo, scale hi, 16 code bytes], 32 values per block.

    Byte j of a block carries dim j in its low nibble and dim 16+j in its high nibble, so the block's 16 code bytes cover
    32 consecutive dims of the 256-wide row. Two scale bytes per block: `pack_window_row` writes the block's one scale
    into both, because the block is expanded to FP16 tiles by a single scale. The decoder does not assume they agree -
    a blob from elsewhere may carry two different scales, one per 16-value half - so byte 0 scales dims [0,16) and byte
    1 scales dims [16,32), exactly as the layout states. 8 * 32 = 256 = HEAD_DIM.

    This is the inverse of `pack_window_row`. It is a *fixture* decode of the layout the engine stores; nothing here
    runs the engine's kernel, and `checks.N2c` records that the 64-value Basalt adapter for this layout is still open.
    """
    per_block = 2 + BLOCK
    if len(blob) != WINDOW_BLOCKS * per_block:
        raise ValueError(f"expected {WINDOW_BLOCKS * per_block} bytes (8 blocks x {per_block} B), got {len(blob)}")
    arr = np.frombuffer(blob, np.uint8)
    out = np.empty(HEAD_DIM, np.float64)
    for b in range(WINDOW_BLOCKS):
        base = b * per_block
        scales = E4M3[np.array([arr[base], arr[base + 1]], np.uint8)]
        for half in range(2):
            packed = arr[base + 2 + half * (BLOCK // 2) : base + 2 + (half + 1) * (BLOCK // 2)]
            codes = np.empty(BLOCK, np.uint8)
            codes[0::2] = packed & NIBBLE_MASK           # dim 0, 2, ... 14 of the block
            codes[1::2] = packed >> 4                    # dim 16, 18, ... 30 of the block
            off = b * (BLOCK * 2) + half * BLOCK
            out[off : off + BLOCK] = E2M1[codes] * scales[half]
    return out


def pack_window_row(row: np.ndarray) -> bytes:
    """Inverse of `decode_window_row` (reference packing for fixtures). Row length must be HEAD_DIM.

    Each 32-value block gets one E4M3 scale from its own amax / 6, written into both scale byte positions, and its 32
    values are quantised against that one scale.
    """
    v = oracle.f64(row)
    if v.size != HEAD_DIM:
        raise ValueError(f"a decode-window row is {HEAD_DIM} values, got {v.size}")
    out = bytearray()
    for b in range(WINDOW_BLOCKS):
        block_values = v[b * (BLOCK * 2) : (b + 1) * (BLOCK * 2)]
        scale = _window_block_scale(block_values)
        sc_byte = int(e4m3_encode(np.array([scale], np.float32))[0])
        # re-read the rounded value so the codes and the scale byte describe the same grid
        scale = float(E4M3[np.uint8(sc_byte)])
        out.append(sc_byte)
        out.append(sc_byte)
        out += _window_code_bytes(block_values, scale)
    return bytes(out)


# ------------------------------------------------------------------ group boundaries and tail
@dataclass(frozen=True)
class GroupPlan:
    """How a row of length `n` splits into NVFP4 groups, including the tail."""

    n: int
    group: int = BLOCK
    n_groups: int = 0
    tail_len: int = 0
    tail_group_index: int = -1

    def __post_init__(self):
        n = int(self.n)
        if n < 0:
            raise ValueError("row length must be non-negative")
        g = np.ceil(n / self.group).astype(int) if False else (n + self.group - 1) // self.group
        object.__setattr__(self, "n_groups", g)
        object.__setattr__(self, "tail_len", n - (g - 1) * self.group if g else n)
        object.__setattr__(self, "tail_group_index", g - 1 if g and self.tail_len != self.group else -1)

    @property
    def tail(self) -> bool:
        """True when the last group is partially filled (the tail case)."""
        return self.n_groups > 0 and self.tail_len != self.group

    def slices(self) -> list[tuple[int, int]]:
        out = []
        for g in range(self.n_groups):
            lo = g * self.group
            out.append((lo, min(lo + self.group, self.n)))
        return out


def group_amax(row: np.ndarray, plan: GroupPlan | None = None) -> np.ndarray:
    """Per-group max |x|, with the tail group reduced over its real length only (never over padding)."""
    v = oracle.f64(row).ravel()
    plan = plan or GroupPlan(v.size)
    return np.array([np.abs(v[lo:hi]).max() if hi > lo else 0.0 for lo, hi in plan.slices()], np.float64)


def tail_rule(n: int) -> dict:
    """The declared tail policy for a row of length `n`.

    Repository rule (from `docs/NVFP4_REFERENCE_FORMAT.md`: "Non-multiple-of-16 columns are zero-padded on the right")
    applied to the decode row: a partial last group is zero-padded to 16 before the group amax and the encoding, so the
    padded lanes contribute 0 to the amax and decode back to 0.0. This module never writes padding into the returned
    values, so a round trip through `pack_kv_row`/`unpack_kv_row` is defined only for full-length rows and the partial
    group is exercised by `GroupPlan` and `group_amax` instead.
    """
    plan = GroupPlan(n)
    return {
        "n": int(n),
        "n_groups": int(plan.n_groups),
        "tail_len": int(plan.tail_len),
        "tail_group_index": int(plan.tail_group_index),
        "tail_present": bool(plan.tail),
        "policy": "right_zero_pad_to_group",
        "padded_lanes": int(plan.n_groups * BLOCK - n),
    }


# ------------------------------------------------------------------ decode attention arithmetic model
# The rounding candidates, in declaration order. Held outside the dataclass because `AttnModel` is frozen: a tuple
# class attribute inside a frozen dataclass without a default would be read as a required field.
ATTN_FLAG_FIELDS = ("q16", "p16", "l_from_rounded", "q_hi_lo", "p_hi_lo")


@dataclass(frozen=True)
class AttnModel:
    """Which rounding steps of the engine's `verify_attn<FP4>` path are enabled.

    Every flag is default off, so `AttnModel()` is the unfixed path. The flags name the candidate fixes from
    `docs/phoenix/ATTENTION_PRECISION.md` section "Corrections" (`BASALT_PHX_ATTN_FIX` bits 1, 2 and 4).
    """

    q16: bool = False          # round q to FP16 before K.q          (the current path does this; see `current`)
    p16: bool = False          # round probabilities to FP16 before V^T.P
    l_from_rounded: bool = False   # bit 4: running sum `l` from the rounded probabilities
    q_hi_lo: bool = False      # bit 1 candidate: q = fp16(q) + fp16(q - fp16(q))
    p_hi_lo: bool = False      # bit 2 candidate: P = fp16(p) + fp16(p - fp16(p))
    accumulators: int = 4     # four independent K.q accumulators, added pairwise

    @property
    def name(self) -> str:
        """Comma-separated list of the rounding candidates that are switched on, or "none".

        Defect this property used to have: it filtered `self.__dict__` on truthiness, and `accumulators=4` is truthy by
        default, so the default-off model reported "accumulators" instead of "none" and every model's name carried a
        field that is not a rounding candidate. `name` now lists only the rounding candidates (`ATTN_FLAG_FIELDS`);
        `accumulators` is an *order* property (it stripes the K.q reduction axis) and is reported separately.
        """
        return ",".join(k for k in ATTN_FLAG_FIELDS if getattr(self, k)) or "none"


def _fp16(x: np.ndarray) -> np.ndarray:
    return np.asarray(x, np.float16).astype(np.float64)


def _fp32(x: np.ndarray) -> np.ndarray:
    return np.asarray(x, np.float32).astype(np.float64)


def _pair_split(x: np.ndarray, dt):
    """x_hi = dt(x); x_lo = dt(x - x_hi). The two-term expansion used by the q/P high+low candidates."""
    hi = np.asarray(x, dt).astype(np.float64)
    lo = np.asarray(x - hi, dt).astype(np.float64)
    return hi, lo


def nvfp4_attention(q: np.ndarray, k: np.ndarray, v: np.ndarray, model: AttnModel = AttnModel(),
                    scale: float = SCORE_SCALE, round_to: str = "fp32") -> dict:
    """Model one decode attention call over a selected set of rows.

    `q` [n_q, D], `k` [n_k, D], `v` [n_k, D]; D = HEAD_DIM here. All inputs are decoded values (float64), so the NVFP4
    decode is already exact and contributes no error - which matches the source reading ("the NVFP4 decode to FP16 is
    exact").

    Returns a dict with `out` (the merged, un-rotated output in float64), `scores`, `p`, `l`, and the model flags used.
    """
    q = oracle.f64(q)
    k = oracle.f64(k)
    v = oracle.f64(v)
    if q.shape[-1] != k.shape[-1] or k.shape[-1] != v.shape[-1]:
        raise ValueError(f"q/k/v widths disagree: {q.shape}, {k.shape}, {v.shape}")

    cast = _fp16 if round_to == "fp16" else _fp32 if round_to == "fp32" else (lambda x: x)

    qq = q
    if model.q_hi_lo:
        qh, ql = _pair_split(q, np.float16)
        qq = qh + ql
    elif model.q16:
        qq = _fp16(q)

    # K.q with `model.accumulators` independent accumulators. The tensor-core path keeps four accumulators over the K
    # (reduction) dimension and adds them pairwise. Here the *reduction* dimension D is striped across the accumulators:
    # accumulator a owns the columns t = a, a+n_acc, ... and contributes its partial sum only on those columns, so the
    # pairwise reduction below is exactly ((a0+a1)+(a2+a3)) over the D axis, which is what the MMA does.
    n_acc = max(1, int(model.accumulators))
    n_k = k.shape[0]
    dim = q.shape[1]
    kc = cast(k)
    qc = cast(qq)
    parts = []
    for a in range(n_acc):
        idx = np.arange(a, dim, n_acc)
        if idx.size == 0:
            parts.append(np.zeros((q.shape[0], n_k), np.float64))
            continue
        # each accumulator holds a partial dot over its own stripe of the reduction axis; the others contribute zero
        parts.append((qc[:, idx][:, None, :] * kc[:, idx][None, :, :]).sum(axis=-1))
    acc = parts[0]
    while len(parts) > 1:
        nxt = []
        i = 0
        while i < len(parts):
            if i + 1 < len(parts):
                nxt.append(parts[i] + parts[i + 1])
                i += 2
            else:
                nxt.append(parts[i])
                i += 1
        parts = nxt
    scores = parts[0]

    p = oracle.softmax_f64(scores, axis=-1, scale=scale)
    l = p.sum(axis=-1)
    pv = p
    if model.p_hi_lo:
        ph, pl = _pair_split(p, np.float16)
        pv = ph + pl
    elif model.p16:
        pv = _fp16(p)
    if model.l_from_rounded:
        l = pv.sum(axis=-1)
    # V^T.P in float32 (the accumulator precision), then the normalisation by the running sum `l`.
    # p is [n_q, n_k] and v is [n_k, D], so the contraction is over n_k: out[i] = sum_j p[i, j] v[j].
    out = pv @ cast(v) / np.where(l > 0, l, 1.0)[..., None]
    return {"out": out, "scores": scores, "p": p, "l": l, "model": model.name, "round_to": round_to}


def _hadamard(n: int) -> np.ndarray:
    """The n x n Hadamard matrix (unnormalised, Sylvester construction): H H = n I."""
    h = np.ones((1, 1), np.float64)
    while h.shape[0] < n:
        h = np.block([[h, h], [h, -h]])
    return h


def fwht256_forward(x: np.ndarray) -> np.ndarray:
    """The 256-point Walsh-Hadamard transform over the last axis, unnormalised (`x @ H`)."""
    x = oracle.f64(x)
    if x.shape[-1] != 256:
        raise ValueError(f"fwht256 expects a last axis of 256, got {x.shape[-1]}")
    return x @ _hadamard(256)


def fwht256_inverse(x: np.ndarray) -> np.ndarray:
    """The normalised inverse of `fwht256_forward`: `x @ H / 256`.

    The engine applies the transform in FP32 to turn the rotated output back; here it is float64. H is symmetric and
    H H = 256 I, so the inverse of the unnormalised transform is the transform scaled by 1/256 - which is what this
    function returns, and `fwht256_forward(fwht256_inverse(x)) == x`.
    """
    return fwht256_forward(x) / 256.0

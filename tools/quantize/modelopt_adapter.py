"""ModelOpt adapter for the non-expert FP8 and MXFP8 weight quantization of R2 to R4 (IGNITION section 9). CPU only.

What this is: a NumPy implementation of ModelOpt's weight-only FP8 (per-tensor amax/448) and MXFP8 (E4M3 elements, E8M0 power-of-two
scale per 32, `scale = 2^ceil(log2(amax/448))`) quantizers, transcribed from the vendored sources of the two pinned commits
(recon/raw/modelopt/<commit>/modelopt/torch/quantization/qtensor/{mxfp8,fp8}_tensor.py), plus a planner that applies a precision
manifest to the checkpoint's tensors and refuses to touch routed experts.

What this is not: ModelOpt itself. torch and ModelOpt are not installed here and nothing in this module executes ModelOpt code.
Agreement with ModelOpt rests on (1) the vendored files being byte-identical to the pinned commits (SHA-256 checked below), (2) the
two pinned commits having identical MXFP8 and FP8 tensor sources (checked), and (3) the transcription's tests. Activation
(input) scales need calibration data and a GPU forward pass, and are NOT produced here.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
from dataclasses import dataclass
from typing import Iterable, Mapping

import ml_dtypes
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
VENDOR = ROOT / "recon" / "raw" / "modelopt"
COMMITS = {"release_0.48.0": "e2f328a19de789e73b91aca2908042388cf6d496", "radixark_dev": "56e8d564db99ef02b7a8caf672c13e026a59ee4b"}
FILES = ("modelopt/torch/quantization/qtensor/mxfp8_tensor.py", "modelopt/torch/quantization/qtensor/fp8_tensor.py")
VENDORED_MANIFEST = ROOT / "pins" / "manifests" / "modelopt_vendored.sha256"   # "<sha256>  <commit>/<path>" for every vendored file
E4M3_MAX = 448.0
BLOCK = 32
QUANTIZED_FORMATS = ("fp8_e4m3", "mxfp8")
NEVER_QUANTIZED_GROUPS = ("routed_experts",)           # RadixArk's calibrated NVFP4 experts: untouched, whatever the policy says


class AdapterError(RuntimeError):
    pass


def vendored_path(commit: str, rel: str) -> pathlib.Path:
    return VENDOR / commit / rel


def fetch_vendored() -> list[str]:
    """Download the vendored files from raw.githubusercontent.com at the pinned commits and verify each against
    pins/manifests/modelopt_vendored.sha256. recon/raw is git-ignored, so a fresh clone runs this first."""
    import urllib.request  # noqa: PLC0415
    got = []
    for line in VENDORED_MANIFEST.read_text().splitlines():
        h, rel = line.split("  ", 1)
        commit, path = rel.split("/", 1)
        dest = VENDOR / rel
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = urllib.request.urlopen(f"https://raw.githubusercontent.com/NVIDIA/Model-Optimizer/{commit}/{path}", timeout=60).read()
            if hashlib.sha256(data).hexdigest() != h:
                raise AdapterError(f"{rel}: downloaded content does not match the recorded SHA-256")
            dest.write_bytes(data)
            got.append(rel)
    return got


def verify_vendored_sources() -> dict:
    """Check the vendored sources exist, that both pinned commits carry the same MXFP8 and FP8 tensor code, and that the
    transcribed constants and expressions are present in them."""
    out = {"files": {}, "identical_between_commits": {}, "constructs_present": {}}
    need = {FILES[0]: ["E4M3_MAX = torch.finfo(torch.float8_e4m3fn).max", "BLOCK_SIZE = 32", "torch.ceil(log2_descale)", "cls.E4M3_MAX",
                       "torch.exp2(127 - weights_scaling_factor.float())", "torch.clamp(scaled_weight, min=-cls.E4M3_MAX, max=cls.E4M3_MAX)",
                       "scaled_weight.to(torch.float8_e4m3fn)", "min=-127, max=127"],
            FILES[1]: ["scales = amax / 448.0", "(input / expanded_scales).to(torch.float8_e4m3fn)"]}
    for rel in FILES:
        texts = {}
        for label, c in COMMITS.items():
            p = vendored_path(c, rel)
            if not p.exists():
                raise AdapterError(f"vendored source missing: {p} (run `python3 tools/quantize/modelopt_adapter.py fetch`)")
            texts[c] = p.read_bytes()
            out["files"][f"{c[:8]}:{rel.rsplit('/', 1)[-1]}"] = hashlib.sha256(texts[c]).hexdigest()
        out["identical_between_commits"][rel] = len(set(texts.values())) == 1
        for c, t in texts.items():
            miss = [s for s in need[rel] if s.encode() not in t]
            out["constructs_present"][f"{c[:8]}:{rel.rsplit('/', 1)[-1]}"] = miss
    recorded = {}
    for line in VENDORED_MANIFEST.read_text().splitlines():
        h, rel = line.split("  ", 1)
        recorded[rel] = h
    out["manifest_mismatches"] = sorted(r for r, h in recorded.items() if not (VENDOR / r).exists() or hashlib.sha256((VENDOR / r).read_bytes()).hexdigest() != h)
    out["ok"] = (all(out["identical_between_commits"].values()) and not any(out["constructs_present"].values())
                 and not out["manifest_mismatches"] and len(recorded) >= 4)
    return out


# ------------------------------------------------------------------------------------------------ quantizers
def mxfp8_scale_exponent(w: np.ndarray) -> np.ndarray:
    """Biased E8M0 exponent per 32-block of the last axis (ModelOpt `_compute_e8m0_exponent` + 127)."""
    w = np.asarray(w, np.float32)
    if w.shape[-1] % BLOCK:
        raise AdapterError(f"inner dimension {w.shape[-1]} is not a multiple of {BLOCK}")
    amax = np.abs(w.reshape(*w.shape[:-1], -1, BLOCK)).max(axis=-1)
    descale = (amax / np.float32(E4M3_MAX)).astype(np.float32)
    with np.errstate(divide="ignore"):
        log2 = np.where(descale > 0, np.log2(descale.astype(np.float32)), np.float32(-127.0)).astype(np.float32)
    return (np.clip(np.ceil(log2), -127, 127) + 127).astype(np.uint8)


def mxfp8_quantize(w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(codes as float8_e4m3fn bytes [same shape], E8M0 scale uint8 [..., in/32])."""
    w = np.asarray(w, np.float32)
    s = mxfp8_scale_exponent(w)
    factor = np.exp2(np.float32(127) - s.astype(np.float32)).astype(np.float32)
    scaled = w.reshape(*w.shape[:-1], -1, BLOCK) * factor[..., None]
    scaled = np.clip(scaled, -E4M3_MAX, E4M3_MAX)
    return scaled.astype(ml_dtypes.float8_e4m3fn).reshape(w.shape).view(np.uint8), s


def mxfp8_dequantize(codes: np.ndarray, scale: np.ndarray) -> np.ndarray:
    q = codes.view(ml_dtypes.float8_e4m3fn).astype(np.float32).reshape(*codes.shape[:-1], -1, BLOCK)
    return (q * np.exp2(scale.astype(np.float32) - np.float32(127))[..., None]).reshape(codes.shape).astype(np.float32)


def fp8_quantize(w: np.ndarray) -> tuple[np.ndarray, np.float32]:
    """Per-tensor FP8: scale = amax / 448 (FP8QTensor.quantize with no block sizes), codes = (w / scale) cast to E4M3."""
    w = np.asarray(w, np.float32)
    amax = np.float32(np.abs(w).max())
    scale = np.float32(amax / np.float32(448.0))
    if scale == 0:
        raise AdapterError("all-zero tensor: ModelOpt divides by a zero scale; the adapter refuses instead of writing NaNs")
    return (w / scale).astype(np.float32).astype(ml_dtypes.float8_e4m3fn).view(np.uint8), scale


def fp8_dequantize(codes: np.ndarray, scale: np.float32) -> np.ndarray:
    return (codes.view(ml_dtypes.float8_e4m3fn).astype(np.float32) * np.float32(scale)).astype(np.float32)


def rel_l2(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    return float(np.linalg.norm(a - b) / np.linalg.norm(a))


# ------------------------------------------------------------------------------------------------ planning
@dataclass(frozen=True)
class PlannedTensor:
    name: str
    group: str
    fmt: str                       # fp8_e4m3 | mxfp8
    shape: tuple
    reason: str = ""


def plan(tensors: Mapping[str, Mapping], manifest) -> tuple[list[PlannedTensor], dict]:
    """Which tensors a manifest asks to quantize, and why the rest are left alone. `tensors`: name -> {dtype, shape}.
    Raises if the manifest would quantize a routed expert. MXFP8 tensors whose inner dimension is not a multiple of 32 are skipped with a reason."""
    from foxfire_quantize.manifest import group_of  # noqa: PLC0415
    fmt_of = {g.group: g for g in manifest.groups}
    planned, skipped = [], {}
    for name in sorted(tensors):
        t = tensors[name]
        base = re.sub(r"_scale(_2)?$", "", name)
        g = group_of(base)
        spec = fmt_of.get(g)
        if spec is None:
            skipped[name] = "group not in manifest"
            continue
        if g in NEVER_QUANTIZED_GROUPS:
            if spec.format not in ("passthrough", "nvfp4"):
                raise AdapterError(f"manifest {manifest.policy}: group {g} must stay as RadixArk calibrated it, got {spec.format!r}")
            skipped[name] = "routed expert, preserved"
            continue
        if spec.format not in QUANTIZED_FORMATS:
            skipped[name] = f"format {spec.format}"
            continue
        if t["dtype"] not in ("BF16", "F32", "F16") or len(t["shape"]) < 2:
            skipped[name] = f"dtype {t['dtype']} / rank {len(t['shape'])} is not a quantizable weight"
            continue
        if spec.format == "mxfp8" and t["shape"][-1] % BLOCK:
            skipped[name] = f"inner dimension {t['shape'][-1]} is not a multiple of {BLOCK}: kept in its source dtype (e.g. the GDN conv1d kernel)"
            continue
        planned.append(PlannedTensor(name, g, spec.format, tuple(t["shape"])))
    return planned, skipped


def apply(plan_items: Iterable[PlannedTensor], read, ) -> Iterable[tuple[PlannedTensor, dict[str, np.ndarray], float]]:
    """Quantize each planned tensor. `read(name) -> float32 ndarray`. Yields (item, output tensors, relative L2 error)."""
    for it in plan_items:
        w = read(it.name)
        if it.fmt == "mxfp8":
            codes, s = mxfp8_quantize(w)
            out = {it.name: codes, it.name + "_scale": s}
            err = rel_l2(w, mxfp8_dequantize(codes, s))
        else:
            codes, sc = fp8_quantize(w)
            out = {it.name: codes, it.name + "_scale": np.array(sc, np.float32)}
            err = rel_l2(w, fp8_dequantize(codes, sc))
        yield it, out, err


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["fetch"]:
        print("fetched:", fetch_vendored())
    print(json.dumps(verify_vendored_sources(), indent=1)[:1500])

#!/usr/bin/env python3
"""CPU reference for the activation-precision change behind TENSORFIRE: Y = W_nvfp4 * A with A kept exact, quantised to INT8
(what MMQ does) or quantised to NVFP4 (what prefill::fp4 does). Weights are NVFP4 in both paths and are decoded exactly, so
the only difference between the three results is the activation format. Built on tools/quantize/nvfp4_ref.py.

Activation formats
  int8_row   one scale per token row: s = amax/127, q = round(a/s) in [-127, 127]  (the task's reference form)
  q8_1       one scale per 32 values, the block_q8_1 the MMQ kernels read (the engine's actual INT8 form)
  nvfp4_row  nvfp4_ref.quantize per token row: global scale s2 = amax/(6*448), UE4M3 block scale per 16 values, E2M1 codes
             (the layout of prefill::fp4::quantize_tokens: per-token FP32 global scale plus 16-wide scale blocks)
Shapes (Qwen4-35B-A3B expert): gate-up W [1024, 2048] (gate and up, 512 rows each), down W [2048, 512]; M tokens per expert.

    fp4_act_error.py [--out results/wildfire/fp4_act_error.json] [--real CHECKPOINT_DIR] [--seed N]
"""
from __future__ import annotations
import argparse
import json
import pathlib
import struct
import sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "quantize"))
import nvfp4_ref as nv  # noqa: E402

M_VALUES = (1, 2, 4, 8, 16, 32, 64, 128)
SHAPES = {"gate_up": (1024, 2048), "down": (2048, 512)}   # W [rows, K]
FORMATS = ("int8_row", "q8_1", "nvfp4_row")


def act_int8_row(a: np.ndarray) -> np.ndarray:
    a = np.asarray(a, np.float64)
    amax = np.abs(a).max(axis=1, keepdims=True)
    s = np.where(amax > 0, amax / 127.0, 1.0)
    return np.clip(np.rint(a / s), -127, 127) * s


def act_q8_1(a: np.ndarray) -> np.ndarray:
    a = np.asarray(a, np.float64)
    m, k = a.shape
    b = a.reshape(m, k // 32, 32)
    amax = np.abs(b).max(axis=2, keepdims=True)
    s = np.where(amax > 0, amax / 127.0, 1.0)
    return (np.clip(np.rint(b / s), -127, 127) * s).reshape(m, k)


def act_nvfp4_row(a: np.ndarray) -> np.ndarray:
    a = np.asarray(a, np.float32)
    return np.stack([nv.dequantize(nv.quantize(row[None, :]))[0] for row in a]).astype(np.float64)


QUANTIZERS = {"int8_row": act_int8_row, "q8_1": act_q8_1, "nvfp4_row": act_nvfp4_row}


def synthetic_acts(kind: str, m: int, k: int, rng: np.random.Generator) -> np.ndarray:
    """gauss: N(0,1). outlier: N(0,1) with 0.5% of channels scaled by 30 (the heavy-tail shape of transformer hidden states).
    heavy: Student-t with 3 degrees of freedom."""
    if kind == "gauss":
        return rng.standard_normal((m, k))
    if kind == "heavy":
        return rng.standard_t(3, (m, k))
    if kind == "outlier":
        a = rng.standard_normal((m, k))
        hot = rng.choice(k, max(1, k // 200), replace=False)
        a[:, hot] *= 30.0
        return a
    raise ValueError(kind)


def synthetic_weight(shape: tuple[int, int], rng: np.random.Generator) -> np.ndarray:
    return nv.dequantize(nv.quantize((rng.standard_normal(shape) * 0.02).astype(np.float32))).astype(np.float64)


def rel_l2(ref: np.ndarray, got: np.ndarray) -> float:
    n = np.linalg.norm(ref)
    return float(np.linalg.norm(got - ref) / n) if n > 0 else 0.0


def measure(w: np.ndarray, acts: np.ndarray) -> dict:
    """Relative L2 and max-abs error (relative to the largest |Y|) of Y = A W^T for each activation format."""
    y = acts @ w.T
    out = {}
    for fmt in FORMATS:
        yq = QUANTIZERS[fmt](acts) @ w.T
        out[fmt] = {"rel_l2": rel_l2(y, yq), "max_abs_rel": float(np.abs(yq - y).max() / np.abs(y).max())}
    return out


def _read_header(path: pathlib.Path) -> tuple[dict, int]:
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        return json.loads(f.read(n)), 8 + n


def _tensor(root: pathlib.Path, index: dict, name: str) -> np.ndarray:
    path = root / index[name]
    hdr, base = _read_header(path)
    t = hdr[name]
    lo, hi = t["data_offsets"]
    with open(path, "rb") as f:
        f.seek(base + lo)
        raw = f.read(hi - lo)
    dt = {"U8": np.uint8, "F8_E4M3": np.uint8, "F32": np.float32}[t["dtype"]]
    return np.frombuffer(raw, dt).reshape(t["shape"])


def real_expert(root: pathlib.Path, layer: int, expert: int) -> dict[str, np.ndarray] | None:
    """Decoded NVFP4 weights of one expert: gate_up (gate rows then up rows) and down. None if the checkpoint is absent."""
    idx = root / "model.safetensors.index.json"
    if not idx.exists():
        return None
    wm = json.loads(idx.read_text())["weight_map"]
    p = f"model.language_model.layers.{layer}.mlp.experts.{expert}."
    dec = {}
    for proj in ("gate_proj", "up_proj", "down_proj"):
        packed = _tensor(root, wm, p + proj + ".weight")
        sc = _tensor(root, wm, p + proj + ".weight_scale")
        s2 = float(_tensor(root, wm, p + proj + ".weight_scale_2"))
        dec[proj] = nv.dequantize_arrays(packed, sc, s2, (packed.shape[0], packed.shape[1] * 2)).astype(np.float64)
    return {"gate_up": np.vstack([dec["gate_proj"], dec["up_proj"]]), "down": dec["down_proj"]}


def run(seed: int = 20260101, real_root: pathlib.Path | None = None) -> dict:
    rng = np.random.default_rng(seed)
    res = {"seed": seed, "m_values": list(M_VALUES), "formats": list(FORMATS), "synthetic": {}, "real": None}
    for shape_name, shape in SHAPES.items():
        w = synthetic_weight(shape, rng)
        for kind in ("gauss", "outlier", "heavy"):
            res["synthetic"][f"{shape_name}/{kind}"] = {str(m): measure(w, synthetic_acts(kind, m, shape[1], rng)) for m in M_VALUES}
    if real_root is not None:
        ex = real_expert(real_root, 1, 0)
        if ex is not None:
            res["real"] = {"source": "layer 1 expert 0, weights from the checkpoint; activations synthetic outlier", "shapes": {}}
            for shape_name, w in ex.items():
                res["real"]["shapes"][shape_name] = {
                    str(m): measure(w, synthetic_acts("outlier", m, w.shape[1], rng)) for m in M_VALUES}
    return res


def summarize(res: dict) -> dict:
    """Mean over M of rel_l2 per (shape/kind, format): the table the report quotes."""
    out = {}
    for key, per_m in res["synthetic"].items():
        out[key] = {f: float(np.mean([per_m[str(m)][f]["rel_l2"] for m in M_VALUES])) for f in FORMATS}
    if res["real"]:
        for key, per_m in res["real"]["shapes"].items():
            out[f"real/{key}"] = {f: float(np.mean([per_m[str(m)][f]["rel_l2"] for m in M_VALUES])) for f in FORMATS}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "results" / "wildfire" / "fp4_act_error.json"))
    ap.add_argument("--real", default=None, help="checkpoint directory (model.safetensors.index.json) for real expert weights")
    ap.add_argument("--seed", type=int, default=20260101)
    a = ap.parse_args()
    res = run(a.seed, pathlib.Path(a.real) if a.real else None)
    res["mean_rel_l2"] = summarize(res)
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    for k, v in res["mean_rel_l2"].items():
        print(f"{k:22s} " + "  ".join(f"{f}={v[f]:.4f}" for f in FORMATS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

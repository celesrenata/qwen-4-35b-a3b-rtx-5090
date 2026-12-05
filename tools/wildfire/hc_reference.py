#!/usr/bin/env python3
"""HC-FIRE numerical references, CPU only (numpy). Reads HC tensors from a pack, runs nothing on a GPU.

1. `read_ref`: the hyper-connection read contract in float64, written from the comments and code of hc8_gr.cu (norm, down, up kernels):
     R'[c]   = R[c] + bo_prev * 2 sigmoid(inj_prev[c] / hc)          (when apply; else R' = R)
     rs[c]   = 1 / sqrt(mean_i R'[c,i]^2 + eps)
     xn[c,i] = R'[c,i] * w_norm[c*n + i] * rs[c]
     lo[k]   = silu((Wd[k] . xn_flat) / hc),  k < lr          inject[c] = Wi[c] . xn_flat
     mixed[d]= mean_c xn[c,d] * sigmoid(Wu[c*n + d] . lo)
   Each token is independent, so a token's values do not depend on the window width T.
2. `quantize8`: the 8-bit copy rule of the engine's `hc8` pack section (tools/convert/hc8.py): per 32 consecutive values of a row,
   s = f16(absmax / 127) (fp32 arithmetic), q = clip(rint(w / s), -127, 127), 0 where s = 0. Dequantized weight = q * f32(s).
3. `check`: on real tensors of a pack, (a) reproduces the stored `hc8` copy of each matrix bit for bit, and (b) bounds the output change of
   the contract when the 8-bit copy replaces the bf16 matrix, on synthetic activations of the real shape (real activations are not
   available on the CPU; the activation scale is a stated assumption).
Evidence class: CPU float64 and numpy, on real weights. CUDA bit-exactness and timing are Campaign O cells.
    python3 tools/wildfire/hc_reference.py check PACK [--layers 0,19,39] [--tokens 4] [--seed 0] [--out FILE]
"""
from __future__ import annotations
import argparse
import json
import pathlib
import struct
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pack_equiv  # noqa: E402

G8 = 32


def bf16_to_f32(u16: np.ndarray) -> np.ndarray:
    return (u16.astype(np.uint32) << 16).view(np.float32)


def quantize8(w_bf16: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(q int8 [rows, cols], s float16 [rows, cols/32]) of a bf16 matrix given as uint16."""
    rows, cols = w_bf16.shape
    if cols % G8:
        raise ValueError(f"{cols} columns are not whole groups of {G8}")
    x = bf16_to_f32(w_bf16).reshape(rows, cols // G8, G8)
    amax = np.abs(x).max(axis=2)
    with np.errstate(over="ignore"):
        h = (amax / np.float32(127.0)).astype(np.float16)
    s = h.astype(np.float32)[:, :, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        v = np.clip(np.rint(x / s), np.float32(-127.0), np.float32(127.0))
    q = np.where(s > 0, v, np.float32(0.0)).astype(np.int8)
    return q.reshape(rows, cols), h


def dequant8(q: np.ndarray, h: np.ndarray) -> np.ndarray:
    rows, cols = q.shape
    return (q.astype(np.float64).reshape(rows, cols // G8, G8) * h.astype(np.float32).astype(np.float64)[:, :, None]).reshape(rows, cols)


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def read_ref(R, w_norm, Wd, Wu, Wi=None, hc=4, eps=1e-6, bo_prev=None, inj_prev=None) -> dict:
    """R [T, hc, n]; w_norm [hc*n]; Wd [lr, hc*n]; Wu [hc*n, lr]; Wi [hc, hc*n] or None; bo_prev [T, n]; inj_prev [T, hc]. float64 throughout."""
    R = np.asarray(R, dtype=np.float64)
    T, h, n = R.shape
    assert h == hc
    if bo_prev is not None:
        w = 2.0 * _sigmoid(np.asarray(inj_prev, dtype=np.float64) / hc)              # [T, hc]
        Rp = R + np.asarray(bo_prev, dtype=np.float64)[:, None, :] * w[:, :, None]
    else:
        Rp = R
    rs = 1.0 / np.sqrt((Rp * Rp).mean(axis=2) + eps)                                  # [T, hc]
    xn = Rp * np.asarray(w_norm, dtype=np.float64).reshape(1, hc, n) * rs[:, :, None]  # [T, hc, n]
    flat = xn.reshape(T, hc * n)
    z = flat @ np.asarray(Wd, dtype=np.float64).T / hc                                # [T, lr]
    lo = z / (1.0 + np.exp(-z))
    out = {"R": Rp, "rs": rs, "lo": lo}
    if Wi is not None:
        out["inject"] = flat @ np.asarray(Wi, dtype=np.float64).T                     # [T, hc]
    up = lo @ np.asarray(Wu, dtype=np.float64).T                                      # [T, hc*n], row c*n + d
    out["mixed"] = (xn * _sigmoid(up.reshape(T, hc, n))).sum(axis=1) / hc             # [T, n]
    return out


# ---- reading tensors from a pack ----
def _dense_index(path: str):
    t = pack_equiv.read_table(path)
    e = t["dense.index"]
    with open(path, "rb") as f:
        f.seek(e["offset"])
        text = f.read(e["bytes"]).decode()
    rows = {}
    for line in text.splitlines():
        if line and not line.startswith("#"):
            p = line.split()
            rows[p[0]] = {"kind": int(p[2]), "off": int(p[3]), "bytes": int(p[4]), "cols": int(p[7]), "rows": int(p[8])}
    return t, rows


def read_tensor(path: str, table: dict, index: dict, name: str) -> np.ndarray:
    r = index[name]
    with open(path, "rb") as f:
        f.seek(table["dense"]["offset"] + r["off"])
        raw = f.read(r["bytes"])
    if r["kind"] == 4:                       # bf16
        a = np.frombuffer(raw, dtype="<u2")
    elif r["kind"] == 2:                     # f32
        return np.frombuffer(raw, dtype="<f4")
    else:
        raise ValueError(f"{name}: dense kind {r['kind']}")
    return a.reshape(r["rows"], r["cols"]) if r["rows"] else a


def read_hc8_entry(path: str, table: dict, name: str):
    """(rows, cols, srow, q int8 [rows, cols], s uint16 [rows, srow]) of one stored copy."""
    base = table["hc8"]["offset"]
    with open(path, "rb") as f:
        f.seek(base)
        magic, version, n = struct.unpack("<8sII", f.read(16))
        if magic != b"BASALTH8" or version != 1:
            raise ValueError("bad hc8 section")
        f.seek(base)
        head = f.read(16 + n * 160)
        for i in range(n):
            nm, rows, cols, srow, _r, off, nb = struct.unpack_from("<128sIIIIQQ", head, 16 + i * 160)
            if nm.rstrip(b"\0").decode() == name:
                f.seek(base + off)
                blob = f.read(nb)
                q = np.frombuffer(blob, dtype=np.int8, count=rows * cols).reshape(rows, cols)
                s = np.frombuffer(blob, dtype="<u2", offset=rows * cols).reshape(rows, srow)
                return rows, cols, srow, q, s
    raise KeyError(name)


def check_layer(path, table, index, layer, half, tokens, seed, hc=4, n=2048, eps=1e-6, act_scale=1.0) -> dict:
    p = f"blk.{layer}.hc_{half}_" if layer is not None else "output_hc_"
    names = {k: p + f"{k}.weight" for k in ("down", "up", "inject", "norm")}
    res: dict = {"layer": layer, "half": half, "copies": {}}
    deq, bf = {}, {}
    for k in ("down", "up", "inject"):
        if names[k] not in index:
            continue
        w = read_tensor(path, table, index, names[k])
        q, h = quantize8(w)
        rows, cols, srow, sq, ss = read_hc8_entry(path, table, names[k])
        res["copies"][k] = {"shape": [rows, cols], "q_equal": bool(np.array_equal(q, sq)),
                            "scales_equal": bool(np.array_equal(h.view(np.uint16), ss[:, : cols // G8])),
                            "scale_padding_zero": bool(not ss[:, cols // G8:].any())}
        deq[k], bf[k] = dequant8(q, h), bf16_to_f32(w).astype(np.float64)
    wn = read_tensor(path, table, index, names["norm"]).astype(np.float64)
    rng = np.random.default_rng(seed)
    R = rng.standard_normal((tokens, hc, n)) * act_scale
    a = read_ref(R, wn, bf["down"], bf["up"], bf.get("inject"), hc, eps)
    b = read_ref(R, wn, deq["down"], deq["up"], deq.get("inject"), hc, eps)
    err = {}
    for k in ("lo", "mixed", "inject"):
        if k in a:
            d = np.abs(a[k] - b[k])
            err[k] = {"max_abs": float(d.max()), "max_ref": float(np.abs(a[k]).max()), "rel_l2": float(np.linalg.norm(a[k] - b[k]) / np.linalg.norm(a[k]))}
    res["contract_error_8bit_vs_bf16"] = err
    return res


def check(path: str, layers: list[int], tokens: int = 4, seed: int = 0) -> dict:
    table, index = _dense_index(path)
    out = {"pack": path, "pack_header_sections": len(table), "tokens": tokens, "seed": seed, "eps": 1e-6, "hc": 4, "n": 2048,
           "activations": "synthetic N(0,1) of the real shape; real activations are not available on the CPU", "cells": []}
    for l in layers:
        for half in ("attn", "ffn"):
            out["cells"].append(check_layer(path, table, index, l, half, tokens, seed))
    out["cells"].append(check_layer(path, table, index, None, "output", tokens, seed))
    out["all_copies_bit_equal"] = all(c["q_equal"] and c["scales_equal"] and c["scale_padding_zero"] for cell in out["cells"] for c in cell["copies"].values())
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check"])
    ap.add_argument("pack")
    ap.add_argument("--layers", default="0,19,39")
    ap.add_argument("--tokens", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    r = check(a.pack, [int(x) for x in a.layers.split(",")], a.tokens, a.seed)
    text = json.dumps(r, indent=1, sort_keys=True)
    if a.out:
        pathlib.Path(a.out).write_text(text + "\n")
    print(text)
    return 0 if r["all_copies_bit_equal"] else 1


if __name__ == "__main__":
    sys.exit(main())

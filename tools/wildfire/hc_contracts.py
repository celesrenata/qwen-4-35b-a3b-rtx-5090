#!/usr/bin/env python3
"""Emulated-arithmetic models of the two hyper-connection read contracts on the real pack's hc tensors (CPU, numpy). Nothing runs on a GPU.

  CONTROL (53aa09a6, src/models/qwen4exp/kernels/hc8_gr.cu, three kernels): fp32 activations x int8 weights.
    norm: R' = fma(bo, w, R) with w = 2 / (1 + expf(-inj / hc)); rs = rsqrtf(sum(R'^2) / n + eps)
    down: wq = q * w_norm (fp32 product), group dot over 32 values = sequential fmaf(wq, R', d) (R' is the UN-normalised row),
          acc = fmaf(sc * rs, d, acc) per group, lo = x / (1 + expf(-x)) with x = acc / hc;  inject likewise (no activation)
    up:   chunks of 4 values: v = q0*l0, fmaf q1..q3; part = fmaf(sc, v, part) per chunk; mixed = sum_c fmaf(xn, 1 / (1 + expf(-part)), .)
          with xn = R' * w_norm * rs, divided by hc.
  UPSTREAM (bd262913, hc_fused.cu variant 1 / hc_fused_a3b.cu, one persistent kernel, built WITHOUT fast math, `__expf` in sigmoidf_):
    up (hc_up_main_mma8, read in full): int8 weights -> exact f16; the activation lo is split into an f16 hi part and an f16 lo part
          (hi = f16(x), lo = f16(x - hi)), two f16 mma.sync per 16 values (m16n8k16, fp32 accumulate) into separate hi and lo chains per
          group of 32; acc = fmaf(scale, gh + gl, acc) over the groups in order; sigmoid = 1 / (1 + __expf(-x)).
    down (cn items): NOT read to the bottom here: modelled as xn = R' * w_norm * rs in fp32 then the same group-of-32 sequential fma
          dot with the int8 weights and the group scale (the header says "the same operations as fused_gr_read_multi on the 8-bit copies"
          and that the item forms R' and x itself). The accumulation order inside a CTA is an assumption.
  Not emulated in either model (stated, not hidden): the order of cross-lane/cross-warp reductions (the sum over groups is taken in float64
  and rounded to fp32 once), the 2-ulp error of the hardware rsqrt, __expf's ex2.approx error beyond the float32 rounding of x * log2(e)
  (modelled as float32 exp2(fl32(x * fl32(log2 e)))), tensor-core accumulation truncation (modelled as exact within an mma step).
  Oracle: float64 on the bf16 source weights (`oracle_bf16`), and float64 on the dequantised int8 copies (`oracle_int8`), which separates the weights'
  8-bit rounding (shared by both contracts) from the arithmetic.
Activations are SYNTHETIC (N(0,1) x scale at the real shape): a bound on arithmetic differences, not the production error. The row normalisation
removes the scale except through eps (1e-6), so the scale is a minor parameter. Evidence class: source-derived model, CPU float64/float32.
    python3 tools/wildfire/hc_contracts.py PACK [--layers 0,19,39] [--tokens 4] [--seed 0] [--out FILE]"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import hc_reference as hr  # noqa: E402

G8 = 32
LOG2E = np.float32(1.4426950408889634)


def fl32(x):
    return np.asarray(x, dtype=np.float64).astype(np.float32)


def fma32(a, b, c):
    """fmaf: the product and the sum are rounded once (float64 holds an fp32 x fp32 product exactly)."""
    return (np.asarray(a, np.float64) * np.asarray(b, np.float64) + np.asarray(c, np.float64)).astype(np.float32)


def expf_acc(x):
    return np.exp(np.asarray(x, dtype=np.float32))


def expf_fast(x):
    """__expf: ex2.approx(x * log2 e); the multiplication is rounded to fp32 (the dominant term of its error)."""
    return fl32(np.exp2(np.asarray(fl32(np.asarray(x, np.float32) * LOG2E), np.float64)))


def f16(x):
    return np.asarray(x, np.float32).astype(np.float16).astype(np.float32)


def split_hi_lo(x):
    """The activation as f16 hi + f16 lo (hc_fused.cu split_f16)."""
    x = np.asarray(x, np.float32)
    hi = f16(x)
    return hi, f16(x - hi)


def prep_weights(w_bf16):
    """(q int8 [rows, cols], scale float32 [rows, cols/32]) of a bf16 matrix (uint16)."""
    q, h = hr.quantize8(w_bf16)
    return q, h.astype(np.float32)


def _norm(R, wn, hc, eps, bo, inj, expf):
    R = np.asarray(R, np.float32)
    if bo is not None:
        w = fl32(2.0 / (1.0 + np.asarray(expf(-np.asarray(inj, np.float32) / np.float32(hc)), np.float64)))   # [T, hc]
        Rp = fma32(bo[:, None, :], w[:, :, None], R)
    else:
        Rp = R
    n = R.shape[2]
    ss = (Rp.astype(np.float64) ** 2).sum(axis=2)
    rs = fl32(1.0 / np.sqrt(fl32(ss / n) .astype(np.float64) + eps))
    return Rp, rs


def _group_dot(q, x):
    """q int8 [rows, cols], x float32 [T, cols] -> [T, rows, cols/32] group dots, fp32 sequential fma over each group's 32 values."""
    rows, cols = q.shape
    G = cols // G8
    qf = q.reshape(rows, G, G8).astype(np.float32)
    xf = np.asarray(x, np.float32).reshape(x.shape[0], G, G8)
    d = np.zeros((x.shape[0], rows, G), np.float32)
    for j in range(G8):
        d = fma32(qf[None, :, :, j], xf[:, None, :, j], d)
    return d


def _down_control(Rp, rs, wn, q, sc, hc, n):
    """lo/inject accumulators of hc8_gr's down kernel for every row of q (down rows then inject rows)."""
    T = Rp.shape[0]
    wq = fl32(q.astype(np.float64) * np.asarray(wn, np.float64)[None, :])                 # [rows, hc*n], q * w_norm in fp32
    G = wq.shape[1] // G8
    # d = sequential fmaf(wq, R', d) per group: here wq is already fp32 (not int8), so the dot runs on it directly
    d = np.zeros((T, wq.shape[0], G), np.float32)
    wg = wq.reshape(wq.shape[0], G, G8)
    xg = Rp.reshape(T, G, G8)
    for j in range(G8):
        d = fma32(wg[None, :, :, j], xg[:, None, :, j], d)
    cs = np.repeat(np.arange(hc), n // G8)                                                # stream of each group
    term = fl32(sc[None, :, :].astype(np.float64) * rs[:, cs][:, None, :])               # sc * rs, fp32
    return fl32((term.astype(np.float64) * d.astype(np.float64)).sum(axis=2))            # [T, rows]


def _down_upstream(Rp, rs, wn, q, sc, hc, n):
    T = Rp.shape[0]
    xn = fl32(fl32(Rp * np.asarray(wn, np.float32).reshape(1, hc, n)).astype(np.float64) * rs[:, :, None])
    d = _group_dot(q, xn.reshape(T, hc * n))
    return fl32((sc[None, :, :].astype(np.float64) * d.astype(np.float64)).sum(axis=2))


def _finish_lo(acc, lr, hc, expf):
    x = fl32(acc[:, :lr].astype(np.float64) / hc)
    lo = fl32(x.astype(np.float64) / (1.0 + np.asarray(expf(-x), np.float64)))
    return lo, acc[:, lr:]


def _up_control(lo, qu, su):
    """part[T, hc*n]: chunks of 4: v = q0*l0 then fmaf q1..q3, part = fmaf(sc, v, part) (the chunk order of one lane's strides)."""
    rows, lr = qu.shape
    T = lo.shape[0]
    qf = qu.astype(np.float32).reshape(rows, lr // 4, 4)
    lf = lo.reshape(T, lr // 4, 4)
    v = fl32(qf[None, :, :, 0] * lf[:, None, :, 0])
    for j in (1, 2, 3):
        v = fma32(qf[None, :, :, j], lf[:, None, :, j], v)
    sc = np.repeat(su, 8, axis=1)[:, : lr // 4]                                           # one scale per 8 chunks
    return fl32((sc[None].astype(np.float64) * v.astype(np.float64)).sum(axis=2))


def _up_upstream(lo, qu, su):
    """part[T, hc*n] by hc_up_main_mma8: per 32-group, hi and lo chains of two k16 mma steps, acc = fmaf(s, gh + gl, acc)."""
    rows, lr = qu.shape
    T = lo.shape[0]
    hi, lw = split_hi_lo(lo)
    acc = np.zeros((T, rows), np.float32)
    for g in range(lr // G8):
        gh = np.zeros((T, rows), np.float32)
        gl = np.zeros((T, rows), np.float32)
        for h in range(2):
            sl = slice(g * G8 + 16 * h, g * G8 + 16 * h + 16)
            w = qu[:, sl].astype(np.float64)                                              # int8 -> f16 is exact
            gh = fl32(gh.astype(np.float64) + hi[:, sl].astype(np.float64) @ w.T)         # one mma step: exact sum, one fp32 rounding
            gl = fl32(gl.astype(np.float64) + lw[:, sl].astype(np.float64) @ w.T)
        acc = fma32(su[None, :, g], fl32(gh.astype(np.float64) + gl.astype(np.float64)), acc)
    return acc


def _mixed(Rp, rs, wn, part, hc, n, expf):
    T = Rp.shape[0]
    xn = fl32(fl32(Rp * np.asarray(wn, np.float32).reshape(1, hc, n)).astype(np.float64) * rs[:, :, None])
    sg = fl32(1.0 / (1.0 + np.asarray(expf(-part.reshape(T, hc, n)), np.float64)))
    m = np.zeros((T, n), np.float32)
    for c in range(hc):
        m = fma32(xn[:, c, :], sg[:, c, :], m)
    return fl32(m.astype(np.float64) / hc)


def read_contract(kind, R, wn, qd, sd, qu, su, qi=None, si=None, hc=4, eps=1e-6, bo=None, inj=None):
    """Run one read under `kind` in ("control", "upstream"). Shapes as hc_reference.read_ref; weights are int8 copies + fp32 scales."""
    T, _, n = R.shape
    lr = qd.shape[0]
    expf = expf_acc if kind == "control" else expf_fast
    Rp, rs = _norm(R, wn, hc, eps, bo, inj, expf_acc if kind == "control" else expf_fast)
    q_all = qd if qi is None else np.concatenate([qd, qi])
    s_all = sd if si is None else np.concatenate([sd, si])
    acc = (_down_control if kind == "control" else _down_upstream)(Rp, rs, wn, q_all, s_all, hc, n)
    lo, inject = _finish_lo(acc, lr, hc, expf)
    part = (_up_control if kind == "control" else _up_upstream)(lo, qu, su)
    return {"lo": lo, "inject": inject if qi is not None else None, "mixed": _mixed(Rp, rs, wn, part, hc, n, expf), "rs": rs}


def oracle(R, wn, Wd, Wu, Wi, hc=4, eps=1e-6, bo=None, inj=None):
    return hr.read_ref(R, wn, Wd, Wu, Wi, hc, eps, bo, inj)


def ulp_stats(ref, test, floor_rel=1e-2):
    """Max difference in fp32 ulps of the reference over elements with |ref| >= floor_rel * max|ref|, relative L2 over all."""
    ref = np.asarray(ref, np.float64)
    test = np.asarray(test, np.float64)
    big = np.abs(ref) >= floor_rel * np.abs(ref).max()
    ulp = np.spacing(np.abs(ref[big]).astype(np.float32)).astype(np.float64)
    return {"rel_l2": float(np.linalg.norm(ref - test) / np.linalg.norm(ref)),
            "max_ulp": float((np.abs(ref[big] - test[big]) / ulp).max()), "max_abs": float(np.abs(ref - test).max())}


def compare_reads(R, wn, Wd_bf, Wu_bf, Wi_bf, bo=None, inj=None, hc=4, eps=1e-6):
    """All pairings on one (layer, half): control and upstream models to each oracle and to each other, per output tensor."""
    qd, sd = prep_weights(Wd_bf)
    qu, su = prep_weights(Wu_bf)
    qi, si = prep_weights(Wi_bf) if Wi_bf is not None else (None, None)
    f64 = lambda w: hr.bf16_to_f32(w).astype(np.float64)
    deq = lambda q, s: (q.astype(np.float64).reshape(q.shape[0], -1, G8) * s.astype(np.float64)[:, :, None]).reshape(q.shape)
    R32 = fl32(R)
    bo32 = None if bo is None else fl32(bo)
    inj32 = None if inj is None else fl32(inj)
    o_bf = oracle(R32.astype(np.float64), wn.astype(np.float64), f64(Wd_bf), f64(Wu_bf), None if Wi_bf is None else f64(Wi_bf), hc, eps,
                  None if bo is None else bo32.astype(np.float64), None if inj is None else inj32.astype(np.float64))
    o_q = oracle(R32.astype(np.float64), wn.astype(np.float64), deq(qd, sd), deq(qu, su), None if qi is None else deq(qi, si), hc, eps,
                 None if bo is None else bo32.astype(np.float64), None if inj is None else inj32.astype(np.float64))
    runs = {k: read_contract(k, R32, wn.astype(np.float32), qd, sd, qu, su, qi, si, hc, eps, bo32, inj32) for k in ("control", "upstream")}
    out = {}
    for name in ("lo", "mixed") + (("inject",) if Wi_bf is not None else ()):
        out[name] = {
            "control_vs_upstream": ulp_stats(runs["control"][name], runs["upstream"][name]),
            "control_vs_oracle_int8": ulp_stats(o_q[name], runs["control"][name]),
            "upstream_vs_oracle_int8": ulp_stats(o_q[name], runs["upstream"][name]),
            "control_vs_oracle_bf16": ulp_stats(o_bf[name], runs["control"][name]),
            "upstream_vs_oracle_bf16": ulp_stats(o_bf[name], runs["upstream"][name]),
            "int8_weights_vs_bf16_weights_float64": ulp_stats(o_bf[name], o_q[name]),
        }
    return out


def run_pack(path, layers, tokens=4, seed=0, act_scale=1.0, n=2048, hc=4, eps=1e-6, apply=True):
    np.seterr(over="ignore", under="ignore")
    table, index = hr._dense_index(path)
    rng = np.random.default_rng(seed)
    cells = []
    for layer in list(layers) + [None]:
        for half in (("attn", "ffn") if layer is not None else ("output",)):
            p = f"blk.{layer}.hc_{half}_" if layer is not None else "output_hc_"
            names = {k: p + f"{k}.weight" for k in ("down", "up", "inject", "norm")}
            w = {k: hr.read_tensor(path, table, index, names[k]) for k in ("down", "up", "inject") if names[k] in index}
            wn = hr.read_tensor(path, table, index, names["norm"]).astype(np.float32)
            R = rng.standard_normal((tokens, hc, n)) * act_scale
            bo = rng.standard_normal((tokens, n)) * act_scale if apply and layer is not None else None
            inj = rng.standard_normal((tokens, hc)) if bo is not None else None
            cells.append({"layer": layer, "half": half, "apply": bo is not None,
                          "reads": compare_reads(R, wn, w["down"], w["up"], w.get("inject"), bo, inj, hc, eps)})
    return {"pack": str(path), "tokens": tokens, "seed": seed, "act_scale": act_scale, "evidence_class": "source-derived",
            "label": "synthetic bound (N(0,1) activations at the real shape), not production error", "n": n, "hc": hc, "eps": eps,
            "ulp_floor": "elements with |ref| >= 1e-2 max|ref|; ulps of the fp32 reference value", "cells": cells}


def main(argv=None):
    np.seterr(over="ignore", under="ignore")   # exp of a large negative/positive pre-activation saturates the sigmoid, as on the GPU
    ap = argparse.ArgumentParser()
    ap.add_argument("pack")
    ap.add_argument("--layers", default="0,19,39")
    ap.add_argument("--tokens", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    r = run_pack(a.pack, [int(x) for x in a.layers.split(",")], a.tokens, a.seed)
    text = json.dumps(r, indent=1, sort_keys=True)
    if a.out:
        pathlib.Path(a.out).write_text(text + "\n")
    worst = {}
    for c in r["cells"]:
        for k, v in c["reads"].items():
            for pair, s in v.items():
                worst[f"{k}:{pair}"] = max(worst.get(f"{k}:{pair}", 0.0), s["rel_l2"])
    print(json.dumps(worst, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())

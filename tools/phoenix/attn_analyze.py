#!/usr/bin/env python3
"""PHOENIX III: numerical decomposition of NVFP4 decode attention on captured inputs.

A capture directory (engine hook BASALT_PHX_ATTN_DUMP, patch phoenix/main-attn-dump) holds one qsa_dec_attn call:
q [n_q, n_head, 256] fp32 (rotated domain), ids [n_q, cap], steps [n_q, step_count], the page table, the K/V NVFP4 pools,
and the merged outputs of the tensor-core kernel (out_tc) and the scalar FP32 kernel (out_scalar) on the same inputs.

This script decodes the pools independently and computes:
  ref   FP64 attention (decode, QK, softmax, P.V, inverse rotation all in float64), the independent reference;
  emu   a float32 emulation with switchable roundings, one stage at a time:
          q16   q rounded to FP16 before QK (the tensor-core B operand)
          p16   probabilities rounded to FP16 before P.V (numerator only; the sum l uses unrounded p, as the kernel)
          p16l  as p16, and l summed from the rounded p
and reports, per call, relative errors against ref of: scores, probabilities, outputs of GPU tc, GPU scalar and each
emulation, plus the emulations' agreement with the GPU kernels (which validates the emulation).
  attn_analyze.py DIR [DIR ...] [--json OUT]
"""
import json, sys, argparse
from pathlib import Path
import numpy as np

HD = 256
E2M1 = np.array([0, .5, 1, 1.5, 2, 3, 4, 6, -0., -.5, -1, -1.5, -2, -3, -4, -6], dtype=np.float64)


def e4m3_table():
    t = np.zeros(256)
    for b in range(256):
        s = -1.0 if b & 0x80 else 1.0
        e = (b >> 3) & 15
        m = b & 7
        if e == 15 and m == 7:
            t[b] = np.nan
        elif e == 0:
            t[b] = s * (m / 8.0) * 2.0 ** -6
        else:
            t[b] = s * (1 + m / 8.0) * 2.0 ** (e - 7)
    return t


E4M3 = e4m3_table()


def decode_rows(raw):
    """raw [n, 144] uint8 -> [n, 256] float64: 8 blocks of (scale lo, scale hi, 16 code bytes)."""
    n = raw.shape[0]
    b = raw.reshape(n, 8, 18)
    slo = E4M3[b[:, :, 0]]
    shi = E4M3[b[:, :, 1]]
    codes = b[:, :, 2:]
    lo = E2M1[codes & 15] * slo[:, :, None]
    hi = E2M1[codes >> 4] * shi[:, :, None]
    return np.concatenate([lo, hi], axis=2).reshape(n, HD)


def hadamard(n=HD):
    h = np.array([[1.0]])
    while h.shape[0] < n:
        h = np.block([[h, h], [h, -h]])
    return h


H = hadamard() / 16.0
f16 = lambda x: x.astype(np.float16).astype(np.float64)


def load(d):
    """a ring slot (DIR/slotN: arena.bin + meta.json): header ints (n_q, rows, cap, n_head, n_kv, page_size, rot, seg,
    execution), then the first `rows` rows' q, ids, steps, gathered K/V rows and valid bytes, and both kernels' outputs."""
    d = Path(d)
    m = json.loads((d / "meta.json").read_text())
    nh, cap, nkv, kr = m["n_head"], m["cap"], m["n_kv"], m["k_rows"]
    b = np.fromfile(d / "arena.bin", np.uint8)
    hdr = b[:m["hdr_ints"] * 4].view(np.int32)
    at = [m["hdr_ints"] * 4]
    def take(dt, shape):
        nb = int(np.prod(shape)) * np.dtype(dt).itemsize
        x = b[at[0]:at[0] + nb].view(dt).reshape(shape)
        at[0] += nb
        return x
    R = int(hdr[1])
    q = take(np.float32, (kr, nh, HD)).astype(np.float64)[:R]
    ids = take(np.int32, (kr, cap))[:R]
    steps = take(np.int32, (kr, m["step_count"]))[:R]
    kq = take(np.uint8, (kr, nkv, cap, 144))[:R]
    vq = take(np.uint8, (kr, nkv, cap, 144))[:R]
    valid = take(np.uint8, (kr, nkv, cap))[:R]
    tc = take(np.float32, (kr, nh, HD)).astype(np.float64)[:R]
    sc = take(np.float32, (kr, nh, HD)).astype(np.float64)[:R]
    m.update(n_q=R, n_q_call=int(hdr[0]), rot=bool(hdr[6]), seg=bool(hdr[7]), execution=int(hdr[8]), page_size=int(hdr[5]))
    return m, q, ids, steps, valid, kq, vq, tc, sc


def rel(a, b):
    return float(np.linalg.norm(a - b) / max(np.linalg.norm(b), 1e-300))


def attend(q, K, V, mode):
    """q [G, 256], K/V [n, 256] float64 -> out [G, 256] (rotated domain), scores, probabilities."""
    qq = f16(q) if "q16" in mode else q
    if "f32" in mode:
        qq, K32, V32 = qq.astype(np.float32), K.astype(np.float32), V.astype(np.float32)
        s = (qq @ K32.T).astype(np.float64) / 16.0
    else:
        s = (qq @ K.T) / 16.0
    mx = s.max(axis=1, keepdims=True)
    p = np.exp(s - mx)
    l = p.sum(axis=1, keepdims=True)
    pn = f16(p) if ("p16" in mode or "p16l" in mode) else p
    if "p16l" in mode:
        l = pn.sum(axis=1, keepdims=True)
    o = (pn @ V) / l
    return o, s, p / p.sum(axis=1, keepdims=True)


def analyze(d):
    m, q, ids, steps, valid, kq, vq, tc, sc = load(d)
    nq, nh, nkv = m["n_q"], m["n_head"], m["n_kv"]
    G = nh // nkv
    modes = ["f64", "f32", "f32 q16", "f32 p16", "f32 p16l", "f32 q16 p16", "f32 q16 p16l"]
    out = {mo: np.zeros_like(tc) for mo in modes}
    sc_err, p_err_q16 = [], []
    widths = []
    for r in range(nq):
        w = int(steps[r, m["step_width"]])
        widths.append(w)
        for h in range(nkv):
            ok = valid[r, h, :w] == 1
            if ok.sum() == 0:
                continue
            Kh = decode_rows(kq[r, h, :w][ok])
            Vh = decode_rows(vq[r, h, :w][ok])
            qh = q[r, h * G:(h + 1) * G]
            ref_o, ref_s, ref_p = attend(qh, Kh, Vh, "f64")
            for mo in modes:
                o, s_, p_ = attend(qh, Kh, Vh, mo)
                out[mo][r, h * G:(h + 1) * G] = o
                if mo == "f32 q16":
                    sc_err.append(float(np.abs(s_ - ref_s).max()))
                    p_err_q16.append(float(np.abs(p_ - ref_p).sum(axis=1).max()))
    if m["rot"]:
        for mo in modes:
            out[mo] = out[mo] @ H.T
    live = [r for r in range(nq) if int(steps[r, m["step_width"]]) > 0]
    if not live:
        return {"dir": str(d), "empty": True}
    tc, sc, q = tc[live], sc[live], q[live]
    for mo in modes:
        out[mo] = out[mo][live]
    ref = out["f64"]
    nq = len(live)
    res = {"dir": str(d), "n_q": nq, "widths": [min(widths), max(widths)], "rot": m["rot"],
           "gpu_tc_vs_ref": rel(tc, ref), "gpu_scalar_vs_ref": rel(sc, ref), "gpu_tc_vs_scalar": rel(tc, sc),
           "emu_vs_ref": {mo: rel(out[mo], ref) for mo in modes[1:]},
           "emu_q16p16_vs_gpu_tc": rel(out["f32 q16 p16"], tc), "emu_f32_vs_gpu_scalar": rel(out["f32"], sc),
           "q16_score_abs_err_max": max(sc_err), "q16_prob_l1_err_max": max(p_err_q16),
           "per_head_tc_rel_max": float(max(rel(tc[r, h], ref[r, h]) for r in range(nq) for h in range(nh))),
           "per_head_scalar_rel_max": float(max(rel(sc[r, h], ref[r, h]) for r in range(nq) for h in range(nh))),
           "q_absmax": float(np.abs(q).max()), "n_q_call": m["n_q_call"], "seg": m["seg"], "execution": m["execution"]}
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("dirs", nargs="+"); ap.add_argument("--json")
    a = ap.parse_args()
    rs = [analyze(d) for d in a.dirs]
    for r in rs:
        print(json.dumps(r))
    if a.json:
        json.dump(rs, open(a.json, "w"), indent=1)

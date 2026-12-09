#!/usr/bin/env python3
"""ASCEND-05: hyper-connection (HC) matrix precision study, CPU only. Source: the BF16 HC matrices of the RadixArk checkpoint (the same matrices the
pack's `hc_fp8` section rounds once with fp8_row). Formats per matrix [rows, K] (K = the reduction axis, last axis):
  bf16      reference (what the checkpoint holds)
  fp8row    E4M3 codes, one BF16 scale per row = RNE(amax/448)   (the shipping hc_fp8 format)
  nvfp4     ordinary NVFP4: 16-element blocks along K, E4M3 block scale = RNE(bamax/(6*s2)), s2 = tensor amax/2688
  nvfp4_f6  block scale chosen between bamax/6 and bamax/4 by smaller block SSE (the KV F6 rule applied to weights; s2 as nvfp4)
  nvfp4_mse block scale code chosen among the code of bamax/6 and its 6 neighbours each side by smaller block SSE (an upper bound for scale search)
Metrics: storage bytes/param; weight relative Frobenius error; projection error ||(W^-W)x||/||Wx|| on proxy activations, weight-only (x exact) and
weight+activation (x quantized in the same family: fp8 per token / nvfp4 blocks); residual-path error of the composed up(down(x)) pair per layer.
Limits: activations are proxies (no captured HC inputs exist on this host), so these numbers rank formats; they do not give model-level divergence.
  hc_study.py --ckpt DIR --out FILE.json [--layers N]
"""
import argparse, json, pathlib, struct, sys
import numpy as np
import ml_dtypes
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "quantize"))
import nvfp4_ref as N  # noqa: E402

BLOCK = 16
F8 = ml_dtypes.float8_e4m3fn


def read_bf16(path, off0, hdr, name):
    t = hdr[name]; a, b = t["data_offsets"]
    with open(path, "rb") as f:
        f.seek(off0 + a); raw = np.frombuffer(f.read(b - a), np.uint16)
    return (raw.astype(np.uint32) << 16).view(np.float32).reshape(t["shape"])


def fp8row(w):
    amax = np.abs(w).max(axis=1, keepdims=True)
    s = (amax / 448.0).astype(ml_dtypes.bfloat16).astype(np.float32)
    s = np.where(s == 0, 1.0, s)
    return (w / s).astype(F8).astype(np.float32) * s


def _blocks(w):
    r, c = w.shape; assert c % BLOCK == 0
    return w.reshape(r, c // BLOCK, BLOCK)


def _dq(blocks_w, sc_code, s2):
    sc = N.E4M3[sc_code].astype(np.float32) * np.float32(s2)
    q = blocks_w / sc[..., None]
    mag = N.e2m1_encode_magnitude(np.abs(q)); val = N.E2M1[(((q < 0).astype(np.uint8) << 3) | mag)].astype(np.float32)
    return val * sc[..., None]


def nvfp4_variants(w):
    b = _blocks(w); amax = np.float32(np.abs(w).max()); s2 = N.global_scale(amax)
    bam = np.abs(b).max(axis=-1)
    def code(div):
        raw = bam / (np.float32(div) * s2); raw = np.where(raw == 0, np.float32(1), raw).astype(np.float32)
        return N.e4m3_encode(raw)
    c6 = code(6.0); c4 = code(4.0)
    d6 = _dq(b, c6, s2); sse = lambda d: ((d - b) ** 2).sum(-1)
    out = {"nvfp4": d6.reshape(w.shape)}
    d4 = _dq(b, c4, s2)
    pick4 = sse(d4) < sse(d6)
    out["nvfp4_f6"] = np.where(pick4[..., None], d4, d6).reshape(w.shape)
    best, bsse = d6, sse(d6)
    for k in range(-6, 7):
        if k == 0: continue
        cc = np.clip(c6.astype(np.int32) + k, 1, 126).astype(np.uint8)
        d = _dq(b, cc, s2); e = sse(d); m = e < bsse
        best = np.where(m[..., None], d, best); bsse = np.where(m, e, bsse)
    out["nvfp4_mse"] = best.reshape(w.shape)
    out["_f6_picked_amax4"] = float(pick4.mean())
    return out


def act_fp8(x):   # per-token E4M3, scale = amax/448
    s = np.abs(x).max(axis=1, keepdims=True) / 448.0; s = np.where(s == 0, 1, s)
    return (x / s).astype(F8).astype(np.float32) * s


def act_nvfp4(x):
    b = _blocks(x); s2 = N.global_scale(np.float32(np.abs(x).max())); bam = np.abs(b).max(axis=-1)
    raw = bam / (np.float32(6) * s2); raw = np.where(raw == 0, np.float32(1), raw).astype(np.float32)
    return _dq(b, N.e4m3_encode(raw), s2).reshape(x.shape)


def proxy_acts(k, n, rng, kind):
    g = np.exp(rng.normal(0, 1.0, size=k)).astype(np.float32) if kind == "chan_lognormal" else np.ones(k, np.float32)
    x = rng.standard_normal((n, k)).astype(np.float32)
    if kind == "student_t": x = rng.standard_t(3, size=(n, k)).astype(np.float32)
    return x * g


def rel(a, b):
    return float(np.linalg.norm(a - b) / max(np.linalg.norm(b), 1e-30))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--ckpt", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--layers", type=int, default=40); ap.add_argument("--tokens", type=int, default=256)
    a = ap.parse_args(argv)
    ck = pathlib.Path(a.ckpt); ix = json.loads((ck / "model.safetensors.index.json").read_text())["weight_map"]
    hdrs = {}
    def tensor(name):
        f = ix[name]
        if f not in hdrs:
            with open(ck / f, "rb") as fh:
                n = struct.unpack("<Q", fh.read(8))[0]; hdrs[f] = (8 + n, json.loads(fh.read(n)))
        off0, h = hdrs[f]
        return read_bf16(ck / f, off0, h, name)
    rng = np.random.default_rng(20261209)
    fmts = ["fp8row", "nvfp4", "nvfp4_f6", "nvfp4_mse"]
    res = {"tensors": {}, "totals": {}}
    names = []
    for L in range(a.layers):
        for kind in ("attn", "mlp"):
            for part in ("input_mix_weight_down", "input_mix_weight_up"):
                names.append(f"model.language_model.layers.{L}.{kind}_hyper_connection.{part}.weight")
    names += [f"model.language_model.hyper_connection_mixer.input_mix_weight_{p}.weight" for p in ("down", "up")]
    params = 0; store = {f: 0.0 for f in fmts}; store["bf16"] = 0.0
    agg = {f: {"werr2": 0.0, "wn2": 0.0, "proj": {}, "n": 0} for f in fmts}
    pair_cache = {}
    for nm in names:
        w = tensor(nm); r, c = w.shape; params += w.size
        deq = {"fp8row": fp8row(w)}; v = nvfp4_variants(w); f6p = v.pop("_f6_picked_amax4"); deq.update(v)
        store["bf16"] += 2 * w.size; store["fp8row"] += w.size + 2 * r
        blocks_scales = r * (c // BLOCK)
        for f in ("nvfp4", "nvfp4_f6", "nvfp4_mse"): store[f] += w.size / 2 + blocks_scales + 4
        ent = {"shape": [r, c], "f6_picked_amax4": round(f6p, 4)}
        for kind in ("chan_lognormal", "gaussian", "student_t"):
            x = proxy_acts(c, a.tokens, rng, kind); y = x @ w.T
            for f in fmts:
                d = deq[f]; wo = rel(x @ d.T, y)
                xa = act_fp8(x) if f == "fp8row" else act_nvfp4(x)
                wa = rel(xa @ d.T, y)
                ent.setdefault(f, {}).setdefault("proj_weight_only", {})[kind] = wo
                ent[f].setdefault("proj_weight_act", {})[kind] = wa
        for f in fmts:
            ent[f]["weight_rel_fro"] = rel(deq[f], w)
            agg[f]["werr2"] += float(((deq[f] - w) ** 2).sum()); agg[f]["wn2"] += float((w ** 2).sum())
        res["tensors"][nm] = ent
        pair_cache[nm] = deq
        if nm.endswith("input_mix_weight_up.weight"):   # composed residual path up(down(x)) of this layer
            dn = nm.replace("weight_up", "weight_down"); wd = tensor(dn); wu = w
            x = proxy_acts(wd.shape[1], a.tokens, rng, "chan_lognormal"); y = (x @ wd.T) @ wu.T
            for f in fmts:
                ent[f]["pair_residual_rel_err"] = rel((x @ pair_cache[dn][f].T) @ deq[f].T if False else (x @ pair_cache[dn][f].T) @ deq[f].T, y)
        pair_cache.pop(nm, None) if not nm.endswith("input_mix_weight_down.weight") else None
    tot = {"params": params, "bytes_per_param": {k: v / params for k, v in store.items()}, "mib": {k: v / 2**20 for k, v in store.items()}}
    for f in fmts:
        tot.setdefault("weight_rel_fro", {})[f] = (agg[f]["werr2"] / agg[f]["wn2"]) ** 0.5
        for key in ("proj_weight_only", "proj_weight_act", "pair_residual_rel_err"):
            vals = []
            for e in res["tensors"].values():
                x = e[f].get(key)
                if x is None: continue
                vals.append(np.mean(list(x.values())) if isinstance(x, dict) else x)
            tot.setdefault(key + "_mean", {})[f] = float(np.mean(vals)) if vals else None
            tot.setdefault(key + "_max", {})[f] = float(np.max(vals)) if vals else None
    res["totals"] = tot
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(tot, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""PHOENIX tranche II step 0a (QSA_RESTORE.md): QSA projection error of R0M-KV's per-row INT8 against per-32 Q8_0, both vs BF16.
  qsa_quant_error.py --pack R0MKV.basalt --tools BASALT_TOOLS --checkpoint R0-HF [--layers 3,7,...] --out result.json
BF16 source: the checkpoint's safetensors (model.layers.L.self_attn.{q,k,v,o}_proj.weight or the names the index lists). INT8: the pack's
dense_i8 section (codes int8 [out][in], fp32 per-row scales). Q8_0: computed here from BF16 (blocks of 32 along `in`, d = amax/127 as FP16,
codes round-half-even(x/d) clamped). Reports per tensor: whether INT8 equals the per-row rounding of BF16, relative Frobenius error of each
form, and relative error of W.x for a fixed Gaussian batch (seed 0, 64 vectors)."""
import argparse, glob, json, os, re, struct, sys
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--pack", required=True); ap.add_argument("--tools", required=True); ap.add_argument("--checkpoint", required=True)
ap.add_argument("--layers", default=""); ap.add_argument("--out", required=True)
a = ap.parse_args()
sys.path.insert(0, a.tools)
import model_file as mf  # noqa: E402

m = mf.ModelFile(a.pack); meta = json.loads(m.read("meta")); di = meta["dense_i8"]; T = di["tensors"]
sec_off, _ = m.section(di["section"])


def st_index(d):
    idx = {}
    for f in sorted(glob.glob(os.path.join(d, "*.safetensors"))):
        with open(f, "rb") as h:
            n = struct.unpack("<Q", h.read(8))[0]; hdr = json.loads(h.read(n))
        for k, v in hdr.items():
            if k != "__metadata__": idx[k] = (f, 8 + n, v)
    return idx


IDX = st_index(a.checkpoint)


def bf16(name):
    f, base, v = IDX[name]
    assert v["dtype"] == "BF16", (name, v["dtype"])
    s, e = v["data_offsets"]
    with open(f, "rb") as h:
        h.seek(base + s); raw = np.frombuffer(h.read(e - s), dtype=np.uint16)
    return (raw.astype(np.uint32) << 16).view(np.float32).reshape(v["shape"])


def i8(name):
    t = T[name]; o, i = t["out"], t["in"]
    with open(a.pack, "rb") as h:
        h.seek(sec_off + t["offset"]); codes = np.frombuffer(h.read(o * i), dtype=np.int8).reshape(o, i)
        h.seek(sec_off + t["scales_offset"]); sc = np.frombuffer(h.read(o * 4), dtype=np.float32)
    return codes, sc


def q8_0(w):
    o, i = w.shape; b = w.reshape(o, i // 32, 32)
    d = (np.abs(b).max(axis=2) / 127.0).astype(np.float16).astype(np.float32)
    q = np.clip(np.rint(np.divide(b, d[:, :, None], out=np.zeros_like(b), where=d[:, :, None] != 0)), -127, 127)
    return (q * d[:, :, None]).reshape(o, i)


def hf_name(layer, tail):
    p = {"attn_q.weight": "q_proj", "attn_k.weight": "k_proj", "attn_v.weight": "v_proj", "attn_output.weight": "o_proj"}[tail]
    for cand in (f"model.layers.{layer}.self_attn.{p}.weight", f"model.language_model.layers.{layer}.self_attn.{p}.weight"):
        if cand in IDX: return cand
    hits = [k for k in IDX if re.search(rf"layers\.{layer}\.self_attn\.{p}\.weight$", k)]
    return hits[0] if hits else None


rng = np.random.default_rng(0); rows = []
qsa = sorted({int(re.match(r"blk\.(\d+)\.", n).group(1)) for n in T if re.sub(r"^blk\.\d+\.", "", n) in ("attn_q.weight",)})
layers = [int(x) for x in a.layers.split(",")] if a.layers else qsa
for L in layers:
    for tail in ("attn_q.weight", "attn_k.weight", "attn_v.weight", "attn_output.weight"):
        name = f"blk.{L}.{tail}"; hn = hf_name(L, tail)
        if hn is None or name not in T: rows.append({"tensor": name, "error": "missing", "hf": hn}); continue
        w = bf16(hn); codes, sc = i8(name)
        if w.shape != codes.shape:
            rows.append({"tensor": name, "error": f"shape bf16 {w.shape} vs int8 {codes.shape}"}); continue
        wi = codes.astype(np.float32) * sc[:, None]
        own = np.clip(np.rint(w / (np.abs(w).max(axis=1, keepdims=True) / 127.0)), -127, 127).astype(np.int8)
        wq = q8_0(w)
        x = rng.standard_normal((w.shape[1], 64)).astype(np.float32)
        y = w @ x; nrm = np.linalg.norm(y)
        r = {"tensor": name, "hf": hn, "shape": list(w.shape),
             "int8_equals_rowround_of_bf16_frac": float((own == codes).mean()),
             "rel_frob_int8": float(np.linalg.norm(wi - w) / np.linalg.norm(w)),
             "rel_frob_q8_0": float(np.linalg.norm(wq - w) / np.linalg.norm(w)),
             "rel_out_int8": float(np.linalg.norm(wi @ x - y) / nrm),
             "rel_out_q8_0": float(np.linalg.norm(wq @ x - y) / nrm)}
        rows.append(r)
        print(f"{name:24s} same-src {r['int8_equals_rowround_of_bf16_frac']:.4f} out-err int8 {r['rel_out_int8']:.5f} q8_0 {r['rel_out_q8_0']:.5f}", flush=True)
ok = [r for r in rows if "error" not in r]
summ = {"tensors": len(ok), "missing": len(rows) - len(ok),
        "median_rel_out_int8": float(np.median([r["rel_out_int8"] for r in ok])) if ok else None,
        "median_rel_out_q8_0": float(np.median([r["rel_out_q8_0"] for r in ok])) if ok else None,
        "median_same_source": float(np.median([r["int8_equals_rowround_of_bf16_frac"] for r in ok])) if ok else None}
summ["ratio_int8_over_q8_0"] = summ["median_rel_out_int8"] / summ["median_rel_out_q8_0"] if ok else None
json.dump({"rows": rows, "summary": summ}, open(a.out, "w"), indent=1)
print(json.dumps(summ))

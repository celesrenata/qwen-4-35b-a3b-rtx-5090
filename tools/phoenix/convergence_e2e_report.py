#!/usr/bin/env python3
"""CONVERGENCE S1-09: the float64 comparison of the expert harness's dumps, after the window, with parallel workers (CPU only; reads the run directory of a CV-S109-e2e-L* cell, the routing file and the
pack's expert blobs of that layer read-only; writes one JSON). Per case and arm: error against the float64 reference over the SAME dequantized weights and activations; per case also the distance
between arm 2 (INT8 MMQ) and arm 3 (native NVFP4), and which arm is closer to the reference. The reference is batched per expert (one matrix product per expert), not per token.
  convergence_e2e_report.py --dir RUN/CV-S109-e2e-L20 --pack PACK --routing FILE --layer 20 [--workers 16] [--out report.json]"""
from __future__ import annotations
import argparse
import json
import multiprocessing as mp
import pathlib
import sys
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
from expert_e2e import nvfp4, pack as ep, results, routing  # noqa: E402
def forward_batch(dec: dict, x: np.ndarray) -> np.ndarray:
    g = dec["s_gate"] * (x @ dec["gate"].T)
    u = dec["s_up"] * (x @ dec["up"].T)
    h = dec["s_down"] * (g / (1.0 + np.exp(-g))) * u
    return h @ dec["down"].T
def _expert(args):
    path, layer, e, x = args
    dec = nvfp4.decode_blob(ep.ExpertPack(path).blob(layer, e), nvfp4.N_EMBD, nvfp4.FF)
    return e, forward_batch(dec, x)
def reference(path: str, layer: int, x: np.ndarray, ids: np.ndarray, pool) -> np.ndarray:
    K = ids.shape[1]
    jobs = []
    rows_of = {}
    for e in np.unique(ids):
        t_idx = np.nonzero((ids == e).any(axis=1))[0]
        rows_of[int(e)] = t_idx
        jobs.append((path, layer, int(e), x[t_idx]))
    out = np.zeros(x.shape, np.float64)
    for e, y in pool.imap_unordered(_expert, jobs):
        t_idx = rows_of[e]
        mult = (ids[t_idx] == e).sum(axis=1)[:, None]          # an expert named twice by one token counts twice, as the harness's accumulation does
        out[t_idx] += y * mult / K
    return out
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dir", required=True)
    ap.add_argument("--pack", required=True)
    ap.add_argument("--routing", required=True)
    ap.add_argument("--layer", type=int, required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    d = pathlib.Path(a.dir)
    doc = json.loads((d / "expert_e2e.json").read_text())
    E, K, cases = routing.read_routing(a.routing)
    by = {c["label"]: c for c in cases}
    rep = {"schema": "foxfire-convergence-e2e-error-v1", "layer": a.layer, "cases": {}, "note": "float64 over the same dequantized NVFP4 weights and the same activations; routing sources uniform and zipf are ASSUMED occupancies"}
    with mp.Pool(a.workers) as pool:
        for c in doc["cases"]:
            x = np.fromfile(d / f"{c['label']}_x.f32", np.float32).reshape(c["M"], doc["n_embd"]).astype(np.float64)
            ref = reference(a.pack, a.layer, x, by[c["label"]]["ids"], pool)
            outs = {arm: np.fromfile(d / r["output"], np.float32).astype(np.float64).reshape(ref.shape) for arm, r in c["arms"].items() if r.get("output")}
            row = {"M": c["M"], "error_vs_float64": {arm: results.error_metrics(o, ref) for arm, o in outs.items()}}
            if "2" in outs and "3" in outs:
                row["mmq_vs_native_rel_l2"] = results.error_metrics(outs["2"], outs["3"])["rel_l2"]
                e2, e3 = row["error_vs_float64"]["2"]["rel_l2"], row["error_vs_float64"]["3"]["rel_l2"]
                row["closer_to_float64"] = "mmq" if e2 < e3 else "native_fp4" if e3 < e2 else "equal"
                row["error_ratio_native_over_mmq"] = (e3 / e2) if e2 else None
            rep["cases"][c["label"]] = row
    text = json.dumps(rep, indent=1, sort_keys=True) + "\n"
    if a.out:
        pathlib.Path(a.out).write_text(text)
    print(text, end="")
    return 0
if __name__ == "__main__":
    sys.exit(main())

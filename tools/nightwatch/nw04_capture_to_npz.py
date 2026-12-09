#!/usr/bin/env python3
"""NW-04: read the engine's BASALT_QSA_CAPTURE files (patch 0075) into npz files for nw04_indexer_fidelity.py, and check the capture.

  nw04_capture_to_npz.py CAPDIR OUTDIR [--need BLOCK,BLOCK,...] [--topk 512]

One input file per (layer, milestone): idxcap-L<layer>-N<n_kv>.bin, little endian:
  "NWIDXC01", then 12 int32: layer, n_kv, pos_last, n_bid_last, key_rows (n_bid_last + 1), idx_dim, idx_heads, n_queries, cap, width,
  pooled_stride, 0; then keys float32 [key_rows, idx_dim] (completed blocks, then the spare row), dead float32 [idx_dim];
  per query: int32 pos, int32 n_bid, int32 row, float32 q [idx_heads * idx_dim] (after norm and RoPE, as the scorer reads it);
  then the engine's scores float32 [key_rows] and ids int32 [cap] (cells, ascending) for the LAST query.
Output npz per input: q [Q, heads, dim], k [key_rows, dim], nbid [Q], need (when given), dead, engine_scores, engine_ids, meta.
Checks printed per file (the capture is only usable if they hold): sizes, finite values, the recomputed FP32 scores of the last query against the
engine's (the engine's prompt scorer is a BF16 or TF32 tensor-core path, so a small difference is expected and is reported, not hidden), and the
overlap of the recomputed top-K blocks with the blocks of the engine's selected cells.
"""
import argparse, pathlib, struct, sys
import numpy as np


def read(path):
    b = pathlib.Path(path).read_bytes()
    if b[:8] != b"NWIDXC01":
        raise ValueError(f"{path}: bad magic")
    h = struct.unpack_from("<12i", b, 8)
    layer, n_kv, pos, n_bid, rows, dim, heads, nq, cap, width, ps, _ = h
    o = 8 + 48
    k = np.frombuffer(b, "<f4", rows * dim, o).reshape(rows, dim); o += rows * dim * 4
    dead = np.frombuffer(b, "<f4", dim, o); o += dim * 4
    qs, qpos, qn, qrow = [], [], [], []
    for _ in range(nq):
        p_, n_, r_ = struct.unpack_from("<3i", b, o); o += 12
        qs.append(np.frombuffer(b, "<f4", heads * dim, o).reshape(heads, dim)); o += heads * dim * 4
        qpos.append(p_); qn.append(n_); qrow.append(r_)
    sc = np.frombuffer(b, "<f4", rows, o); o += rows * 4
    ids = np.frombuffer(b, "<i4", cap, o); o += cap * 4
    if o != len(b):
        raise ValueError(f"{path}: {len(b) - o} trailing bytes")
    return dict(layer=layer, n_kv=n_kv, pos=pos, n_bid=n_bid, dim=dim, heads=heads, width=width, ps=ps, k=k, dead=dead, q=np.stack(qs),
                qpos=np.array(qpos), nbid=np.array(qn), qrow=np.array(qrow), scores=sc, ids=ids)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("capdir"); ap.add_argument("outdir"); ap.add_argument("--need", default=""); ap.add_argument("--topk", type=int, default=512)
    a = ap.parse_args()
    out = pathlib.Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
    need = np.array([int(x) for x in a.need.split(",") if x], np.int64)
    bad = 0
    for f in sorted(pathlib.Path(a.capdir).glob("idxcap-L*-N*.bin")):
        d = read(f)
        ok = bool(np.isfinite(d["k"]).all() and np.isfinite(d["q"]).all() and d["ps"] >= d["dim"] and d["nbid"][-1] == d["n_bid"])
        q, nb = d["q"][-1], d["n_bid"]
        mine = np.maximum(np.einsum("hd,nd->hn", q, d["k"][:nb]), 0).sum(axis=0)
        eng = d["scores"][:nb]
        rel = float(np.sqrt(((mine - eng) ** 2).mean()) / (np.sqrt((mine ** 2).mean()) + 1e-30))
        sel_blocks = np.unique(d["ids"][: d["width"]] // 4)
        sel_blocks = sel_blocks[sel_blocks < nb]
        top = np.argpartition(-mine, min(a.topk, nb) - 1)[: min(a.topk, nb)]
        ov = len(np.intersect1d(top, sel_blocks)) / max(1, len(top))
        print(f"{f.name}: L{d['layer']} n_kv {d['n_kv']} blocks {nb} queries {len(d['q'])} finite/ok {ok}  recomputed-vs-engine score rel RMS {rel:.2e}  "
              f"top-{len(top)} overlap with the engine's selection {ov:.4f}")
        bad += 0 if ok else 1
        np.savez(out / (f.stem + ".npz"), q=d["q"].astype(np.float32), k=d["k"].astype(np.float32), nbid=d["nbid"], dead=d["dead"],
                 engine_scores=d["scores"], engine_ids=d["ids"], need=need, layer=d["layer"], n_kv=d["n_kv"])
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

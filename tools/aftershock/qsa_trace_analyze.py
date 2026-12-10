#!/usr/bin/env python3
"""AS-04 tiered sparse KV research: analyse BASALT_QWEN4_QSA_TRACE files (format in the engine's qsa_trace.cpp).
For each QSA layer and block size B (cells), with a hot window of the last W cells kept resident:
  - selected cells per row, the share of selected cells outside the hot window (cold);
  - unique cold blocks per verification round (union over the window's rows) vs the per-row sum (reuse across verify rows);
  - device-cache hit rates of the cold blocks for LRU caches of C blocks per layer, and reuse distances (windows since a block
    was last selected);
  - transfer volume per round (bytes of the cold blocks the LRU cache misses) and an estimated PCIe time from measured
    gather bandwidth (--gbps, from pcie.json) plus a per-round fixed latency (--lat-us).
Batch traces: rows are grouped per slot by their step sequence (a slot's rows are consecutive positions); each slot is analysed
as its own stream. Output: JSON on stdout (and --out)."""
import argparse, collections, json, struct, sys
import numpy as np
ap = argparse.ArgumentParser()
ap.add_argument("trace", nargs="+"); ap.add_argument("--blocks", default="4,16,64"); ap.add_argument("--hot", default="4096,16384")
ap.add_argument("--cache", default="0,512,2048,8192", help="LRU cache sizes in blocks per layer and stream")
ap.add_argument("--cell-bytes", type=float, default=736.0, help="K+V bytes of one cell of one QSA layer (NVFP4)")
ap.add_argument("--gbps", type=float, default=20.0); ap.add_argument("--lat-us", type=float, default=10.0); ap.add_argument("--out")
a = ap.parse_args()

def windows(path):
    f = open(path, "rb")
    while True:
        m = f.read(4)
        if len(m) < 4: return
        assert m == b"QTR1", m
        tag, rows = struct.unpack("<ii", f.read(8)); pos0, = struct.unpack("<q", f.read(8)); n, = struct.unpack("<i", f.read(4))
        layers = {}
        for _ in range(n):
            l, cap = struct.unpack("<ii", f.read(8))
            step = np.frombuffer(f.read(4 * rows), dtype="<i4").tolist()
            sel = np.frombuffer(f.read(4 * rows * cap), dtype="<i4").reshape(rows, cap)
            layers[l] = (step, sel)
        yield tag, rows, pos0, layers

def split_rows(step):
    """groups of row indices of one stream: consecutive steps +1 (a slot's window rows)"""
    groups, cur = [], [0]
    for r in range(1, len(step)):
        if step[r] == step[r - 1] + 1: cur.append(r)
        else: groups.append(cur); cur = [r]
    groups.append(cur); return groups

blocks = [int(x) for x in a.blocks.split(",")]; hots = [int(x) for x in a.hot.split(",")]; caches = [int(x) for x in a.cache.split(",")]
# state per (layer, stream key, B, W, C): LRU OrderedDict of block -> last window index
lru = collections.defaultdict(collections.OrderedDict)
agg = collections.defaultdict(lambda: collections.defaultdict(float))
reuse_hist = collections.defaultdict(collections.Counter)
nwin = 0; meta = {"windows": 0, "rows": 0, "tags": collections.Counter(), "max_step": 0}
for path in a.trace:
    for tag, rows, pos0, layers in windows(path):
        nwin += 1; meta["windows"] += 1; meta["rows"] += rows; meta["tags"][tag] += 1
        for l, (step, sel) in layers.items():
            groups = split_rows(step) if tag == 1 else [list(range(rows))]
            for gi, g in enumerate(groups):
                key = (l, gi if tag == 1 else 0)
                n_kv = max(step[r] for r in g) + 1; meta["max_step"] = max(meta["max_step"], n_kv)
                M = sel[g]; valid = M >= 0
                for B in blocks:
                    for W in hots:
                        cold_lo = n_kv - W
                        cold = valid & (M < cold_lo)
                        blk = np.where(cold, M // B, -1)
                        rowsum = sum(int(np.unique(r[r >= 0]).size) for r in blk)
                        union = set(np.unique(blk[blk >= 0]).tolist())
                        k = (l, B, W)
                        agg[k]["rounds"] += 1
                        agg[k]["sel_cells"] += int(valid.sum())
                        agg[k]["cold_cells"] += int(cold.sum())
                        agg[k]["rows"] += len(g)
                        agg[k]["cold_blocks_rowsum"] += rowsum
                        agg[k]["cold_blocks_union"] += len(union)
                        agg[k]["n_kv"] += n_kv
                        for C in caches:
                            od = lru[(key, B, W, C)]
                            miss = 0
                            for blk in union:
                                if blk in od:
                                    if C == caches[-1]: reuse_hist[(l, B, W)][min(nwin - od[blk], 64)] += 1
                                    od.move_to_end(blk); od[blk] = nwin
                                else:
                                    miss += 1; od[blk] = nwin
                                    if C == 0: od.pop(blk)
                                    elif len(od) > C: od.popitem(last=False)
                            agg[(l, B, W, C)]["miss_blocks"] += miss
                            agg[(l, B, W, C)]["rounds"] += 1
res = {"meta": {**meta, "tags": dict(meta["tags"])}, "params": vars(a), "layers": {}}
for (l, B, W), v in sorted((k, v) for k, v in agg.items() if len(k) == 3):
    r = v["rounds"]
    e = {"rounds": int(r), "mean_n_kv": v["n_kv"] / r, "sel_cells_per_row": v["sel_cells"] / v["rows"], "cold_share": v["cold_cells"] / max(1, v["sel_cells"]),
         "cold_blocks_per_round_union": v["cold_blocks_union"] / r, "cold_blocks_per_round_rowsum": v["cold_blocks_rowsum"] / r,
         "row_reuse_factor": v["cold_blocks_rowsum"] / max(1, v["cold_blocks_union"]), "cache": {}}
    for C in caches:
        m = agg[(l, B, W, C)]
        mb = m["miss_blocks"] / m["rounds"]; byt = mb * B * a.cell_bytes
        e["cache"][C] = {"miss_blocks_per_round": mb, "hit_rate": 1 - m["miss_blocks"] / max(1, v["cold_blocks_union"]),
                         "bytes_per_round": byt, "est_us_per_round": (byt / (a.gbps * 1e3)) + (a.lat_us if mb > 0 else 0)}
    h = reuse_hist[(l, B, W)]; tot = sum(h.values())
    e["reuse_distance_windows"] = {d: c / tot for d, c in sorted(h.items())[:12]} if tot else {}
    res["layers"].setdefault(str(l), {})[f"B{B}_W{W}"] = e
# all-layer totals per (B, W, C): bytes and estimated us per round, summed over the QSA layers (one round of every layer)
tot = collections.defaultdict(lambda: [0.0, 0.0])
for l, d in res["layers"].items():
    for bw, e in d.items():
        for C, c in e["cache"].items():
            tot[f"{bw}_C{C}"][0] += c["bytes_per_round"]; tot[f"{bw}_C{C}"][1] += c["est_us_per_round"]
res["all_layers_per_round"] = {k: {"bytes": v[0], "est_us": v[1]} for k, v in sorted(tot.items())}
out = json.dumps(res, indent=1)
if a.out: open(a.out, "w").write(out)
print(json.dumps({"meta": res["meta"], "all_layers_per_round": res["all_layers_per_round"]}, indent=1))

#!/usr/bin/env python3
"""B1 graph-level critical path from an index copy of the nsys sqlite (never raw). numpy-vectorised; slices of scheduler iterations go to a process pool.
usage: b1_graph_critical_path.py SQLITE_COPY EVENTS_JSONL OUT_JSON"""
import json, sqlite3, sys
import numpy as np
from concurrent.futures import ProcessPoolExecutor

import os
W = int(os.environ.get("WF2_WORKERS", "16"))
G = EVS = None


def load(path):
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    g = np.array(c.execute("select start,end,graphId from CUPTI_ACTIVITY_KIND_GRAPH_TRACE order by start").fetchall(), dtype=np.int64)
    s = np.array(c.execute("select r.start,r.end from CUPTI_ACTIVITY_KIND_RUNTIME r join StringIds n on n.id=r.nameId "
                           "where n.value like 'cudaStreamSynchronize%' order by r.start").fetchall(), dtype=np.int64)
    return g, s


def overlap(a, t0, t1):
    if not len(a):
        return 0.0
    return float(np.clip(np.minimum(a[:, 1], t1) - np.maximum(a[:, 0], t0), 0, None).sum())


def init(g, evs):
    global G, EVS
    G, EVS = g, evs


def work(rng):
    lo, hi = rng
    g, s = G
    res = []
    for e in EVS[lo:hi]:
        t0, t1 = e["t_ns"], e["t_end_ns"]
        gg = g[(g[:, 0] < t1) & (g[:, 1] > t0)]
        ss = s[(s[:, 0] < t1) & (s[:, 1] > t0)]
        res.append((t1 - t0, overlap(gg, t0, t1), overlap(ss, t0, t1),
                    float(gg[:, 0].min() - t0) if len(gg) else np.nan, float(t1 - gg[:, 1].max()) if len(gg) else np.nan, len(gg)))
    return res


def main(sql, ev, out_path):
    global G, EVS
    EVS = [json.loads(l) for l in open(ev)]
    G = load(sql)
    n = len(EVS)
    step = max(1, n // (W * 4))
    chunks = [(i, min(n, i + step)) for i in range(0, n, step)]
    with ProcessPoolExecutor(W, initializer=init, initargs=(G, EVS)) as ex:
        parts = list(ex.map(work, chunks))
    a = np.array([r for p in parts for r in p], dtype=float)
    dur, busy, sync, lead, tail, ng = a.T
    t0 = np.array([e["t_ns"] for e in EVS], float)
    t1 = np.array([e["t_end_ns"] for e in EVS], float)
    gap = t0[1:] - t1[:-1]
    inb = gap < 5e7
    out = {"iterations": n, "iter_ms": {"median": float(np.median(dur) / 1e6), "p95": float(np.percentile(dur, 95) / 1e6)},
           "graph_busy_share_of_iteration": float(busy.sum() / dur.sum()),
           "host_sync_share_of_iteration": float(sync.sum() / dur.sum()),
           "gpu_idle_inside_iteration_ms_median": float(np.median(dur - busy) / 1e6),
           "lead_ms_median": float(np.nanmedian(lead) / 1e6), "tail_ms_median": float(np.nanmedian(tail) / 1e6),
           "graphs_per_iteration": {"min": int(ng.min()), "max": int(ng.max()), "median": float(np.median(ng))},
           "inter_iteration_gap_us_in_burst": {"median": float(np.median(gap[inb]) / 1e3), "p95": float(np.percentile(gap[inb], 95) / 1e3), "n": int(inb.sum())},
           "note": "graph-level trace only: no kernel or node rows; the host synchronisation wait is the GPU graph execution being waited for"}
    json.dump(out, open(out_path, "w"), indent=1, sort_keys=True)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])

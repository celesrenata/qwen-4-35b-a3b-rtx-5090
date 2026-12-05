#!/usr/bin/env python3
"""HC-FIRE: reconcile hc8 launches of an Nsight Systems decode trace with the model's layer count, per CUDA graph. CPU only; reads one file.
A hyper-connection read is three kernels (hc8_norm, hc8_down, hc8_up). A verify graph holds one read per attention half and per FFN half
of every layer plus one for the output head: 81 = 2 x 40 + 1 reads, 243 = 3 x 81 kernel nodes. A draft (MTP) graph holds 3 reads (9 nodes).
Launches are counted as distinct correlation ids of the graph's kernels (one per cudaGraphLaunch); `graphId` is the graph executable.
    python3 tools/wildfire/hc_reconcile.py TRACE.sqlite [--layers 40] [--json]
Exit 1 if a graph's per-launch node count is neither a verify graph's 3 x (2 x layers + 1) nor a draft graph's 9.
Evidence class: trace-measured launches. Which source line issues each read is source-derived (docs/HC_FIRE_ANALYSIS.md)."""
from __future__ import annotations
import argparse
import collections
import json
import sqlite3
import sys

OPS = ("hc8_norm_kernel", "hc8_down_kernel", "hc8_up_kernel")


def reconcile(db: str, layers: int = 40) -> dict:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    ids = {v: i for i, v in con.execute("select id, value from StringIds") if v in OPS}
    rows = con.execute(
        "select graphId, shortName, correlationId, graphNodeId, end - start from CUPTI_ACTIVITY_KIND_KERNEL "
        f"where shortName in ({','.join('?' * len(ids))})", list(ids.values())).fetchall() if ids else []
    con.close()
    op_of = {i: v for v, i in ids.items()}
    verify_reads, draft_reads = 2 * layers + 1, 3
    per: dict = {}
    dur = collections.defaultdict(lambda: [0, 0])
    eager = collections.Counter()
    for gid, sn, corr, node, d in rows:
        op = op_of[sn]
        dur[op][0] += 1
        dur[op][1] += d
        if gid is None:
            eager[op] += 1
            continue
        g = per.setdefault(gid, {"launch_ids": set(), "nodes": set(), "ops": collections.Counter(), "ns": 0})
        g["launch_ids"].add(corr)
        g["nodes"].add(node)
        g["ops"][op] += 1
        g["ns"] += d
    graphs, problems = {}, []
    for gid, g in sorted(per.items()):
        n = len(g["launch_ids"])
        total = sum(g["ops"].values())
        nodes_per_launch = total / n
        reads_per_launch = {op: g["ops"][op] / n for op in OPS}
        kind = "verify" if nodes_per_launch == 3 * verify_reads else "draft" if nodes_per_launch == 3 * draft_reads else "unclassified"
        if kind == "unclassified" or len(set(reads_per_launch.values())) != 1:
            problems.append(f"graph {gid}: {nodes_per_launch} hc8 nodes per launch, per op {reads_per_launch}")
        graphs[str(gid)] = {"kind": kind, "launches": n, "hc8_kernels": total, "distinct_nodes": len(g["nodes"]),
                            "kernels_per_launch": nodes_per_launch, "reads_per_launch": reads_per_launch,
                            "hc8_ns_per_launch": g["ns"] / n}
    verify = [g for g in graphs.values() if g["kind"] == "verify"]
    nv = sum(g["launches"] for g in verify)
    return {"layers": layers, "expected_verify_reads": verify_reads, "expected_verify_kernels": 3 * verify_reads,
            "expected_draft_kernels": 3 * draft_reads, "formula": f"3 x ({layers} x 2 + 1) = {3 * verify_reads}",
            "graphs": graphs, "verify_launches": nv,
            "draft_launches": sum(g["launches"] for g in graphs.values() if g["kind"] == "draft"),
            "total_graph_hc8_kernels": sum(g["hc8_kernels"] for g in graphs.values()),
            "eager_hc8_kernels": dict(eager),
            "mean_ns_per_kernel": {op: (dur[op][1] / dur[op][0] if dur[op][0] else None) for op in OPS},
            "mean_hc8_ms_per_verify_launch": (sum(g["hc8_ns_per_launch"] * g["launches"] for g in verify) / nv / 1e6) if nv else None,
            "problems": problems}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sqlite")
    ap.add_argument("--layers", type=int, default=40)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = reconcile(a.sqlite, a.layers)
    if a.json:
        print(json.dumps(r, indent=1, sort_keys=True))
    else:
        print(f"expected per verify launch: {r['formula']} kernels; draft graph: {r['expected_draft_kernels']}")
        for gid, g in r["graphs"].items():
            print(f"graphId {gid:>3} {g['kind']:<10} launches {g['launches']:>3}  hc8 kernels {g['hc8_kernels']:>5}  per launch {g['kernels_per_launch']:g}  "
                  f"nodes {g['distinct_nodes']}  hc8 {g['hc8_ns_per_launch'] / 1e6:.3f} ms/launch")
        print(f"graph kernels {r['total_graph_hc8_kernels']}, eager {r['eager_hc8_kernels']}, mean ns {r['mean_ns_per_kernel']}")
        print(f"mean hc8 time per verify launch {r['mean_hc8_ms_per_verify_launch']} ms (kernel time, not elapsed)")
        for p in r["problems"]:
            print("PROBLEM", p)
    return 1 if r["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())

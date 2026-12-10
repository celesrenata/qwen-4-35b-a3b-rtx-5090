#!/usr/bin/env python3
"""LV-02C: the kernel comparison table (markdown) from lv02_expert_bench JSON lines, two repeats merged.
  lv02c_table.py BENCH_1.jsonl [BENCH_2.jsonl] [--rows 1,2,6,...] [--title TEXT]
One row per (R, kernel): us per call (mean of the repeats, spread between them), GB/s of unique expert bytes, share of the roofline_read kernel's time,
error against the FP64 reference and against the deployed control, numerics verdict.  Rows R = 1, 2 are the native narrow geometry, R >= 6 the wide
speculative one; the table is split there."""
import argparse, json, pathlib, statistics
ap = argparse.ArgumentParser()
ap.add_argument("bench", nargs="+"); ap.add_argument("--rows", default=""); ap.add_argument("--title", default="")
ap.add_argument("--kernels", default="", help="comma list of kernels to show (default all)")
a = ap.parse_args()
by = {}
for f in a.bench:
    for line in pathlib.Path(f).read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            by.setdefault(r["R"], {}).setdefault(r["kernel"], []).append(r)
want = [int(x) for x in a.rows.split(",")] if a.rows else sorted(by)
ORDER = ["roofline_read", "control_tile", "control_dp4a", "f16_m1", "f16_m2", "fused_f16_m2", "fp4t1_m1", "fp4t2_m1", "fp4t2_m2", "fused_fp4t2_m2"]
print(f"### {a.title}" if a.title else "")
for name, sel in (("Native narrow geometry (R = 1, 2)", lambda R: R <= 2), ("Wide speculative geometry (R >= 6)", lambda R: R >= 6)):
    Rs = [R for R in want if R in by and sel(R)]
    if not Rs:
        continue
    print(f"\n**{name}**\n")
    print("| R | rows/expert | kernel | us | spread | GB/s | of roofline | err vs FP64 | err vs control_tile | numerics |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for R in Rs:
        ks = by[R]
        roof = statistics.mean(r["us"] for r in ks["roofline_read"]) if "roofline_read" in ks else None
        for k in [k for k in ORDER if k in ks and (not a.kernels or k in a.kernels.split(","))]:
            rs = ks[k]
            us = statistics.mean(r["us_prep"] if k.startswith(("f", "fp")) else r["us"] for r in rs)
            sp = (max((r["us_prep"] if k.startswith(("f", "fp")) else r["us"]) for r in rs) - min((r["us_prep"] if k.startswith(("f", "fp")) else r["us"]) for r in rs))
            gbs = rs[0]["bytes"] / (us * 1e-6) / 1e9
            share = f"{100 * roof / us:.0f}%" if roof else ""
            num = "" if k.startswith("roofline") else ("control" if k.startswith("control_") else ("ok" if all(r["num_ok"] for r in rs) else "worse than control"))
            ref = "" if k.startswith("roofline") else f"{statistics.mean(r['rel_ref'] for r in rs):.1e}"
            ctl = "" if k.startswith(("roofline", "control_tile")) else f"{statistics.mean(r['rel_ctl'] for r in rs):.1e}"
            print(f"| {R} | {rs[0]['rows_per_expert']:.2f} | {k} | {us:.1f} | {sp:.1f} | {gbs:.0f} | {share} | {ref} | {ctl} | {num} |")
print("\nus of the candidates includes their activation preparation (`us_prep`); control_tile prepares inside its first kernel; roofline_read reads the plan's unique blobs only.")

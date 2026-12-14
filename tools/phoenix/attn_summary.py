#!/usr/bin/env python3
"""Median / max over the slots of attn_analyze.py's JSON: GPU kernels and emulation stages against FP64."""
import json, sys, statistics as st
rs = [r for r in json.load(open(sys.argv[1])) if not r.get("empty")]
def row(name, xs): print("%-28s median %.3g  max %.3g" % (name, st.median(xs), max(xs)))
print("slots", len(rs), "rows", sum(r["n_q"] for r in rs), "seg", sum(r["seg"] for r in rs))
row("gpu scalar vs fp64", [r["gpu_scalar_vs_ref"] for r in rs])
row("gpu tc vs fp64", [r["gpu_tc_vs_ref"] for r in rs])
for k in rs[0]["emu_vs_ref"]:
    row("emu %s vs fp64" % k, [r["emu_vs_ref"][k] for r in rs])
row("emu q16p16 vs gpu tc", [r["emu_q16p16_vs_gpu_tc"] for r in rs])
row("emu f32 vs gpu scalar", [r["emu_f32_vs_gpu_scalar"] for r in rs])
row("q16 score abs err", [r["q16_score_abs_err_max"] for r in rs])
row("per-head tc rel max", [r["per_head_tc_rel_max"] for r in rs])

#!/usr/bin/env python3
"""Calculated weight bytes streamed per decode step for a RadixArk-style pack (experts NVFP4, everything else BF16), by component,
for batch sizes 1..8, and the resulting bandwidth roofline. [C] only: assumes every dense tensor is read once per step and the
expected number of distinct experts per layer for B independent uniform tokens. Real routing is skewed and real kernels do not
reach the roofline. 1.5 TB/s is the practical floor Inkling's Viper work measured (inkling commit 2fb1233), not a Qwen4 number."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from inventory import load, summarize

RAW = os.path.join(os.path.dirname(__file__), "..", "..", "recon", "raw")
GB = 1e9
by, _ = summarize(load(f"{RAW}/hdr_radix.json"))


def g(c):
    return sum(by[c].values())


dense = {
    "GDN projections (BF16)": g("gdn"),
    "lm_head (BF16)": g("output_head"),
    "hyper-connections (BF16)": g("hyper_connections"),
    "QSA projections (BF16)": g("qsa_attention"),
    "shared experts (BF16)": g("shared_experts"),
    "router (BF16)": g("router"),
    "indexer (BF16)": g("qsa_indexer"),
    "PLE projections (BF16)": g("ple.projections_conv_norm"),
}
E_, K, L = 256, 8, 40
per_expert = 3 * 2048 * 512 * (0.5 + 1 / 16)  # FP4 codes plus one E4M3 byte per 16 values (matches 15.0 GiB codes + 1.875 GiB scales)
gdn_state_rw = 2 * 30 * 32 * 128 * 128 * 4  # read plus write of the FP32 state, per sequence per token
BW = 1.5e12
dn = sum(dense.values())

print("| B | experts GB | dense GB | GDN state r/w GB | total GB per step | GB per token | roofline tok/s at 1.5 TB/s (aggregate) |")
print("|---:|---:|---:|---:|---:|---:|---:|")
for B in (1, 2, 3, 4, 6, 8):
    uniq = E_ * (1 - (1 - K / E_) ** B)
    ex = uniq * per_expert * L
    st = gdn_state_rw * B
    tot = ex + dn + st
    print(f"| {B} | {ex / GB:.3f} | {dn / GB:.3f} | {st / GB:.3f} | {tot / GB:.3f} | {tot / B / GB:.3f} | {B * BW / tot:,.0f} |")

print()
print("| dense component | GB | share of dense |")
print("|---|---:|---:|")
for k, v in sorted(dense.items(), key=lambda kv: -kv[1]):
    print(f"| {k} | {v / GB:.3f} | {100 * v / dn:.1f}% |")

ex1 = K * per_expert * L
print(f"\nB=1: experts {ex1 / GB:.3f} GB are {100 * ex1 / (ex1 + dn + gdn_state_rw):.1f}% of the step's bytes")

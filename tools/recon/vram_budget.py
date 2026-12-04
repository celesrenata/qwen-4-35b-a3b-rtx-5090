#!/usr/bin/env python3
"""VRAM budget for Qwen4-35B-A3B on a 32,607 MiB RTX 5090. Weight bytes come from fetched safetensors headers (recon/raw/hdr_*.json);
KV bytes per cell come from the formulas stated in docs/VRAM_BUDGET.md. Every output line is a calculated estimate, not a measurement."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from inventory import load, summarize
RAW = os.path.join(os.path.dirname(__file__), "..", "..", "recon", "raw")
GIB = 2**30; TOTAL_MIB = 32607
POOL = 1_081_296; SLOTS = 6; SLOT_CAP = 262_144; QSA_LAYERS = 10
TEXT_RESIDENT = ["routed_experts","shared_experts","router","hyper_connections","qsa_attention","qsa_indexer","gdn",
                 "token_embedding","output_head","ple.projections_conv_norm"]
MTP = ["mtp.routed_experts","mtp.other"]
def weights(pack):
    by, _ = summarize(load(f"{RAW}/hdr_{pack}.json"))
    g = lambda cats: sum(sum(by[c].values()) for c in cats if c in by) / GIB
    return g(TEXT_RESIDENT), g(MTP), g(["ple.ngram_table"]), g(["vision"])
# bytes per cell (one token position) per QSA layer: K+V, 2 KV heads, head_dim 256
KV = {"bf16 (2 B/elem)": 2048, "fp8 e4m3, no scales": 1024, "basalt int8 (+1 fp16 scale/64)": 4*(256+4*2),
      "basalt nvfp4 rotated (144 B/head, kv_q4.hpp comment)": 4*144, "vllm native nvfp4 (3.6x smaller than bf16, vendor claim)": round(2048/3.6)}
IDX = {"basalt fp32 pooled /4": 128*4/4, "fp8 pooled /4 (vllm indexer_kv_dtype fp8, scales ignored)": 128/4, "fp8 per-cell (no compression)": 128}
GDN_STATE_MIB = 30 * 32 * 128 * 128 * 4 / 2**20   # fp32 recurrent state, MiB per sequence (v-heads x 128 x 128)
GDN_CONV_MIB = 30 * 8192 * 3 * 4 / 2**20
def main():
    print(f"Device: {TOTAL_MIB} MiB = {TOTAL_MIB/1024:.3f} GiB. Pool target {POOL:,} positions; {SLOTS} slots x {SLOT_CAP:,} cap.")
    print("\n### Resident weights (GiB, text-only, excludes the host-resident n-gram table and vision)")
    print("| pack | text weights | + MTP (BF16) | n-gram table (host) | vision (off) |\n|---|---:|---:|---:|---:|")
    W = {}
    for p, name in (("radix", "RadixArk"), ("lil", "local-inference-lab")):
        t, m, n, v = weights(p); W[p] = (t, m)
        print(f"| {name} | {t:.3f} | {m:.3f} | {n:.3f} | {v:.3f} |")
    print("\n### KV pool at the target (GiB) = per-cell bytes x 10 QSA layers x 1,081,296 positions")
    print("| KV format | B/cell/layer | main KV | + index: " + " | ".join(IDX) + " |\n|---|---:|---:|" + "---:|" * len(IDX))
    for k, b in KV.items():
        kv = b * QSA_LAYERS * POOL / GIB
        print(f"| {k} | {b} | {kv:.2f} | " + " | ".join(f"{kv + i*QSA_LAYERS*POOL/GIB:.2f}" for i in IDX.values()) + " |")
    gdn_state, conv = GDN_STATE_MIB, GDN_CONV_MIB
    print(f"\nGDN recurrent state per sequence: {gdn_state:.1f} MiB state + {conv:.2f} MiB conv = {gdn_state+conv:.1f} MiB; x{SLOTS} = {(gdn_state+conv)*SLOTS:.0f} MiB (excludes host checkpoints)")
    print("\n### Headroom: free GiB after weights + KV(main+fp8 pooled index) + GDN state, before CUDA context / graphs / prefill workspace")
    print("| weights | " + " | ".join(KV) + " |\n|---|" + "---:|" * len(KV))
    for p, mtp in (("radix", 0), ("radix", 1), ("lil", 0), ("lil", 1)):
        t, m = W[p]; w = t + (m if mtp else 0)
        cells = []
        for b in KV.values():
            kv = (b + IDX["fp8 pooled /4 (vllm indexer_kv_dtype fp8, scales ignored)"]) * QSA_LAYERS * POOL / GIB
            cells.append(f"{TOTAL_MIB/1024 - w - kv - (gdn_state+conv)*SLOTS/1024:+.2f}")
        print(f"| {p}{' +MTP' if mtp else ''} ({w:.2f}) | " + " | ".join(cells) + " |")
    print("\n### Positions that fit for a given reserve (context+graphs+workspace), radix text-only, per KV format (fp8 pooled index)")
    for res in (1.5, 2.5, 3.5):
        t, _ = W["radix"]; free = TOTAL_MIB/1024 - t - res - (gdn_state+conv)*SLOTS/1024
        print(f"reserve {res} GiB: " + "; ".join(f"{k.split(' (')[0]}: {int(free*GIB/((b+32)*QSA_LAYERS)):,}" for k, b in KV.items()))
if __name__ == "__main__":
    main()

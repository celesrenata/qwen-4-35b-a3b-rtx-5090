#!/usr/bin/env python3
"""Per-category, per-type byte inventory of a converted Basalt pack, from the pack's own metadata and section table, plus the
decode-step byte budget implied by the pack's actual storage formats. Usage: pack_inventory.py PACK.basalt [basalt/tools dir].
Reads only the pack's section table and its `meta` JSON (no weights)."""
import collections
import json
import os
import re
import sys

PACK = sys.argv[1]
TOOLS = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "..", "..", "third_party", "basalt-patched", "tools")
sys.path.insert(0, TOOLS)
from model_file import ModelFile  # noqa: E402

GIB, GB = 2**30, 1e9
m = ModelFile(PACK)
meta = json.loads(m.read("meta"))


def category(n):
    if n.startswith("per_layer_token_embd"):
        return "ple.ngram_table"
    if n == "token_embd.weight":
        return "token_embedding"
    if n == "output.weight":
        return "output_head"
    if ".ple_" in n:
        return "ple.projections"
    if "hc_" in n:
        return "hyper_connections"
    if ".indexer." in n:
        return "qsa_indexer"
    if re.search(r"\.attn_(q|k|v|output)\.", n):
        return "qsa_attention"
    if re.search(r"\.(attn_qkv|attn_gate|ssm_)", n):
        return "gdn"
    if "shexp" in n or "ffn_gate_inp" in n:
        return "shared_expert_and_router"
    return "other:" + re.sub(r"\d+", "N", n)


by = collections.defaultdict(lambda: collections.defaultdict(int))
for n, v in meta["tensors"].items():
    by[category(n)][v["type"]] += v["bytes"]

print(f"## Sections of {os.path.basename(PACK)}")
print("| section | GiB |\n|---|---:|")
for n, (_, size, _) in m.sections.items():
    print(f"| {n} | {size / GIB:.4f} |")
print(f"| **file total** | {sum(s for _, s, _ in m.sections.values()) / GIB:.3f} |")

print("\n## Tensors recorded in `meta` (the main stack, `dense` and `gguf` sections), by category and storage type")
print("| category | storage types (GiB) | total GiB |\n|---|---|---:|")
tot = collections.Counter()
for c in sorted(by, key=lambda k: -sum(by[k].values())):
    b = sum(by[c].values())
    tot[c] = b
    print(f"| {c} | " + ", ".join(f"{t} {x / GIB:.4f}" for t, x in sorted(by[c].items(), key=lambda kv: -kv[1])) + f" | {b / GIB:.4f} |")

experts = m.sections["experts"][1]
hc8 = m.sections["hc8"][1]
mtp = m.sections["mtp/dense"][1] + m.sections["mtp/experts"][1]
table = tot["ple.ngram_table"]
resident = sum(v for k, v in tot.items() if k != "ple.ngram_table") + experts + hc8
print(f"\nGPU-resident text weights in this pack [C from section sizes]: tensors {(sum(tot.values()) - table) / GIB:.3f} + experts {experts / GIB:.3f} + hc8 {hc8 / GIB:.3f} = **{resident / GIB:.3f} GiB**; MTP sections add {mtp / GIB:.3f} GiB; PLE table (host) {table / GIB:.3f} GiB.")

print("\n## Decode-step bytes implied by this pack's storage formats (every dense tensor read once; hc8 read instead of BF16 HC) [C]")
dense = {c: sum(by[c].values()) for c in by if not c.startswith("ple.ngram") and c not in ("token_embedding", "hyper_connections") and not c.startswith("other")}
dense["hc8 (INT8 copy read by decode)"] = hc8
dense["output_head"] = sum(by["output_head"].values())
E_, K, L = 256, 8, 40
per_expert = experts / (L * E_)
dn = sum(dense.values())
BW = 1.5e12
print("| B | experts GB | dense GB | GDN state r/w GB | GB per step | roofline tok/s at 1.5 TB/s |\n|---:|---:|---:|---:|---:|---:|")
st1 = 2 * 30 * 32 * 128 * 128 * 4
for B in (1, 2, 3, 4, 6, 8):
    uniq = E_ * (1 - (1 - K / E_) ** B)
    ex = uniq * L * per_expert
    tot_b = ex + dn + st1 * B
    print(f"| {B} | {ex / GB:.3f} | {dn / GB:.3f} | {st1 * B / GB:.3f} | {tot_b / GB:.3f} | {B * BW / tot_b:,.0f} |")
print("\n| dense component | GB |\n|---|---:|")
for k, v in sorted(dense.items(), key=lambda kv: -kv[1]):
    print(f"| {k} | {v / GB:.3f} |")
print("\nCheckpoint record:", json.dumps(meta["checkpoint"])[:900])
print("MTP record:", json.dumps(meta["mtp"]))

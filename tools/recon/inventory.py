#!/usr/bin/env python3
"""Classify checkpoint tensors from fetched safetensors headers and sum bytes per category/dtype."""
import json, math, re, sys, collections
BYTES = {"BF16":2,"F16":2,"F32":4,"F8_E4M3":1,"F8_E5M2":1,"U8":1,"I8":1,"I64":8,"I32":4,"F8_E8M0":1,"U32":4}
def nbytes(v): return math.prod(v["shape"]) * BYTES[v["dtype"]] if v["shape"] else BYTES[v["dtype"]]
def cat(n):
    if n.startswith("model.visual."): return "vision"
    if n.startswith("mtp."):
        if ".mlp.experts." in n: return "mtp.routed_experts"
        return "mtp.other"
    if "ple.ple_embedding.ngram_embedding" in n: return "ple.ngram_table"
    if ".ple." in n: return "ple.projections_conv_norm"
    if ".mlp.experts." in n: return "routed_experts"
    if ".mlp.shared_expert" in n: return "shared_experts"
    if ".mlp.gate." in n: return "router"
    if "hyper_connection" in n: return "hyper_connections"
    if ".self_attn.indexer." in n: return "qsa_indexer"
    if ".self_attn." in n: return "qsa_attention"
    if ".linear_attn." in n: return "gdn"
    if n == "lm_head.weight": return "output_head"
    if n == "model.language_model.embed_tokens.weight": return "token_embedding"
    if n.endswith("norm.weight") and "layers" not in n: return "final_norm"
    return "other:" + re.sub(r"\d+", "N", n)
def load(p): return json.load(open(p))["tensors"]
def summarize(t):
    by = collections.defaultdict(lambda: collections.Counter())
    cnt = collections.Counter()
    for n, v in t.items():
        c = cat(n); by[c][v["dtype"]] += nbytes(v); cnt[c] += 1
    return by, cnt
if __name__ == "__main__":
    for p in sys.argv[1:]:
        t = load(p); by, cnt = summarize(t)
        tot = sum(sum(c.values()) for c in by.values())
        print(f"\n## {p}: {len(t)} tensors, {tot/2**30:.3f} GiB")
        for c in sorted(by, key=lambda k: -sum(by[k].values())):
            print(f"{c:28s} n={cnt[c]:6d} {sum(by[c].values())/2**30:9.4f} GiB  " + ", ".join(f"{d}:{b/2**30:.4f}" for d, b in by[c].items()))

#!/usr/bin/env python3
"""Kernel-name to dispatch-family mapping for the node-level Nsight Systems cells of Campaign H (CPU only; reads an nsys sqlite export, starts nothing):
  dispatch_families.py enumerate --sqlite TRACE.sqlite [--json OUT]    launches per (area, family) and the kernel names behind each, plus the names no rule maps
  dispatch_families.py compare --a A.json --b B.json                  families present in one enumeration and not the other (the 1 -> 2 session change)
Why: the dispatch audit (docs/FOXFIRE_DISPATCH_PATH_AUDIT.md) derives from source that the 1 -> 2 session transition changes the GDN mid-layer path (persistent mid chain to the
segment-split recurrence), the attention prelude (per-token to the fused segment prelude for FP16 KV) and the output head (screened `q80p_vhead` to exact rows, `q80p_mmvq` above 8
packed rows), and that the routed experts run integer-dot (dp4a) kernels, not Tensor Core ones. A graph-level trace shows a captured graph as one item; a node-level trace
(`--cuda-graph-trace=node`) shows the kernels inside it, and this mapping turns their names into the families above. The patterns come from the source's function names (work/upstream/basalt
bd262913 and patches 0015-0018); the exported symbol of a kernel is not known until a trace exists, so `unmapped` lists every name no rule matched, and a family absent from an
enumeration is not evidence of absence unless the kernel set is otherwise complete. Expert execution: `integer_dot` kernels are the dp4a `native_gu_*` / `native_down_*` family, `tensor_core`
the `*_mma_*` family; both are reported by launch count, never by time."""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "nsight"))
import parse_nsys as pn  # noqa: E402
import report as nr  # noqa: E402

# (area, family, pattern); first match wins; patterns see the demangled name
RULES: list[tuple[str, str, str]] = [
    ("expert", "tensor_core", r"native_\w*mma\w*|mmvq_\w*mma\w*|\bmma_\w*kernel"),
    ("expert", "integer_dot", r"native_(gu|down)_\w*kernel|native_(gu|down)\w*_kernel"),
    ("expert", "support", r"native_(quantize_q8_1|swiglu\w*)_kernel|route(_plan|_prior)?\b"),
    ("moe_tail", "device_planned", r"\bdm_\w*kernel"),
    ("gdn_mid_layer", "mid_chain", r"mid_chain"),
    ("gdn_mid_layer", "seg_split_recurrence", r"gdn_rec\w*seg|dec_gdn_rec_seg\w*"),
    ("gdn_mid_layer", "fused_recurrence", r"dec_gdn_rec\w*"),
    ("gdn_mid_layer", "multi_launch_path", r"gdn_(conv|gate|gates|l2|out_norm|step|commit)\w*|dec_gdn_gates\w*"),
    ("dense", "tensor_core_projection", r"dense_tc\w*"),
    ("dense", "other_projection", r"dense_proj\w*"),
    ("attention_prelude", "segment_prelude", r"qsa_dec_kv_post_seg\w*"),
    ("attention_prelude", "per_token_prelude", r"qsa_dec_kv_post\w*"),
    ("attention_prelude", "fused_prelude", r"qsa_dec_fused\w*"),
    ("attention_prelude", "q_post", r"qsa_dec_q_post\w*|qsa_index\w*|qsa_gate_apply\w*"),
    ("attention", "selection_and_attend", r"qsa_dec_attn\w*|qsa_attend\w*"),
    ("output_head", "screened", r"q80p_(vhead|screen|list|fetch|merge|post|rows)\w*"),
    ("output_head", "exact_mmvq", r"q80p_(mmvq|pack|unpack)\w*|native_(small_)?q80\w*|native_small\w*"),
    ("hyper_connection", "fused_read", r"\bhc_\w+"),
]
_RULES = [(a, f, re.compile(p)) for a, f, p in RULES]


def classify(name: str) -> tuple[str, str] | None:
    short = nr.short(name)
    for a, f, rx in _RULES:
        if rx.search(short) or rx.search(name):
            return a, f
    return None


def enumerate_trace(tr: pn.Trace) -> dict:
    fam: dict[str, dict] = {}
    unmapped: dict[str, int] = {}
    for k in tr.kernels:
        c = classify(k.name)
        if c is None:
            unmapped[nr.short(k.name)] = unmapped.get(nr.short(k.name), 0) + 1
            continue
        d = fam.setdefault(f"{c[0]}/{c[1]}", {"area": c[0], "family": c[1], "launches": 0, "graph_launched": 0, "kernels": {}})
        d["launches"] += 1
        d["graph_launched"] += 1 if k.graph_id else 0
        s = nr.short(k.name)
        d["kernels"][s] = d["kernels"].get(s, 0) + 1
    return {"kernels_total": len(tr.kernels), "kernels_mapped": sum(d["launches"] for d in fam.values()), "families": dict(sorted(fam.items())),
            "unmapped": dict(sorted(unmapped.items(), key=lambda x: -x[1])[:40]), "unmapped_names": len(unmapped),
            "node_level": any(k.graph_id for k in tr.kernels), "note": "launch counts of the profiled interval; a family absent here is absent from the interval, not proven absent from the path"}


def compare(a: dict, b: dict) -> dict:
    fa, fb = set(a["families"]), set(b["families"])
    return {"only_in_a": sorted(fa - fb), "only_in_b": sorted(fb - fa), "in_both": sorted(fa & fb),
            "launches": {k: [a["families"].get(k, {}).get("launches", 0), b["families"].get(k, {}).get("launches", 0)] for k in sorted(fa | fb)}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("enumerate")
    e.add_argument("--sqlite", required=True)
    e.add_argument("--json")
    c = sub.add_parser("compare")
    c.add_argument("--a", required=True)
    c.add_argument("--b", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "enumerate":
        res = enumerate_trace(pn.load(a.sqlite))
    else:
        res = compare(json.loads(pathlib.Path(a.a).read_text()), json.loads(pathlib.Path(a.b).read_text()))
    text = json.dumps(res, indent=1, sort_keys=True)
    if getattr(a, "json", None):
        pathlib.Path(a.json).write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

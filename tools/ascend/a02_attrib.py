#!/usr/bin/env python3
"""ASCEND-02: per-token kernel attribution from one nsys capture (kernels.csv = cuda_gpu_kern_sum, trace.csv = cuda_gpu_trace, summary.json for the token count).
  a02_attrib.py DIR --out FILE.json
Per kernel: microseconds of GPU time per generated token (total time / tokens in the capture). Per component: the sum of its kernels (component rules below, by kernel-name
pattern; every kernel falls in exactly one component, `other` last). Critical path: from trace.csv the capture's span (first kernel start to last kernel end), the union of
kernel intervals (GPU busy), and their difference (GPU idle: host sync, launch gaps), all per token. Runs on esnixi (stdlib only) or the Mac."""
import argparse, csv, json, pathlib, re, sys
COMPONENTS = [   # first match wins; one map for every pack (R0's GGUF kernels and R0M-KV's INT8/FP8 kernels land in the same components)
    ("head", r"q80p_screen|q80p_rows|prefill::i8::.*gemv_kernel"),
    ("hc", r"hc_fused|grouped_up_kernel|combine_stream_down|bf16_f32_mmvf_pair|broadcast_streams"),
    ("act_quant", r"native_quantize_q8_1|w8a8_quantize"),
    ("ple", r"ple_|embed_rows"),
    ("gdn", r"mkmid_a3b|gdn_|conv1d|delta"),
    ("attention", r"attn_|q4_flash|block_scores|block_topk|qsa|rope|kv_post|q_post"),
    ("experts", r"gate_up_tma|down_tma|route_plan|moe|expert"),
    ("dense", r"shexp_q6k|dense_tc|native_i8row|dense_sk|bf16_f32_mmvf_kernel|sigmoid_scale_rows|gemv|mmq|mmvq"),
    ("sampler_misc", r"sampler|copy_|wait_flag|region_copy|combine\(")
]
def component(name):
    for c, pat in COMPONENTS:
        if re.search(pat, name): return c
    return "other"
def short(name):
    n = re.sub(r"\(.*$", "", name.strip('"')); n = re.sub(r"^void ", "", n); return n[:150]
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("--out", required=True); a = ap.parse_args()
    d = pathlib.Path(a.dir); summ = json.loads((d / "summary.json").read_text()); toks = summ["tokens_in_capture"]
    rows = []
    with open(d / "kernels.csv") as f:
        lines = f.read().splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("Time (%)"))
    for r in csv.DictReader(lines[start:]):
        rows.append({"name": short(r["Name"]), "full": r["Name"], "total_ns": float(r["Total Time (ns)"]), "n": int(r["Instances"]), "avg_ns": float(r["Avg (ns)"])})
    per = {}; comp = {}
    for r in rows:
        us = r["total_ns"] / 1000 / toks; c = component(r["full"])
        per[r["name"]] = per.get(r["name"], 0) + us; comp[c] = comp.get(c, 0) + us
        r["component"] = c; r["us_per_token"] = round(us, 2); r["per_token"] = round(r["n"] / toks, 3)
    out = {"tag": summ["tag"], "tokens": toks, "kernel_us_per_token": round(sum(r["total_ns"] for r in rows) / 1000 / toks, 1),
           "components_us_per_token": {k: round(v, 1) for k, v in sorted(comp.items(), key=lambda kv: -kv[1])},
           "kernels": [{k: r[k] for k in ("name", "component", "us_per_token", "per_token")} for r in sorted(rows, key=lambda r: -r["total_ns"])]}
    # critical path from the trace: sweep line over kernel intervals tagged with their component
    ev = []; streams = set()
    with open(d / "trace.csv") as f:
        hdr = None
        for l in f:
            if l.startswith("Start (ns)"): hdr = next(csv.reader([l])); break
        si, di, ni, st = hdr.index("Start (ns)"), hdr.index("Duration (ns)"), hdr.index("Name"), hdr.index("Strm")
        for r in csv.reader(f):
            if len(r) <= ni: continue
            try: s0, du = float(r[si]), float(r[di])
            except ValueError: continue
            c = "memcpy" if r[ni].startswith("[CUDA") else component(r[ni])
            streams.add(r[st]); ev.append((s0, 1, c)); ev.append((s0 + du, -1, c))
    ev.sort(key=lambda e: (e[0], e[1]))
    active = {}; t_prev = ev[0][0]; busy = 0.0; excl = {}; share = {}; multi = 0.0; nact = 0
    for t, k, c in ev:
        dt = t - t_prev
        if dt > 0 and nact > 0:
            busy += dt; live = [x for x, n in active.items() if n > 0]
            if len(live) == 1: excl[live[0]] = excl.get(live[0], 0) + dt
            else: multi += dt
            for x in live: share[x] = share.get(x, 0) + dt / len(live)
        active[c] = active.get(c, 0) + k; nact += k; t_prev = t
    span = ev[-1][0] - ev[0][0]
    f2 = lambda d_: {k: round(v / 1000 / toks, 1) for k, v in sorted(d_.items(), key=lambda kv: -kv[1])}
    out["trace"] = {"streams": len(streams), "span_us_per_token": round(span / 1000 / toks, 1), "busy_union_us_per_token": round(busy / 1000 / toks, 1),
                    "idle_us_per_token": round((span - busy) / 1000 / toks, 1), "overlapped_multi_component_us_per_token": round(multi / 1000 / toks, 1),
                    "exclusive_us_per_token": f2(excl), "fair_share_us_per_token": f2(share)}
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("tag", "tokens", "kernel_us_per_token", "components_us_per_token", "trace")}, indent=1))
if __name__ == "__main__":
    main()

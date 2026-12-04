#!/usr/bin/env python3
"""COMBUSTION Campaign R: runtime breakdown from an Nsight Systems SQLite export (read-only).

Phases: prefill = first to last kernel of the prompt path (namespaces basalt::prefill::, prompt attention, MMQ); decode = every GPU activity after it.
Categories come from kernel names (mapping below, checked against third_party/basalt sources). Dense GEMM and GEMV kernels carry no layer identity,
so they are attributed by context: the nearest category-bearing kernel on the same stream (next one, or the previous one when the next is a
hyper-connection or residual kernel). Those rows are marked `inferred` in the output.

Three time measures per category: cumulative kernel duration (sum, double-counts overlap), elapsed share (each instant of the GPU timeline split
evenly over the activities running then, so the shares add up to the busy time), and the phase's busy and idle time (union of kernels, copies,
memsets). Usage: nsys_breakdown.py TRACE.sqlite OUT.json"""
from __future__ import annotations
import bisect
import json
import re
import sqlite3
import statistics
import sys
from collections import defaultdict

DENSE = re.compile(r"^(nvjet_|splitKreduce|Kernel2$|kernel$|dequant_kernel$|dense_tc_|native_mmvq_multi|native_small_q80|native_q80_mma|"
                   r"native_q6_k_mmvq|bf16_f32_mmvf|gemvx)")
RULES = [  # (category, regex on short name, regex on demangled name or None)
    ("output head", r"^native_small_q80_kernel$", r"."),          # refined by grid below (vocab rows)
    ("sampling", r"^sampler_", None),
    ("expert execution (MMQ, INT8)", r"^(mul_mat_q|mul_mat_q_stream_k_fixup|quantize_mmq_q8_1|copy16_kernel)$", None),
    ("expert execution (MMQ, INT8)", r"^swiglu_kernel$", r"prefill::mmq"),
    ("expert execution (native NVFP4)", r".", r"basalt::prefill::fp4::"),
    ("expert execution (decode, grouped)", r"^(native_gu_multi_kernel|native_down_multi_kernel|swiglu_q8_1_entries_pdl_kernel|resident_plan_kernel|"
     r"quantize_q8_1_kernel|native_swiglu_quantize_q8_1_kernel|gu_grouped_t_kernel|down_grouped_t_kernel|group_resident_kernel)$", None),
    ("expert routing and combine", r"^(route_kernel|route|moe_combine_kernel|combine|sigmoid_scale_rows_kernel|swiglu_pair_kernel)$", None),
    ("GDN recurrence", r"^gdn_(chunk|conv_tiled|prepare|out_norm|gates|conv_hist|step_norm_multi|ab_multi|conv_l2_multi)", None),
    ("state commit and rollback", r"^(gdn_commit|commit_layers|copy_indexed_kernel|copy_i32_from_mapped|copy_i32x3_from_mapped|mtp_step_end)", None),
    ("hyper-connections", r"^(gr_|hc8_|add_streams_broadcast|broadcast_streams)", None),
    ("indexer scoring", r"^block_scores_", None),
    ("top-K selection", r"^block_topk_", None),
    ("sparse attention", r"^(prompt_attn_warp_kernel|attn_chunk_v2|attn_merge_v2|append_blocks|append_tail|append)$", None),
    ("attention prep (q split, RoPE, KV append, gate)", r"^(split_q_kernel|rope_kernel|apply|kv_append_kernel|gate_attn_kernel|q_post_kernel|norm|post)$", None),
    ("PLE transfers and lookup", r"^(ple_|rms_rep_kernel|conv_residual_batch_kernel|broadcast_batch_kernel|gate_kernel|copy_from_mapped_kernel|embed_rows_kernel)", None),
    ("MTP drafting (non-graph)", r"^mtp_", None),
    ("norms and residual", r"^(rms_rows_kernel|gr_broadcast_kernel|copy_i32_kernel|native_quantize_q8_1_kernel|quantize_q8_0_scaled_warp_kernel|wait_flag_ge_kernel)$", None),
]
CONTEXT_OF = {  # what a dense kernel serves, from its nearest category-bearing neighbour
    "GDN recurrence": "GDN projections (inferred)",
    "attention prep (q split, RoPE, KV append, gate)": "attention projections (inferred)",
    "sparse attention": "attention projections (inferred)",
    "indexer scoring": "indexer projections (inferred)",
    "expert routing and combine": "router and shared expert (inferred)",
    "expert execution (decode, grouped)": "router and shared expert (inferred)",
    "expert execution (MMQ, INT8)": "router and shared expert (inferred)",
    "expert execution (native NVFP4)": "router and shared expert (inferred)",
    "PLE transfers and lookup": "PLE projections (inferred)",
    "hyper-connections": "hyper-connections",
}


def classify(short, dem, grid_x):
    if short == "native_small_q80_kernel" and grid_x >= 100000:
        return "output head"
    if DENSE.match(short) and not (short == "native_small_q80_kernel" and grid_x >= 100000):
        return None                       # dense: resolved by context
    for cat, rs, rd in RULES:
        if re.search(rs, short) and (rd is None or re.search(rd, dem)):
            if cat == "output head":
                continue
            return cat
    return "other"


def union(iv):
    iv = sorted(iv)
    out, cur = 0, None
    for s, e in iv:
        if cur is None or s > cur[1]:
            if cur:
                out += cur[1] - cur[0]
            cur = [s, e]
        else:
            cur[1] = max(cur[1], e)
    if cur:
        out += cur[1] - cur[0]
    return out


def gaps(iv, lo, hi):
    iv = sorted(iv)
    res, t = [], lo
    for s, e in iv:
        if s > t:
            res.append((t, s))
        t = max(t, e)
    if hi > t:
        res.append((t, hi))
    return res


def elapsed_share(acts):
    """acts: (start, end, category). Sweep: each elementary interval split evenly over the active activities."""
    ev = []
    for i, (s, e, c) in enumerate(acts):
        ev.append((s, 1, i))
        ev.append((e, -1, i))
    ev.sort()
    active, share, last = set(), defaultdict(float), None
    for t, kind, i in ev:
        if last is not None and active and t > last:
            d = (t - last) / len(active)
            for j in active:
                share[acts[j][2]] += d
        if kind == 1:
            active.add(i)
        else:
            active.discard(i)
        last = t
    return share


def load(db):
    con = sqlite3.connect(db)
    q = lambda sql: con.execute(sql).fetchall()
    ks = q("select k.start, k.end, k.streamId, t.value, d.value, k.gridX, coalesce(k.graphId,0), k.correlationId from CUPTI_ACTIVITY_KIND_KERNEL k "
           "join StringIds t on t.id=k.shortName join StringIds d on d.id=k.demangledName order by k.start")
    mc = q("select start, end, streamId, copyKind, bytes from CUPTI_ACTIVITY_KIND_MEMCPY")
    ms = q("select start, end, streamId from CUPTI_ACTIVITY_KIND_MEMSET")
    rt = q("select r.start, r.end, s.value, r.correlationId from CUPTI_ACTIVITY_KIND_RUNTIME r join StringIds s on s.id=r.nameId")
    return ks, mc, ms, rt


def resolve_dense(ks, cats):
    by_stream = defaultdict(list)
    for i, k in enumerate(ks):
        by_stream[k[2]].append(i)
    out = list(cats)
    for idx in by_stream.values():
        for p, i in enumerate(idx):
            if cats[i] is not None:
                continue
            nxt = next((cats[j] for j in idx[p + 1:p + 40] if cats[j] is not None and cats[j] not in ("norms and residual", "other")), None)
            prv = next((cats[j] for j in reversed(idx[max(0, p - 40):p]) if cats[j] is not None and cats[j] not in ("norms and residual", "other")), None)
            pick = nxt
            if nxt in (None, "hyper-connections") and prv is not None:
                pick = prv
            out[i] = CONTEXT_OF.get(pick, "dense (unattributed)")
            if ks[i][3] == "dequant_kernel":
                out[i] = "dense weight dequant per chunk (Q6_K->FP16)"
    return out


def copy_cat(m):
    """CUPTI copyKind 1 HtoD, 2 DtoH, 8 DtoD. Large HtoD copies in a phase are expert blobs streamed by DMA (largest blob 1.77 MB); small ones are
    PLE rows and control data."""
    kind, nbytes = m[3], m[4]
    if kind == 1:
        return "expert streaming (HtoD DMA)" if nbytes >= 256 * 1024 else "PLE transfers and lookup"
    return {2: "device-to-host copies", 8: "device-to-device copies"}.get(kind, f"memcpy kind {kind}")


def phase_report(name, sel, ks, cats, mc, ms, rt, lo, hi):
    acts = [(ks[i][0], ks[i][1], cats[i]) for i in sel]
    acts += [(m[0], m[1], copy_cat(m)) for m in mc if lo <= m[0] < hi]
    acts += [(m[0], m[1], "memset") for m in ms if lo <= m[0] < hi]
    iv = [(a[0], a[1]) for a in acts]
    busy = union(iv)
    g = gaps(iv, lo, hi)
    cum = defaultdict(float)
    for a in acts:
        cum[a[2]] += a[1] - a[0]
    sh = elapsed_share(acts)
    fam = defaultdict(lambda: [0, 0.0])
    for i in sel:
        f = ks[i][3]
        fam[f][0] += 1
        fam[f][1] += ks[i][1] - ks[i][0]
    sync = defaultdict(lambda: [0, 0.0])
    for r in rt:
        if lo <= r[0] < hi and re.search(r"Synchronize|cudaMemcpy_v|cudaMemcpy$", r[2]):
            sync[r[2]][0] += 1
            sync[r[2]][1] += r[1] - r[0]
    gl = sorted((e - s for s, e in g), reverse=True)
    vol = defaultdict(lambda: [0, 0])
    for m in mc:
        if lo <= m[0] < hi:
            vol[copy_cat(m)][0] += 1
            vol[copy_cat(m)][1] += m[4]
    return {
        "phase": name, "window_ms": (hi - lo) / 1e6, "busy_ms": busy / 1e6, "idle_ms": (hi - lo - busy) / 1e6,
        "cumulative_kernel_ms": sum(ks[i][1] - ks[i][0] for i in sel) / 1e6, "kernels": len(sel),
        "overlap_factor": (sum(a[1] - a[0] for a in acts) / busy) if busy else None,
        "idle_gaps": {"count": len(g), "over_10us": sum(1 for x in gl if x > 10_000), "over_100us": sum(1 for x in gl if x > 100_000),
                      "over_1ms": sum(1 for x in gl if x > 1_000_000), "ms_in_gaps_over_100us": sum(x for x in gl if x > 100_000) / 1e6,
                      "largest_ms": [x / 1e6 for x in gl[:5]]},
        "categories": sorted(({"category": c, "cumulative_ms": cum[c] / 1e6, "elapsed_ms": sh[c] / 1e6, "elapsed_share_of_busy": sh[c] / busy if busy else None}
                              for c in cum), key=lambda x: -x["elapsed_ms"]),
        "top_kernel_families": [{"family": f, "launches": n, "cumulative_ms": t / 1e6} for f, (n, t) in sorted(fam.items(), key=lambda x: -x[1][1])[:15]],
        "copies": {k: {"count": v[0], "MiB": v[1] / 2**20} for k, v in vol.items()},
        "cpu_sync_api": {k: {"calls": v[0], "ms": v[1] / 1e6} for k, v in sorted(sync.items(), key=lambda x: -x[1][1])},
    }


def rounds(ks, cats, rt, lo):
    """Graph launches after prefill: verify window (> 500 kernels), commit graph (5 kernels), MTP draft graph (60-80 kernels)."""
    launch = {r[3]: r[0] for r in rt if r[2].startswith("cudaGraphLaunch") and r[0] >= lo}
    groups = defaultdict(list)
    for i, k in enumerate(ks):
        if k[7] in launch:
            groups[k[7]].append(i)
    seq = []
    for c in sorted(groups, key=lambda c: launch[c]):
        idx = groups[c]
        n = len(idx)
        kind = "verify" if n > 500 else "commit" if n <= 8 else "mtp_draft"
        s, e = min(ks[i][0] for i in idx), max(ks[i][1] for i in idx)
        cs = defaultdict(float)
        for i in idx:
            cs[cats[i]] += ks[i][1] - ks[i][0]
        seq.append({"corr": c, "kind": kind, "kernels": n, "launch_api_ns": launch[c], "first_kernel_ns": s, "last_kernel_ns": e,
                    "launch_latency_us": (s - launch[c]) / 1e3, "span_us": (e - s) / 1e3,
                    "busy_us": union([(ks[i][0], ks[i][1]) for i in idx]) / 1e3, "by_category_us": {k: v / 1e3 for k, v in cs.items()}})
    rnd = []
    for j, x in enumerate(seq):
        if x["kind"] != "verify":
            continue
        nxt = next((y for y in seq[j + 1:] if y["kind"] == "verify"), None)
        parts = [y for y in seq[j + 1:] if nxt is None or y["launch_api_ns"] < nxt["launch_api_ns"]]
        r = {"verify": x, "after": parts}
        if nxt:
            r["period_us"] = (nxt["first_kernel_ns"] - x["first_kernel_ns"]) / 1e3
            tail_end = max([x["last_kernel_ns"]] + [p["last_kernel_ns"] for p in parts])
            r["gpu_idle_before_next_us"] = (nxt["first_kernel_ns"] - tail_end) / 1e3
        rnd.append(r)
    return rnd


def main(db, out):
    ks, mc, ms, rt = load(db)
    cats = [classify(k[3], k[4], k[5]) for k in ks]
    cats = resolve_dense(ks, cats)
    pre = [i for i, k in enumerate(ks) if re.search(r"basalt::prefill::|prompt_attn_warp|mul_mat_q", k[4])]
    p_lo, p_hi = (ks[pre[0]][0], max(ks[i][1] for i in pre)) if pre else (None, None)
    rep = {"trace": db, "kernels_total": len(ks)}
    if pre:
        sel = [i for i, k in enumerate(ks) if p_lo <= k[0] <= p_hi]
        rep["prefill"] = phase_report("prefill", sel, ks, cats, mc, ms, rt, p_lo, p_hi)
    dsel = [i for i, k in enumerate(ks) if p_hi is None or k[0] > p_hi]
    # decode roles from the graph a kernel was launched in: the verify window keeps its component categories; the MTP draft graph and the
    # commit graph are reported as wholes (their kernels are the same families as the target's)
    launch = {r[3] for r in rt if r[2].startswith("cudaGraphLaunch")}
    per_corr = defaultdict(int)
    for i in dsel:
        if ks[i][7] in launch:
            per_corr[ks[i][7]] += 1
    for i in dsel:
        n = per_corr.get(ks[i][7], 0)
        if 8 < n <= 500:
            cats[i] = "MTP drafting (draft graph)"
        elif 0 < n <= 8:
            cats[i] = "state commit and rollback"
        elif n == 0 and ks[i][0] > (p_hi or 0):
            cats[i] = cats[i] + " [outside graphs]"
    if len(dsel) > 100:
        d_lo, d_hi = ks[dsel[0]][0], max(ks[i][1] for i in dsel)
        rep["decode"] = phase_report("decode", dsel, ks, cats, mc, ms, rt, d_lo, d_hi)
        rr = rounds(ks, cats, rt, d_lo)
        full = [r for r in rr if "period_us" in r]
        if full:
            per = [r["period_us"] for r in full]
            med = sorted(full, key=lambda r: r["period_us"])[len(full) // 2]
            rep["rounds"] = {"count": len(rr), "period_us_median": statistics.median(per), "period_us_mean": statistics.mean(per),
                             "period_us_p10_p90": [sorted(per)[len(per) // 10], sorted(per)[(9 * len(per)) // 10]],
                             "verify_span_us_median": statistics.median(r["verify"]["span_us"] for r in full),
                             "verify_launch_latency_us_median": statistics.median(r["verify"]["launch_latency_us"] for r in full),
                             "gpu_idle_between_rounds_us_median": statistics.median(r["gpu_idle_before_next_us"] for r in full),
                             "representative": med}
    json.dump(rep, open(out, "w"), indent=1, default=float)
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

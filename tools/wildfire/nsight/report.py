#!/usr/bin/env python3
"""X-RAY report: turns an Nsight Systems sqlite export (stage 1) into the timing tables and selects kernels for Nsight Compute (stage 2).
    report.py nsys TRACE.sqlite [--out JSON] [--md MD] [--baseline JSON] [--decode-tokens N] [--prefill-tokens N] [--min-gap-us 50]
    report.py select-for-ncu REPORT.json [--top 10] [--out FILE]      prints the ncu --kernel-name regex of the top kernels by busy time
    report.py ncu RAW.csv [--out JSON]                                 per-kernel aggregates and metric classification of `ncu --csv --page raw`
Time rules: wall-clock statements use the union of intervals. `summed_kernel_ns` (overlap counted twice) is reported only beside it and
labelled. `exclusive_ns` shares every overlapped slice between the kernels running in it, so the exclusive times add up to the busy union.
Throughput of a profiled run is always labelled 'instrumented, not production'."""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import metrics as metrics_mod  # noqa: E402
import parse_ncu  # noqa: E402
import parse_nsys as pn  # noqa: E402
ROOT = HERE.parents[2]
KNOWN_FAMILIES_FILE = ROOT / "results" / "firstlight" / "sm120" / "kernel-families.json"
INSTRUMENTED = "instrumented, not production"
PREFILL_RANGES = ("prefill_chunk",)
DECODE_RANGES = ("decode_window", "batch_window")
ROUND_SUBPHASES = ("draft", "verify", "commit", "rollback")
# first match wins; patterns see the demangled name with the namespace
FAMILY_RULES = [
    ("prefill::fp4", r"prefill::fp4::"), ("MMQ", r"prefill::mmq::|mul_mat_q|quantize_mmq|swiglu_clamped_quantize_mmq|stream_k_fixup"),
    ("prefill::other", r"prefill::"), ("vision", r"vision::"),
    ("dm_*", r"\bdm_\w*kernel"), ("native_*", r"\bnative_\w+"), ("gdn_*", r"\bgdn_\w+"), ("hc_*", r"\bhc_\w+"),
    ("attention/indexer", r"attn|attention|flash|kv_post|kv_|block_topk|block_scores|indexer|rope|qsa"),
    ("cublas", r"cublas|cutlass|gemv|gemm|sm\d+_xmma|ampere_|hopper_"),
    ("cub/thrust", r"cub::|thrust::"), ("memory/copy", r"memcpy|memset|copy|region_copy|fill|iota|gather|scatter"),
    ("other", r".*"),
]
_FAMILY_RE = [(n, re.compile(p)) for n, p in FAMILY_RULES]
def family(name: str) -> str:
    for n, r in _FAMILY_RE:
        if r.search(name):
            return n
    return "other"
def short(name: str) -> str:
    """Name without return type, template arguments and parameter list: `void basalt::kernels::dm_gu_kernel<1>(int*)` -> `basalt::kernels::dm_gu_kernel`."""
    n = re.sub(r"^(void|static)\s+", "", name.strip())
    n = n.split("(", 1)[0]
    depth, out = 0, []
    for ch in n:
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth = max(0, depth - 1)
        elif depth == 0:
            out.append(ch)
    return "".join(out).strip()
def _host_t(k: pn.Kernel) -> int:
    return k.launch_start if k.launch_start is not None else k.start
def _in(span, t) -> bool:
    return span.start <= t <= span.end
def _names(spans, names):
    return sorted((s for s in spans if s.name in names), key=lambda s: s.start)
def attribute_phases(tr: pn.Trace):
    """Phase of every kernel: by the NVTX range that is open on the host when the kernel was launched. Without NVTX ranges, by family."""
    pre, dec = _names(tr.nvtx, PREFILL_RANGES), _names(tr.nvtx, DECODE_RANGES)
    phases: list[str] = []
    if pre or dec:
        first = min(s.start for s in pre + dec)
        for k in tr.kernels:
            t = _host_t(k)
            phases.append("prefill" if any(_in(s, t) for s in pre) else "decode" if any(_in(s, t) for s in dec)
                          else "load_and_first_use" if t < first else "between_ranges")
        return phases, "nvtx"
    return ["prefill" if family(k.name).startswith(("prefill", "MMQ")) else "unattributed" for k in tr.kernels], "family_fallback"
def _stats(kernels) -> dict:
    iv = [(k.start, k.end) for k in kernels]
    return {"kernels": len(kernels), "busy_union_ns": pn.union_ns(iv), "summed_kernel_ns": sum(k.dur for k in kernels),
            "span_ns": (max(k.end for k in kernels) - min(k.start for k in kernels)) if kernels else 0}
def _per_name(kernels) -> list[dict]:
    excl = pn.apportion(kernels)
    by: dict[str, list] = {}
    for k in kernels:
        by.setdefault(k.name, []).append(k)
    rows = []
    for n, ks in by.items():
        rows.append({"kernel": n, "short": short(n), "family": family(n), "launches": len(ks), "exclusive_ns": round(excl.get(n, 0.0)),
                     "own_busy_union_ns": pn.union_ns((k.start, k.end) for k in ks), "summed_kernel_ns": sum(k.dur for k in ks),
                     "graph_launched": sum(1 for k in ks if k.graph_id)})
    rows.sort(key=lambda r: (-r["exclusive_ns"], r["kernel"]))
    return rows
def build(tr: pn.Trace, min_gap_ns: int = 50_000, baseline: dict | None = None, baseline_source: str | None = None,
          decode_tokens: int | None = None, prefill_tokens: int | None = None) -> dict:
    ks = tr.kernels
    phases, phase_source = attribute_phases(tr)
    busy = pn.union_ns((k.start, k.end) for k in ks)
    window = (max(k.end for k in ks) - min(k.start for k in ks)) if ks else 0
    rep: dict = {"labels": {"busy_union_ns": "GPU time with at least one kernel running (union over all streams); the only valid kernel wall time",
                            "summed_kernel_ns": "sum of kernel durations; overlapped kernels counted twice; NOT elapsed time",
                            "exclusive_ns": "apportioned busy time: overlapped slices shared equally; sums to busy_union_ns",
                            "throughput": INSTRUMENTED},
                 "missing_tables": tr.missing, "phase_source": phase_source,
                 "totals": {**_stats(ks), "trace_window_ns": window, "idle_ns": window - busy}}
    rows = _per_name(ks)
    rep["hotspots_top10"] = [{**r, "pct_of_busy_union": round(100.0 * r["exclusive_ns"] / busy, 3) if busy else 0.0} for r in rows[:10]]
    rep["kernels_by_name"] = rows
    fam: dict[str, list] = {}
    for k in ks:
        fam.setdefault(family(k.name), []).append(k)
    excl_f = pn.apportion(ks, key=lambda k: family(k.name))
    rep["families"] = sorted(({"family": f, "launches": len(v), "exclusive_ns": round(excl_f.get(f, 0.0)),
                               "own_busy_union_ns": pn.union_ns((k.start, k.end) for k in v), "summed_kernel_ns": sum(k.dur for k in v)}
                              for f, v in fam.items()), key=lambda r: -r["exclusive_ns"])
    try:
        known = set(json.loads(KNOWN_FAMILIES_FILE.read_text()))
        rep["not_in_firstlight_sass_table"] = sorted({short(k.name) for k in ks} - {short(n) for n in known})[:50]
    except OSError:
        rep["not_in_firstlight_sass_table"] = None
    by_phase: dict[str, list] = {}
    for k, p in zip(ks, phases):
        by_phase.setdefault(p, []).append(k)
    rep["phases"] = {p: {**_stats(v), "top5": [{"kernel": r["short"], "family": r["family"], "exclusive_ns": r["exclusive_ns"]} for r in _per_name(v)[:5]]}
                     for p, v in sorted(by_phase.items())}
    # inclusive: NVTX ranges (host span) with the GPU work launched inside them
    inc: dict[str, dict] = {}
    for s in tr.nvtx:
        inner = [k for k in ks if _in(s, _host_t(k))]
        e = inc.setdefault(s.name, {"ranges": 0, "host_ns": 0, "kernels": 0, "gpu_busy_union_ns": 0, "gpu_span_ns": 0})
        st = _stats(inner)
        e["ranges"] += 1
        e["host_ns"] += s.end - s.start
        e["kernels"] += st["kernels"]
        e["gpu_busy_union_ns"] += st["busy_union_ns"]
        e["gpu_span_ns"] += st["span_ns"]
    rep["inclusive_nvtx"] = inc
    # per verification round
    rounds = _names(tr.nvtx, DECODE_RANGES)
    rr = []
    for i, r in enumerate(rounds):
        inner = [k for k in ks if _in(r, _host_t(k))]
        sub = {}
        for sp in tr.nvtx:
            if sp.name in ROUND_SUBPHASES and sp.start >= r.start and sp.end <= r.end:
                sub[sp.name] = sub.get(sp.name, 0) + sp.end - sp.start
        rr.append({"round": i, "range": r.name, "host_ns": r.end - r.start, **_stats(inner),
                   "sync_wait_ns": pn.union_ns((s.start, s.end) for s in tr.syncs if s.start >= r.start and s.end <= r.end),
                   "host_subranges_ns": sub})
    rep["rounds"] = {"count": len(rr), "note": "subranges draft/verify/commit/rollback appear only if the engine emits such NVTX ranges; "
                     "otherwise a round is one decode_window/batch_window range", "per_round": rr[:200],
                     "median_busy_union_ns": sorted(x["busy_union_ns"] for x in rr)[len(rr) // 2] if rr else None}
    rep["gpu_idle_gaps"] = {"min_gap_ns": min_gap_ns, "count": len(g := pn.gaps(ks, min_gap_ns)), "total_ns": sum(b - a for a, b in g),
                            "largest_ns": sorted((b - a for a, b in g), reverse=True)[:10]}
    h2d = [c for c in tr.copies if c.kind == "H2D"]
    rep["memcpy"] = {"by_kind": {kind: {"copies": sum(1 for c in tr.copies if c.kind == kind), "bytes": sum(c.bytes for c in tr.copies if c.kind == kind),
                                        "busy_union_ns": pn.union_ns((c.start, c.end) for c in tr.copies if c.kind == kind)}
                                 for kind in sorted({c.kind for c in tr.copies})},
                     "ple_h2d_note": "all H2D copies; per-layer embedding transfers are included but the engine does not name them",
                     "h2d_pinned_bytes": sum(c.bytes for c in h2d if c.pinned_src), "h2d_pageable_bytes": sum(c.bytes for c in h2d if not c.pinned_src)}
    rep["graph_launches"] = {"count": len(tr.graph_launches), "kernels_inside_graphs": sum(1 for k in ks if k.graph_id)}
    rep["cpu_sync"] = {"count": len(tr.syncs), "busy_union_ns": pn.union_ns((s.start, s.end) for s in tr.syncs)}
    # unprofiled control
    dec_win = sum(s.end - s.start for s in _names(tr.nvtx, DECODE_RANGES))
    pre_win = sum(s.end - s.start for s in _names(tr.nvtx, PREFILL_RANGES))
    prof = {"label": INSTRUMENTED, "decode_range_host_ns": dec_win, "prefill_range_host_ns": pre_win,
            "decode_tokens_given": decode_tokens, "prefill_tokens_given": prefill_tokens,
            "decode_tokens_per_s": (decode_tokens / (dec_win / 1e9)) if decode_tokens and dec_win else None,
            "prefill_tokens_per_s": (prefill_tokens / (pre_win / 1e9)) if prefill_tokens and pre_win else None}
    ctl = {"baseline_source": baseline_source, "baseline": baseline, "profiled": prof, "ratios_profiled_over_baseline": {}}
    if baseline:
        for key, pk in (("decode_tokens_per_s", "decode_tokens_per_s"), ("prefill_tokens_per_s", "prefill_tokens_per_s")):
            if isinstance(baseline.get(key), (int, float)) and prof.get(pk):
                ctl["ratios_profiled_over_baseline"][key] = prof[pk] / baseline[key]
    else:
        ctl["status"] = "no unprofiled baseline supplied (FEAT-005 numbers); profiled throughput is " + INSTRUMENTED
    rep["unprofiled_control"] = ctl
    return rep
def to_markdown(rep: dict) -> str:
    t = rep["totals"]
    L = ["# X-RAY stage-1 report", "", f"Phase source: `{rep['phase_source']}`. Missing tables: {rep['missing_tables'] or 'none'}.", "",
         f"GPU trace window {t['trace_window_ns'] / 1e6:.3f} ms, busy union {t['busy_union_ns'] / 1e6:.3f} ms, idle {t['idle_ns'] / 1e6:.3f} ms. "
         f"Summed kernel time {t['summed_kernel_ns'] / 1e6:.3f} ms (overlap counted twice; not elapsed time).", "",
         "## Top ten kernels by exclusive (apportioned) busy time", "", "| kernel | family | launches | exclusive ms | % of busy union | own busy union ms | summed ms (not wall) |", "|---|---|---|---|---|---|---|"]
    for r in rep["hotspots_top10"]:
        L.append(f"| `{r['short']}` | {r['family']} | {r['launches']} | {r['exclusive_ns'] / 1e6:.3f} | {r['pct_of_busy_union']} | "
                 f"{r['own_busy_union_ns'] / 1e6:.3f} | {r['summed_kernel_ns'] / 1e6:.3f} |")
    L += ["", "## Kernel families", "", "| family | launches | exclusive ms | own busy union ms |", "|---|---|---|---|"]
    L += [f"| {r['family']} | {r['launches']} | {r['exclusive_ns'] / 1e6:.3f} | {r['own_busy_union_ns'] / 1e6:.3f} |" for r in rep["families"]]
    L += ["", "## Phases", "", "| phase | kernels | busy union ms | span ms |", "|---|---|---|---|"]
    L += [f"| {p} | {v['kernels']} | {v['busy_union_ns'] / 1e6:.3f} | {v['span_ns'] / 1e6:.3f} |" for p, v in rep["phases"].items()]
    g, m = rep["gpu_idle_gaps"], rep["memcpy"]["by_kind"].get("H2D", {"copies": 0, "bytes": 0})
    L += ["", f"Idle gaps of at least {g['min_gap_ns'] / 1e3:.0f} us: {g['count']}, {g['total_ns'] / 1e6:.3f} ms in total.",
          f"H2D copies: {m['copies']}, {m['bytes']} bytes. Rounds: {rep['rounds']['count']}. Graph launches: {rep['graph_launches']['count']}.", "",
          f"Profiled throughput is {INSTRUMENTED}. Control: `{json.dumps(rep['unprofiled_control']['ratios_profiled_over_baseline'])}` "
          f"{rep['unprofiled_control'].get('status', '')}"]
    return "\n".join(L) + "\n"
def select_for_ncu(rep: dict, top: int = 10) -> dict:
    """Top kernels by exclusive busy time -> an ncu `--kernel-name regex:` filter on the function name (no template or parameter text).
    Several instantiations of one function collapse to one alternative; --launch-skip/--launch-count bound the profiled launches."""
    names: list[str] = []
    for r in rep["kernels_by_name"]:
        base = r["short"].split("::")[-1]
        if base and base not in names:
            names.append(base)
        if len(names) >= top:
            break
    return {"kernels": names, "regex": "regex:(" + "|".join(re.escape(n) for n in names) + ")" if names else "",
            "ncu_args": ["--kernel-name", "regex:(" + "|".join(re.escape(n) for n in names) + ")", "--kernel-name-base", "function"] if names else []}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("nsys")
    a.add_argument("trace")
    a.add_argument("--out")
    a.add_argument("--md")
    a.add_argument("--baseline")
    a.add_argument("--decode-tokens", type=int)
    a.add_argument("--prefill-tokens", type=int)
    a.add_argument("--min-gap-us", type=float, default=50)
    b = sub.add_parser("select-for-ncu")
    b.add_argument("report")
    b.add_argument("--top", type=int, default=10)
    b.add_argument("--out")
    c = sub.add_parser("ncu")
    c.add_argument("csv")
    c.add_argument("--out")
    args = ap.parse_args(argv)
    if args.cmd == "nsys":
        base = json.loads(pathlib.Path(args.baseline).read_text()) if args.baseline else None
        rep = build(pn.load(args.trace), int(args.min_gap_us * 1000), base, args.baseline, args.decode_tokens, args.prefill_tokens)
        if args.out:
            pathlib.Path(args.out).write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n")
        if args.md:
            pathlib.Path(args.md).write_text(to_markdown(rep))
        if not args.out and not args.md:
            print(to_markdown(rep))
    elif args.cmd == "select-for-ncu":
        sel = select_for_ncu(json.loads(pathlib.Path(args.report).read_text()), args.top)
        txt = json.dumps(sel, indent=1) + "\n"
        pathlib.Path(args.out).write_text(txt) if args.out else print(txt, end="")
    else:
        parsed = parse_ncu.parse_raw_csv(pathlib.Path(args.csv).read_text())
        req = metrics_mod.all_metrics()
        out = {"launches": len(parsed["launches"]), "aggregate": parse_ncu.aggregate(parsed, req), "classification": parse_ncu.classify(parsed, req)}
        txt = json.dumps(out, indent=1, sort_keys=True) + "\n"
        pathlib.Path(args.out).write_text(txt) if args.out else print(txt, end="")
    return 0
if __name__ == "__main__":
    sys.exit(main())

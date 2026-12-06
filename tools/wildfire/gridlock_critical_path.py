#!/usr/bin/env python3
"""GRIDLOCK critical-path decomposition of host synchronization (CPU only; Nsight Systems sqlite, read by nsight/parse_nsys.py, in parallel time slices).
  gridlock_critical_path.py --sqlite TRACE.sqlite [--events EVENTS.jsonl] [--cell DIR] [--workers 16] [--lag-us 50] [--label diagnostic_only] [--json OUT] [--markdown OUT]
Every class is measured on intervals, never by adding CPU API durations to GPU kernel durations. Per scheduler iteration [t0, t1] (the event log's, else GPU busy periods split
at 200 us idle, exactly as gridlock_trace.py) with G = union of kernel intervals and S = union of host synchronization spans (cudaStreamSynchronize, cudaEventSynchronize,
cudaDeviceSynchronize, synchronous cudaMemcpy*, and the SYNCHRONIZATION table), all clipped to the iteration; two overlapping sync spans are never summed:
  overlap     (i)   |S and G|: host wait while the GPU executes useful work
  exposed     (ii)  |S minus G|: host wait with no GPU work running
  dependency  (iii) |union of sync spans that resolve a dependency|: a D2H copy starts inside the span or within --lag-us after it, or the first launch after the span is of
                    a kernel on a stream that had a kernel running inside the span (stream order: the host waited for the result the next launch consumes)
  blocked     (iv)  GPU idle inside a sync span that is not a dependency wait while a launch is issued right after the span returns: work that was ready behind the sync
  host_sched  (v)   GPU idle outside every sync span before a kernel whose launch call started after the GPU went idle (a launch burst or a sync return, not queued work)
  extension   (vi)  upper bound exposed + host_sched (GPU idle that lies inside classes ii and v); lower bound blocked + host_sched. A bound, not a measured critical path.
i + ii + v <= 1 of the analyzed interval, blocked is inside exposed, and the verdict is always `no_removal_recommended`: the correctness role of each synchronization site
and its causal cost are established elsewhere (source audit, scheduler events, an on/off control), never from a trace's duration. The evidence label comes from
profiling_plan.py: `diagnostic_only` unless an unprofiled control and a clean server shutdown are on file. Exit 0 report written, 2 usage or a refused label."""
from __future__ import annotations
import argparse
import bisect
import json
import pathlib
import re
import sqlite3
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "nsight"))
import gridlock_trace as gt  # noqa: E402
import parse_nsys as pn  # noqa: E402
import profiling_plan as pp  # noqa: E402
SYNC_RE = re.compile(r"^cuda(Stream|Event|Device|Thread)Synchronize|^cudaMemcpy(?!\w*Async)")
LAUNCH_RE = re.compile(r"Launch(?!HostFunc)")
LAG_US = 50.0
# Written before any lower-overhead trace exists: a class at or above its share is reported as a candidate for the causal test (an on/off control), nothing more.
CP_THRESHOLDS = {"extension_upper_share": 0.05, "blocked_share": 0.02}
VERDICT = "no_removal_recommended"
CLASS_DEFS = {
    "overlap": "host sync time while the GPU executes: S intersect G",
    "exposed": "host sync time with no GPU work running: S minus G",
    "dependency": "sync spans that resolve a dependency (D2H copy in or just after the span, or same-stream consumer launch): union of those spans",
    "blocked": "GPU idle inside a non-dependency sync span with a launch issued right after it returns",
    "host_scheduling": "GPU idle outside syncs before a kernel whose launch call began after the GPU went idle",
    "extension_upper": "exposed + host_scheduling: upper bound of critical-path extension",
    "extension_lower": "blocked + host_scheduling: lower bound of critical-path extension",
}
# ---------------------------------------------------------------- interval algebra on merged, sorted, disjoint [(s, e)] lists
def measure(iv) -> int:
    return sum(e - s for s, e in iv)
def clip(iv, lo, hi):
    return [(max(s, lo), min(e, hi)) for s, e in iv if min(e, hi) > max(s, lo)]
def intersect(a, b):
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        s, e = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if e > s:
            out.append((s, e))
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return out
def subtract(a, b):
    out, j = [], 0
    for s, e in a:
        cur = s
        while j < len(b) and b[j][1] <= cur:
            j += 1
        k = j
        while k < len(b) and b[k][0] < e:
            if b[k][0] > cur:
                out.append((cur, b[k][0]))
            cur = max(cur, b[k][1])
            k += 1
        if cur < e:
            out.append((cur, e))
    return out
# ---------------------------------------------------------------- one iteration
def sync_spans(tr: pn.Trace, t0: int, t1: int) -> list[tuple[int, int, str]]:
    """Host synchronization spans overlapping [t0, t1], clipped: the runtime calls that wait, and the SYNCHRONIZATION table's spans."""
    out = [(max(r.start, t0), min(r.end, t1), r.name) for r in tr.runtime if SYNC_RE.search(r.name) and r.start < t1 and r.end > t0]
    out += [(max(s.start, t0), min(s.end, t1), s.name) for s in tr.syncs if s.start < t1 and s.end > t0]
    return [x for x in out if x[1] > x[0]]
def iteration_classes(tr: pn.Trace, t0: int, t1: int, lag_ns: int) -> dict:
    """Class measures (integer ns) of one iteration; tr must hold kernels from t0, copies and runtime calls up to t1 + lag_ns."""
    ks = sorted((k for k in tr.kernels if t0 <= k.start < t1), key=lambda k: (k.start, k.end))
    G = clip(pn.merge((k.start, k.end) for k in ks), t0, t1)
    spans = sync_spans(tr, t0, t1)
    S = pn.merge((a, b) for a, b, _ in spans)
    d2h = sorted(c.start for c in tr.copies if c.kind == "D2H" and t0 <= c.start < t1 + lag_ns)
    launches = sorted(r.start for r in tr.runtime if LAUNCH_RE.search(r.name) and t0 <= r.start < t1 + lag_ns)
    by_launch = sorted((k.launch_start, k.stream) for k in ks if k.launch_start is not None)
    launch_times = [x[0] for x in by_launch]
    kstart = [k.start for k in ks]
    def after(lst, lo, hi):          # any element in [lo, hi]
        i = bisect.bisect_left(lst, lo)
        return i < len(lst) and lst[i] <= hi
    def dependent(a, b) -> bool:
        if after(d2h, a, b + lag_ns):
            return True
        streams = {k.stream for k in ks[:bisect.bisect_left(kstart, b)] if k.end > a}
        i = bisect.bisect_right(launch_times, b)
        while i < len(by_launch) and launch_times[i] <= b + lag_ns:
            if by_launch[i][1] in streams:
                return True
            i += 1
        return False
    dep_spans, free_spans = [], []
    for a, b, _ in spans:
        (dep_spans if dependent(a, b) else free_spans).append((a, b))
    dep = pn.merge(dep_spans)
    queued = pn.merge((a, b) for a, b in free_spans if after(launches, b, b + lag_ns))
    overlap, exposed_iv = intersect(S, G), subtract(S, G)
    blocked = subtract(subtract(queued, dep), G)
    idle = subtract([(t0, t1)], G)
    late = []
    have_launch_info = "CUPTI_ACTIVITY_KIND_RUNTIME" not in tr.missing
    for a, b in idle:
        j = bisect.bisect_left(kstart, b)
        nxt = ks[j] if j < len(ks) else None
        if nxt is not None and have_launch_info and nxt.launch_start is not None and nxt.launch_start >= a:
            late.append((a, b))
    host_sched = subtract(late, S)
    by_call = {}
    for name in sorted({n for _, _, n in spans}):
        u = pn.merge((a, b) for a, b, n in spans if n == name)
        by_call[name] = {"n": sum(1 for x in spans if x[2] == name), "union_ns": measure(u), "overlap_ns": measure(intersect(u, G)), "exposed_ns": measure(subtract(u, G))}
    return {"wall_ns": t1 - t0, "gpu_busy_ns": measure(G), "sync_union_ns": measure(S), "overlap_ns": measure(overlap), "exposed_ns": measure(exposed_iv),
            "dependency_ns": measure(dep), "blocked_ns": measure(blocked), "host_scheduling_ns": measure(host_sched), "extension_upper_ns": measure(exposed_iv) + measure(host_sched),
            "extension_lower_ns": measure(blocked) + measure(host_sched), "sync_spans": len(spans), "dependency_spans": len(dep_spans), "by_call": by_call}
def combine(parts: list[dict]) -> dict:
    """Sum per-iteration measures (iterations are disjoint in time, so the sums are exact) and derive the shares."""
    keys = [k for k in parts[0] if k.endswith("_ns") or k in ("sync_spans", "dependency_spans")] if parts else []
    tot = {k: sum(p[k] for p in parts) for k in keys}
    by_call: dict[str, dict] = {}
    for p in parts:
        for n, v in p["by_call"].items():
            d = by_call.setdefault(n, {"n": 0, "union_ns": 0, "overlap_ns": 0, "exposed_ns": 0})
            for k in d:
                d[k] += v[k]
    return {"totals": tot, "by_call": dict(sorted(by_call.items()))}
def document(parts: list[dict], gap_us: float, lag_us: float, source: str, label: dict | None = None) -> dict:
    c = combine(parts)
    t = c["totals"]
    wall = t.get("wall_ns", 0)
    sh = lambda k: (t[k] / wall) if wall else None      # noqa: E731
    classes = {n: {"ns": t.get(f"{n}_ns", 0), "share": sh(f"{n}_ns"), "definition": CLASS_DEFS[n]}
               for n in ("overlap", "exposed", "dependency", "blocked", "host_scheduling", "extension_upper", "extension_lower")}
    cand = [k for k, thr in (("extension_upper", CP_THRESHOLDS["extension_upper_share"]), ("blocked", CP_THRESHOLDS["blocked_share"]))
            if classes[k]["share"] is not None and classes[k]["share"] >= thr]
    ov = (t.get("overlap_ns", 0) / t["sync_union_ns"]) if t.get("sync_union_ns") else None
    return {"schema": 1, "tool": "gridlock_critical_path.py", "source": source, "n_iterations": len(parts), "analyzed_ns": wall, "gpu_busy_ns": t.get("gpu_busy_ns", 0),
            "sync_union_ns": t.get("sync_union_ns", 0), "sync_share": sh("sync_union_ns"), "sync_overlap_fraction": ov, "classes": classes, "sync_spans": t.get("sync_spans", 0),
            "dependency_spans": t.get("dependency_spans", 0), "by_call": c["by_call"], "lag_us": lag_us, "gap_us": gap_us,
            "method": "interval intersections per iteration on the union of kernel intervals G and the union of sync spans S; no durations are added; extension is a bound",
            "thresholds": CP_THRESHOLDS, "causal_test_candidates": cand, "verdict": VERDICT,
            "verdict_note": "no synchronization removal is recommended: a sync may wait on useful GPU work, and its correctness role is not established by a trace",
            "label": (label or {}).get("label", pp.DIAGNOSTIC), "label_evidence": label}
def analyze(tr: pn.Trace, events=None, gap_us: float = 200.0, lag_us: float = LAG_US, label: dict | None = None) -> dict:
    """Serial reference (small traces, tests)."""
    lag = int(lag_us * 1000)
    parts = [iteration_classes(tr, a, b, lag) for a, b, _ in gt.segment(tr, int(gap_us * 1000), events)]
    return document(parts, gap_us, lag_us, "events" if events else f"GPU busy periods split at {gap_us} us idle", label)
def _shard(job):
    wins, lo, hi, lag = job
    tr = pn.load_window(gt._W["con"], gt._W["ctx"], lo, hi + lag, hi + lag)
    return [iteration_classes(tr, a, b, lag) for a, b in wins]
def analyze_parallel(path, events=None, gap_us: float = 200.0, lag_us: float = LAG_US, workers: int = 16, shard_iterations: int = 8, index_dir=None,
                     long_span_ns: int = pn.LONG_SPAN_NS, label: dict | None = None) -> dict:
    """Same document as `analyze`, from an indexed copy under /tmp read in time slices by a process pool. Shards hold whole iterations, so the sum over shards is exact."""
    lag = int(lag_us * 1000)
    work = gt.index_copy(path, index_dir or pathlib.Path(tempfile.gettempdir()) / "gridlock-index")
    con = sqlite3.connect(f"file:{work}?mode=ro", uri=True)
    ctx = pn.window_context(con, long_span_ns)
    if "CUPTI_ACTIVITY_KIND_KERNEL" in ctx.tabs:
        ks, ke = gt._read_kernels(con)
        it_s, it_e, _, _ = gt.busy_periods(ks, ke, int(gap_us * 1000))
    else:
        it_s = it_e = np.empty(0, np.int64)
    con.close()
    wins = [(e["t_ns"], e["t_end_ns"]) for e in sorted(events, key=lambda e: e["t_ns"])] if events else [(int(a), int(b)) for a, b in zip(it_s, it_e)]
    step = max(1, shard_iterations)
    jobs = [(g, min(w[0] for w in g), max(w[1] for w in g), lag) for g in (wins[i:i + step] for i in range(0, len(wins), step))]
    if workers <= 1 or len(jobs) <= 1:
        gt._init_worker(str(work), ctx)
        parts = [_shard(j) for j in jobs]
        gt._W["con"].close()
    else:
        with ProcessPoolExecutor(workers, initializer=gt._init_worker, initargs=(str(work), ctx)) as ex:
            parts = list(ex.map(_shard, jobs, chunksize=4))
    return document([i for p in parts for i in p], gap_us, lag_us, "events" if events else f"GPU busy periods split at {gap_us} us idle", label)
def markdown(doc: dict, title: str) -> str:
    f = lambda v: "n/a" if v is None else f"{v:.4f}"      # noqa: E731
    L = [f"# {title}", "", f"Evidence label: **{doc['label']}**. Verdict: **{doc['verdict']}**. {doc['verdict_note']}.", "",
         f"{doc['n_iterations']} iterations, analyzed interval {doc['analyzed_ns'] / 1e6:.3f} ms, GPU busy {doc['gpu_busy_ns'] / 1e6:.3f} ms, host sync (union) {doc['sync_union_ns'] / 1e6:.3f} ms "
         f"({f(doc['sync_share'])} of the interval); {f(doc['sync_overlap_fraction'])} of the sync union overlaps GPU execution.", "",
         f"Method: {doc['method']}. Lag {doc['lag_us']} us; iterations: {doc['source']}.", "",
         "| class | ms | share of analyzed interval | definition |", "|---|---:|---:|---|"]
    for n, c in doc["classes"].items():
        L.append(f"| {n} | {c['ns'] / 1e6:.3f} | {f(c['share'])} | {c['definition']} |")
    L += ["", "Classes overlap, by design, only as stated: overlap + exposed = the sync union; blocked is inside exposed; host_scheduling is outside every sync span.", "",
          "| call | spans | union ms | overlapping GPU ms | exposed ms |", "|---|---:|---:|---:|---:|"]
    L += [f"| {n} | {v['n']} | {v['union_ns'] / 1e6:.3f} | {v['overlap_ns'] / 1e6:.3f} | {v['exposed_ns'] / 1e6:.3f} |" for n, v in doc["by_call"].items()]
    L += ["", f"Candidates for the causal on/off test (thresholds {doc['thresholds']}): {', '.join(doc['causal_test_candidates']) or 'none'}.", ""]
    if doc["label"] != pp.QUANTITATIVE and doc.get("label_evidence"):
        L += ["Why not quantitative: " + "; ".join(doc["label_evidence"]["reasons"]) + ".", ""]
    return "\n".join(L) + "\n"
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sqlite", required=True)
    ap.add_argument("--events")
    ap.add_argument("--cell", help="cell directory with report.json and server.stdout (clean-shutdown evidence)")
    ap.add_argument("--unprofiled-tok-s", type=float)
    ap.add_argument("--profiled-tok-s", type=float)
    ap.add_argument("--label", choices=(pp.QUANTITATIVE, pp.DIAGNOSTIC), default=pp.DIAGNOSTIC)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--shard-iterations", type=int, default=8)
    ap.add_argument("--gap-us", type=float, default=200.0)
    ap.add_argument("--lag-us", type=float, default=LAG_US)
    ap.add_argument("--index-dir")
    ap.add_argument("--json")
    ap.add_argument("--markdown")
    ap.add_argument("--title", default="GRIDLOCK critical-path decomposition")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 2
    if not pathlib.Path(a.sqlite).is_file():
        print(f"gridlock_critical_path: no such file {a.sqlite}", file=sys.stderr)
        return 2
    try:
        if a.cell:
            label = pp.require_label(a.label, a.cell, a.unprofiled_tok_s, a.profiled_tok_s)
        elif a.label == pp.QUANTITATIVE:
            raise ValueError("refusing the quantitative label: no --cell with clean-shutdown evidence")
        else:
            label = {"label": pp.DIAGNOSTIC, "reasons": ["no --cell: clean shutdown and the unprofiled control are not on file"], "overhead": None, "shutdown": None}
    except ValueError as e:
        print(f"gridlock_critical_path: {e}", file=sys.stderr)
        return 2
    doc = analyze_parallel(a.sqlite, gt.load_events(a.events) if a.events else None, a.gap_us, a.lag_us, a.workers, a.shard_iterations, a.index_dir, label=label)
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    if a.markdown:
        pathlib.Path(a.markdown).write_text(markdown(doc, a.title))
    print(f"gridlock_critical_path: {doc['n_iterations']} iterations, label {doc['label']}, verdict {doc['verdict']}, sync overlap fraction {doc['sync_overlap_fraction']}")
    return 0
if __name__ == "__main__":
    sys.exit(main())

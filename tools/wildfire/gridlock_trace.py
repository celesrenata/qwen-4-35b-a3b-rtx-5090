#!/usr/bin/env python3
"""GRIDLOCK trace analyzer (CPU only): per scheduler iteration of a six-agent server trace, what ran and why the inter-token time is 72 ms.
  gridlock_trace.py analyze --sqlite TRACE.sqlite [--events EVENTS.jsonl] [--active N] [--layers 40] [--gap-us 200] [--json OUT]
  gridlock_trace.py synth --spec FIXTURE.json --out TRACE.sqlite [--events-out EVENTS.jsonl]     build a synthetic nsys-schema sqlite (tests, and the signature of each case)
Input: an Nsight Systems sqlite export (nsys export --type sqlite; Nsight Systems only, never Nsight Compute), read by nsight/parse_nsys.py, and optionally a
scheduler event log. The engine has no NVTX ranges and no scheduler events today (work/upstream/basalt has no nvtx calls); the event log is the format a
low-overhead instrumentation patch writes, one JSON line per scheduler iteration, timestamps on the trace's clock (CLOCK_MONOTONIC ns):
  {"iter": i, "t_ns": begin, "t_end_ns": end, "active": [seq ids], "serviced": [seq ids], "rows": {"seq": verify rows}, "prefill_tokens": n,
   "target_calls": k, "expert_union": u, "routing_occupancy": f, "graph": true|false}
Without it, iterations are the GPU busy periods separated by idle gaps of at least --gap-us, and the active-sequence count is --active (the cell's concurrency).
Per iteration: active and serviced sequences, verify rows per sequence and packed rows (event log), target invocations (launches of the router kernel `route*`
divided by --layers: one target forward routes every MoE layer once), kernel launches, dispatch families (nsight/report.py family), expert union and routing
occupancy (event log), CUDA graph use (kernels with a graph id), GPU busy and idle (union of kernel intervals, never their sum), CPU sync spans, H2D/D2H/D2D
copies, prefill versus decode work (prefill::* / MMQ families, or prefill_tokens).
Target path: `batched` when decode iterations with N >= 2 active sequences issue one target invocation for all of them, `per-session` when they issue N,
`mixed` otherwise, `unknown` without an active count. The 92 % of windows wider than 1 (Campaign F) does not decide this: a wide window can be one sequence's.
Classification of the inter-token time: each candidate of the GRIDLOCK brief gets supported / not_supported / unknown with the measured evidence and the
threshold it was held to (THRESHOLDS; written down before any trace exists, so they are not tuned to a result)."""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import sqlite3
import statistics
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "nsight"))
import parse_nsys as pn  # noqa: E402
import report as nr  # noqa: E402
ROUTER_RE = re.compile(r"(^|::)route(_plan|_prior)?\b")
PREFILL_FAMILIES = ("prefill::fp4", "MMQ", "prefill::other")
GRAPH_SETUP_RE = re.compile(r"cudaGraphInstantiate|cudaStreamBeginCapture|cudaStreamEndCapture|cudaGraphExecUpdate")
THRESHOLDS = {"prefill_share": 0.25, "per_session_ratio": 0.8, "graph_fraction_min": 0.5, "graph_setup_share": 0.10, "sync_share": 0.20,
              "d2d_share": 0.10, "pcie_share": 0.15, "gpu_idle_share": 0.30, "rows_per_seq_max": 1.5}
CANDIDATES = ("prefill_blocking_decode", "sequential_per_session", "lost_cuda_graph_eligibility", "graph_capture_overhead", "host_sync", "gdn_state_copies",
              "ple_host_gathers", "pcie_traffic", "expert_scheduling", "batched_kernel_fallback", "inefficient_verification_geometry", "other")
def load_events(path) -> list[dict]:
    return [json.loads(x) for x in pathlib.Path(path).read_text().splitlines() if x.strip()]
def segment(tr: pn.Trace, gap_ns: int, events: list[dict] | None = None) -> list[tuple[int, int, dict]]:
    """[(t0, t1, event)] iterations: the event log's when given, else the GPU busy periods split at idle gaps >= gap_ns."""
    if events:
        return [(e["t_ns"], e["t_end_ns"], e) for e in sorted(events, key=lambda e: e["t_ns"])]
    m = pn.merge((k.start, k.end) for k in tr.kernels)
    out, cur = [], None
    for s, e in m:
        if cur is None:
            cur = [s, e]
        elif s - cur[1] >= gap_ns:
            out.append((cur[0], cur[1], {}))
            cur = [s, e]
        else:
            cur[1] = e
    if cur:
        out.append((cur[0], cur[1], {}))
    return out
def iteration(tr: pn.Trace, t0: int, t1: int, ev: dict, layers: int, active_default: int | None) -> dict:
    w = pn.window(tr, t0, t1)
    span = max(1, t1 - t0)
    busy = pn.union_ns((k.start, k.end) for k in w.kernels)
    fams: dict[str, int] = {}
    for k in w.kernels:
        f = nr.family(k.name)
        fams[f] = fams.get(f, 0) + 1
    prefill_k = [k for k in w.kernels if nr.family(k.name) in PREFILL_FAMILIES]
    routes = sum(1 for k in w.kernels if ROUTER_RE.search(nr.short(k.name)))
    copies = pn.copy_ns_by_kind(w.copies)
    sync = pn.union_ns((max(s.start, t0), min(s.end, t1)) for s in w.syncs)
    setup = pn.union_ns((max(s.start, t0), min(s.end, t1)) for s in w.runtime if GRAPH_SETUP_RE.search(s.name))
    active = ev.get("active")
    n_active = len(active) if isinstance(active, list) else (active if isinstance(active, int) else active_default)
    rows = ev.get("rows") or {}
    serviced = ev.get("serviced")
    calls = ev.get("target_calls", routes / layers if layers else None)
    prefill_tokens = ev.get("prefill_tokens")
    return {"t0_ns": t0, "t1_ns": t1, "wall_ns": span, "active": n_active, "serviced": len(serviced) if isinstance(serviced, list) else None,
            "verify_rows_per_seq": (sum(rows.values()) / len(rows)) if rows else None, "packed_rows": sum(rows.values()) if rows else None,
            "target_invocations": calls, "router_launches": routes, "kernel_launches": len(w.kernels), "families": dict(sorted(fams.items())),
            "expert_union": ev.get("expert_union"), "routing_occupancy": ev.get("routing_occupancy"),
            "graph_fraction": (sum(1 for k in w.kernels if k.graph_id) / len(w.kernels)) if w.kernels else None, "graph_launches": len(w.graph_launches),
            "gpu_busy_ns": busy, "gpu_idle_ns": span - busy, "cpu_sync_ns": sync, "graph_setup_ns": setup,
            "copies": copies, "prefill_kernel_ns": pn.union_ns((k.start, k.end) for k in prefill_k),
            "kind": "prefill" if (prefill_tokens or 0) > 0 and not rows else ("mixed" if prefill_k or (prefill_tokens or 0) > 0 else "decode")}
def target_path(its: list[dict]) -> dict:
    dec = [i for i in its if i["kind"] in ("decode", "mixed") and i["active"] and i["active"] >= 2 and i["target_invocations"] is not None]
    if not dec:
        return {"path": "unknown", "why": "no decode iteration with an active count >= 2 (pass --events or --active)", "iterations": 0}
    ratio = statistics.median(i["target_invocations"] / i["active"] for i in dec)
    calls = statistics.median(i["target_invocations"] for i in dec)
    if calls <= 1.0 + 1e-9:
        path = "batched"
    elif ratio >= THRESHOLDS["per_session_ratio"]:
        path = "per-session"
    else:
        path = "mixed"
    return {"path": path, "median_target_invocations": calls, "median_invocations_per_active": ratio, "iterations": len(dec),
            "rule": f"batched when one target invocation serves every active sequence; per-session when invocations / active >= {THRESHOLDS['per_session_ratio']}"}
def _share(its, key, den="wall_ns"):
    d = sum(i[den] for i in its)
    return (sum(i[key] for i in its) / d) if d else None
def classify(its: list[dict]) -> dict:
    """Each candidate: supported | not_supported | unknown, with the evidence number and its threshold."""
    T = THRESHOLDS
    out = {}
    dec = [i for i in its if i["kind"] != "prefill"]
    tp = target_path(its)
    def put(name, val, thr, supported, unknown=False, note=""):
        out[name] = {"verdict": "unknown" if unknown else ("supported" if supported else "not_supported"), "evidence": val, "threshold": thr, "note": note}
    ps = _share(dec, "prefill_kernel_ns")
    put("prefill_blocking_decode", ps, T["prefill_share"], ps is not None and ps >= T["prefill_share"], ps is None,
        "share of decode-iteration wall spent in prefill kernels (the arrival interval)")
    put("sequential_per_session", tp.get("median_invocations_per_active"), T["per_session_ratio"], tp["path"] == "per-session", tp["path"] == "unknown", tp.get("rule", ""))
    gf = [i["graph_fraction"] for i in dec if i["graph_fraction"] is not None]
    g = statistics.median(gf) if gf else None
    put("lost_cuda_graph_eligibility", g, T["graph_fraction_min"], g is not None and g < T["graph_fraction_min"], g is None, "median fraction of decode kernels launched from a graph")
    put("graph_capture_overhead", _share(its, "graph_setup_ns"), T["graph_setup_share"], (_share(its, "graph_setup_ns") or 0) >= T["graph_setup_share"], not its)
    put("host_sync", _share(dec, "cpu_sync_ns"), T["sync_share"], (_share(dec, "cpu_sync_ns") or 0) >= T["sync_share"], not dec)
    wall = sum(i["wall_ns"] for i in dec) or 1
    d2d = sum(i["copies"].get("D2D", {}).get("union_ns", 0) for i in dec) / wall
    put("gdn_state_copies", d2d, T["d2d_share"], d2d >= T["d2d_share"], not dec, "device-to-device copy share (recurrent state movement); kernels doing the copy in place are not seen here")
    pcie = sum(i["copies"].get(k, {}).get("union_ns", 0) for i in dec for k in ("H2D", "D2H")) / wall
    put("pcie_traffic", pcie, T["pcie_share"], pcie >= T["pcie_share"], not dec)
    put("ple_host_gathers", pcie, T["pcie_share"], pcie >= T["pcie_share"], not dec, "PLE rows are host gathers copied H2D: shares the PCIe evidence; the event log or a named copy separates them")
    eu = [i["expert_union"] for i in dec if i["expert_union"] is not None]
    put("expert_scheduling", statistics.median(eu) if eu else None, None, False, True, "needs expert_union / routing_occupancy in the event log (patch 0007 counters); never inferred")
    put("batched_kernel_fallback", tp.get("median_target_invocations"), 1, tp["path"] in ("per-session", "mixed"), tp["path"] == "unknown",
        "the batched target path is not taken although several sequences are active")
    rp = [i["verify_rows_per_seq"] for i in dec if i["verify_rows_per_seq"] is not None]
    r = statistics.median(rp) if rp else None
    put("inefficient_verification_geometry", r, T["rows_per_seq_max"], r is not None and r < T["rows_per_seq_max"] and tp["path"] == "per-session", r is None,
        "narrow verify windows run one sequence at a time: rows per invocation stay small")
    idle = (sum(max(0, i["gpu_idle_ns"] - i["cpu_sync_ns"] - i["graph_setup_ns"]) for i in dec) / wall) if dec else None
    put("other", idle, T["gpu_idle_share"], (idle or 0) >= T["gpu_idle_share"], not dec, "GPU idle inside iterations not covered by host syncs or graph setup: host-side scheduling")
    return {"candidates": out, "target_path": tp, "supported": [k for k, v in out.items() if v["verdict"] == "supported"]}
def analyze(tr: pn.Trace, events: list[dict] | None = None, active: int | None = None, layers: int = 40, gap_us: float = 200.0) -> dict:
    its = [iteration(tr, a, b, e, layers, active) for a, b, e in segment(tr, int(gap_us * 1000), events)]
    rep = classify(its)
    dec = [i for i in its if i["kind"] != "prefill"]
    rep.update(iterations=its, n_iterations=len(its), missing_tables=tr.missing, source="events" if events else f"GPU busy periods split at {gap_us} us idle",
               median_iteration_ms=(statistics.median(i["wall_ns"] for i in dec) / 1e6) if dec else None,
               gpu_busy_union_ms=pn.union_ns((k.start, k.end) for k in tr.kernels) / 1e6, kernel_sum_ms=sum(k.dur for k in tr.kernels) / 1e6,
               note="gpu_busy_union_ms is wall-clock GPU busy time; kernel_sum_ms counts overlapping kernels twice and is never used as wall time")
    return rep
# ---------------------------------------------------------------- synthetic traces (the fixtures' signatures)
def synth(spec: dict, out: pathlib.Path, events_out: pathlib.Path | None = None) -> None:
    """A minimal nsys-schema sqlite from a fixture spec: {"iterations": [{"active": n, "target_calls": k, "layers": L, "graph": bool, "prefill_ns": p,
    "decode_ns": d, "idle_ns": i, "sync_ns": s, "d2d_ns": c, "h2d_ns": h, "rows": r}], "layers": L}. Each target call launches L router kernels and L expert kernels."""
    con = sqlite3.connect(out)
    con.executescript("""
    create table StringIds(id integer primary key, value text);
    create table CUPTI_ACTIVITY_KIND_RUNTIME(start int, end int, nameId int, correlationId int);
    create table CUPTI_ACTIVITY_KIND_KERNEL(start int, end int, deviceId int, streamId int, demangledName int, shortName int, correlationId int, graphId int);
    create table CUPTI_ACTIVITY_KIND_MEMCPY(start int, end int, bytes int, copyKind int, streamId int, srcKind int);
    create table SYNCHRONIZATION(start int, end int, syncType int);
    """)
    names = ["void qwen4exp::native::route_plan(const float*, int*)", "void basalt::kernels::dm_gu_kernel<1>(int*)",
             "void basalt::prefill::fp4::gemm_kernel<256>(int*)", "cudaLaunchKernel", "cudaGraphLaunch", "cudaGraphInstantiate"]
    con.executemany("insert into StringIds values (?,?)", list(enumerate(names)))
    t, corr, ev = 1_000_000, 0, []
    layers = spec.get("layers", 40)
    for n, it in enumerate(spec["iterations"]):
        t0 = t
        if it.get("prefill_ns"):
            corr += 1
            con.execute("insert into CUPTI_ACTIVITY_KIND_KERNEL values (?,?,?,?,?,?,?,?)", (t, t + it["prefill_ns"], 0, 7, 2, 2, corr, 0))
            t += it["prefill_ns"]
        calls = it["target_calls"]
        per = max(2, it["decode_ns"] // max(1, calls * layers * 2))
        for _ in range(calls):
            for _ in range(layers):
                for nm in (0, 1):
                    corr += 1
                    con.execute("insert into CUPTI_ACTIVITY_KIND_KERNEL values (?,?,?,?,?,?,?,?)", (t, t + per, 0, 7, nm, nm, corr, 9 if it.get("graph", True) else 0))
                    con.execute("insert into CUPTI_ACTIVITY_KIND_RUNTIME values (?,?,?,?)", (t - 1, t, 4 if it.get("graph", True) else 3, corr))
                    t += per
        if it.get("d2d_ns"):
            con.execute("insert into CUPTI_ACTIVITY_KIND_MEMCPY values (?,?,?,?,?,?)", (t, t + it["d2d_ns"], 1 << 20, 8, 7, 0))
            t += it["d2d_ns"]
        if it.get("h2d_ns"):
            con.execute("insert into CUPTI_ACTIVITY_KIND_MEMCPY values (?,?,?,?,?,?)", (t, t + it["h2d_ns"], 1 << 20, 1, 7, 2))
            t += it["h2d_ns"]
        if it.get("sync_ns"):
            con.execute("insert into SYNCHRONIZATION values (?,?,?)", (t, t + it["sync_ns"], 1))
        if it.get("setup_ns"):
            con.execute("insert into CUPTI_ACTIVITY_KIND_RUNTIME values (?,?,?,?)", (t, t + it["setup_ns"], 5, 0))
        t += max(it.get("idle_ns", 0), it.get("sync_ns", 0), it.get("setup_ns", 0))
        act = list(range(it["active"]))
        ev.append({"iter": n, "t_ns": t0, "t_end_ns": t, "active": act, "serviced": act, "rows": {str(s): it.get("rows", 1) for s in act},
                   "prefill_tokens": it.get("prefill_tokens", 0), "target_calls": calls, "expert_union": it.get("expert_union"), "graph": it.get("graph", True)})
        t += spec.get("gap_ns", 500_000)
    con.commit()
    con.close()
    if events_out:
        pathlib.Path(events_out).write_text("".join(json.dumps(e) + "\n" for e in ev))
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a_ = sub.add_parser("analyze")
    a_.add_argument("--sqlite", required=True)
    a_.add_argument("--events")
    a_.add_argument("--active", type=int)
    a_.add_argument("--layers", type=int, default=40)
    a_.add_argument("--gap-us", type=float, default=200.0)
    a_.add_argument("--json")
    s_ = sub.add_parser("synth")
    s_.add_argument("--spec", required=True)
    s_.add_argument("--out", required=True)
    s_.add_argument("--events-out")
    a = ap.parse_args(argv)
    if a.cmd == "synth":
        synth(json.loads(pathlib.Path(a.spec).read_text()), pathlib.Path(a.out), pathlib.Path(a.events_out) if a.events_out else None)
        return 0
    if not pathlib.Path(a.sqlite).is_file():
        print(f"gridlock_trace: no such file {a.sqlite}", file=sys.stderr)
        return 2
    rep = analyze(pn.load(a.sqlite), load_events(a.events) if a.events else None, a.active, a.layers, a.gap_us)
    print(f"gridlock_trace: {rep['n_iterations']} iterations, target path {rep['target_path']['path']}, supported: {rep['supported'] or 'none'}")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n")
    return 0
if __name__ == "__main__":
    sys.exit(main())

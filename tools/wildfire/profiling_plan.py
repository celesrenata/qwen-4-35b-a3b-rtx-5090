#!/usr/bin/env python3
"""GRIDLOCK lower-overhead profiling method as data and gates (CPU only; docs/GRIDLOCK_PROFILING_METHOD.md is the prose).
  profiling_plan.py label --cell DIR [--unprofiled-tok-s X --profiled-tok-s Y]     evidence label of one profiled cell: quantitative | diagnostic_only
  profiling_plan.py wrapper --cell ID                                               the nsys argv of the lower-overhead recipe for a cell id
A profiled trace is `quantitative` only when (1) an identical unprofiled workload was measured, (2) the profiled rate is at least OVERHEAD_LIMIT_RATIO of the
unprofiled rate, and (3) the server shut down cleanly (`[server] stopped`, returncode 0, not killed after the grace). Anything else is `diagnostic_only`: it can say
which path ran, never how fast. The limit is written here before any lower-overhead trace exists, so it is not tuned to a result."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys

OVERHEAD_LIMIT_RATIO = 0.80          # profiled / unprofiled rate; 0.80 is a slowdown of 1.25x
STOPPED_LINE = "[server] stopped"
QUANTITATIVE, DIAGNOSTIC = "quantitative", "diagnostic_only"
# The collection recipe: one row per decision, with the reason and what the analyzers need from it.
RECIPE = {
    "warm_before_collection": {"decision": "nsys --delay is at least the measured time from server start to the first completed warm request plus the warm burst; the delay is read from the "
                                           "unprofiled control's own timeline, never guessed", "why": "cold initialization (weight load, graph capture, JIT) is not decode"},
    "bounded_interval": {"decision": "nsys --duration covers one representative decode interval of the matched workload (default 30 s, at most 60 s), not the whole run",
                         "why": "trace size and profiler overhead grow with the interval; a decode-dominant interval is stationary"},
    "domains": {"decision": "--trace=cuda only; no osrt, no nvtx, no cublas/cudnn libraries; --sample=none --cpuctxsw=none --cuda-memory-usage=false",
                "why": "CUDA API and kernel/copy activity is what the critical-path classes need; OS runtime tracing and sampling are the expensive, unneeded domains"},
    "graph_trace": {"decision": "--cuda-graph-trace=graph for the reference-candidate pass; node level only in a separate pass that is labelled diagnostic_only before it runs",
                    "why": "node-level graph tracing multiplies activity records on a 100 % CUDA-graph decode path"},
    "scheduler_events": {"decision": "the engine's scheduler event log (iteration id, active and serviced sequences, rows, target calls, graph replay, sync reason) is collected in the same "
                                     "interval on CLOCK_MONOTONIC; iterations come from it, not from GPU busy periods",
                         "why": "a busy-period split cannot tell one iteration from two (Campaign G: 1.2 to 1.7 % idle inside inferred iterations)"},
    "matched_control": {"decision": "the unprofiled arm runs the identical workload (prompts, output budget, seed, concurrency, precision, residency, server flags) and is measured with "
                                    "the same decode-active accounting", "why": "a profiled rate is only comparable with a rate measured the same way"},
    "slowdown_reported": {"decision": "profiled / unprofiled rate and its inverse are reported for every trace, next to the verdict", "why": "the overhead is a result, not an assumption"},
    "clean_shutdown": {"decision": "the server is stopped with SIGINT and must print `[server] stopped`; report.json server_stop has returncode 0 and killed_after_grace false; "
                                   "the profiler's report is finalized before the cell ends", "why": "a killed server leaves an unflushed trace and no shutdown evidence"},
    "overhead_gate": {"decision": f"profiled / unprofiled >= {OVERHEAD_LIMIT_RATIO} is `quantitative`; below it, or without a control, or without clean shutdown, `diagnostic_only`",
                      "why": "diagnostic evidence never serves as a production-performance reference"},
    "native_counters_first": {"decision": "every question in NATIVE_COUNTER_MAP that a scheduler-event field answers is answered from that field; the trace is used only for what no counter gives",
                              "why": "counters cost microseconds per iteration, the trace costs a multiple of the run time"},
}
# Trace question -> the scheduler-event field (directive section 4) that answers it without a trace. `status` is `emitted` for fields gridlock_trace.py already reads,
# `planned` for fields the engine instrumentation (stage C) adds; a planned field answers nothing until it exists in an evidence file.
NATIVE_COUNTER_MAP = [
    {"question": "scheduler iteration boundaries", "trace_method": "GPU busy periods split at 200 us idle", "event_field": "iter, t_ns, t_end_ns", "status": "emitted"},
    {"question": "active and serviced sequences", "trace_method": "the cell's concurrency", "event_field": "active, serviced", "status": "emitted"},
    {"question": "verification rows per sequence, packed rows", "trace_method": "none", "event_field": "rows", "status": "emitted"},
    {"question": "target invocations per iteration", "trace_method": "router kernel launches / layers", "event_field": "target_calls", "status": "emitted"},
    {"question": "CUDA graph replay", "trace_method": "kernels with a graph id", "event_field": "graph", "status": "emitted"},
    {"question": "expert union, routing occupancy", "trace_method": "none", "event_field": "expert_union, routing_occupancy", "status": "emitted"},
    {"question": "prefill work in the iteration", "trace_method": "prefill kernel families", "event_field": "prefill_tokens", "status": "emitted"},
    {"question": "why the host synchronized", "trace_method": "CPU sync span, reason unknown", "event_field": "sync_reason", "status": "planned"},
    {"question": "state snapshot and commit operations", "trace_method": "D2D copies", "event_field": "state_snapshot, state_commit", "status": "planned"},
    {"question": "kernel path eligibility", "trace_method": "kernel names", "event_field": "path_eligibility", "status": "planned"},
]
def overhead_verdict(unprofiled: float | None, profiled: float | None) -> dict:
    """`quantitative` when the profiled rate is at least OVERHEAD_LIMIT_RATIO of the unprofiled rate of the identical workload, else `diagnostic_only`."""
    if not unprofiled or unprofiled <= 0 or profiled is None or profiled < 0:
        return {"verdict": DIAGNOSTIC, "ratio": None, "slowdown": None, "limit_ratio": OVERHEAD_LIMIT_RATIO, "reason": "no matched unprofiled and profiled rates: the slowdown is unknown"}
    ratio = profiled / unprofiled
    ok = ratio >= OVERHEAD_LIMIT_RATIO
    return {"verdict": QUANTITATIVE if ok else DIAGNOSTIC, "ratio": ratio, "slowdown": (unprofiled / profiled) if profiled else None, "limit_ratio": OVERHEAD_LIMIT_RATIO,
            "reason": f"profiled/unprofiled = {ratio:.3f} " + (f">= {OVERHEAD_LIMIT_RATIO}" if ok else f"< {OVERHEAD_LIMIT_RATIO}: over the overhead limit")}
def clean_shutdown(cell_dir) -> dict:
    """The clean-shutdown record of a cell directory: server.stdout has the `[server] stopped` line and report.json server_stop has returncode 0, not killed."""
    d = pathlib.Path(cell_dir)
    reasons = []
    try:
        stdout = (d / "server.stdout").read_text(errors="replace")
    except OSError:
        stdout = None
        reasons.append("server.stdout is missing")
    if stdout is not None and not any(x.strip() == STOPPED_LINE for x in stdout.splitlines()):
        reasons.append(f"server.stdout has no `{STOPPED_LINE}` line")
    stop = None
    try:
        stop = json.loads((d / "report.json").read_text()).get("server_stop")
    except (OSError, ValueError):
        reasons.append("report.json is missing or unreadable")
    else:
        if not isinstance(stop, dict):
            reasons.append("report.json has no server_stop record")
        else:
            if stop.get("returncode") != 0:
                reasons.append(f"server returncode {stop.get('returncode')} (not 0)")
            if stop.get("killed_after_grace"):
                reasons.append("server was killed after the stop grace")
    return {"clean": not reasons, "reasons": reasons, "server_stop": stop}
def evidence_label(cell_dir, unprofiled: float | None = None, profiled: float | None = None) -> dict:
    """The label of a profiled cell: `quantitative` only with clean shutdown and a slowdown within the limit; every other case is `diagnostic_only`, with the reasons."""
    sd, ov = clean_shutdown(cell_dir), overhead_verdict(unprofiled, profiled)
    reasons = list(sd["reasons"]) + ([] if ov["verdict"] == QUANTITATIVE else [ov["reason"]])
    return {"label": QUANTITATIVE if not reasons else DIAGNOSTIC, "reasons": reasons, "overhead": ov, "shutdown": sd}
def require_label(requested: str, cell_dir, unprofiled: float | None = None, profiled: float | None = None) -> dict:
    """Used by the analyzers: a `quantitative` label that the evidence does not support is refused (ValueError), a `diagnostic_only` one is always allowed."""
    ev = evidence_label(cell_dir, unprofiled, profiled)
    if requested == QUANTITATIVE and ev["label"] != QUANTITATIVE:
        raise ValueError("refusing the quantitative label: " + "; ".join(ev["reasons"]))
    return ev
def nsys_wrapper(cell: str, runroot: str, delay_s: int, duration_s: int = 30, graph_trace: str = "graph") -> tuple[list[str], list[str]]:
    """(argv prefix, output files) of the lower-overhead nsys recipe. delay_s must come from the unprofiled control's timeline (warm engine); duration is bounded.
    graph_trace is `graph` (the reference pass) or `node` (kernels inside the captured graphs: the separate enumeration pass of RECIPE['graph_trace'])."""
    if graph_trace not in ("graph", "node"):
        raise ValueError("graph_trace must be graph or node")
    if delay_s <= 0:
        raise ValueError("delay_s must be positive: the engine is warmed before collection")
    if not 0 < duration_s <= 60:
        raise ValueError("duration_s must be in (0, 60]: collection is a bounded decode interval")
    out = f"{runroot}/{cell}/{cell}"
    return (["${FOXFIRE_NSYS_BIN}", "profile", "--trace=cuda", f"--cuda-graph-trace={graph_trace}", "--sample=none", "--cpuctxsw=none", "--cuda-memory-usage=false", f"--delay={delay_s}",
             f"--duration={duration_s}", "--force-overwrite=true", "--export=sqlite", "-o", out, "--"], [f"{out}.nsys-rep", f"{out}.sqlite"])
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    l_ = sub.add_parser("label")
    l_.add_argument("--cell", required=True)
    l_.add_argument("--unprofiled-tok-s", type=float)
    l_.add_argument("--profiled-tok-s", type=float)
    w_ = sub.add_parser("wrapper")
    w_.add_argument("--cell", required=True)
    w_.add_argument("--runroot", default="/var/lib/foxfire/runs/${FOXFIRE_RUN}")
    w_.add_argument("--delay", type=int, required=True)
    w_.add_argument("--duration", type=int, default=30)
    a = ap.parse_args(argv)
    if a.cmd == "label":
        print(json.dumps(evidence_label(a.cell, a.unprofiled_tok_s, a.profiled_tok_s), indent=1, sort_keys=True))
        return 0
    try:
        print(json.dumps(nsys_wrapper(a.cell, a.runroot, a.delay, a.duration)[0]))
    except ValueError as e:
        print(f"profiling_plan: {e}", file=sys.stderr)
        return 2
    return 0
if __name__ == "__main__":
    sys.exit(main())

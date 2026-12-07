#!/usr/bin/env python3
"""Plan B (WILDFIRE II section 4): the one-to-two-session GPU timeline and node-level dispatch evidence, collected with the lifecycle-safe profiler (profiler_lifecycle.py).
Data only: nothing here starts an engine or a server.
  gen_wildfire2_b.py [--check]      writes results/wildfire/wildfire2/plan-b-cells.json; --check exits 1 on a difference
Cells (every one a fresh server; engine UPGL because the scheduler events need it; host-side event categories on in the control and the trace alike):
  per configuration (B1: fp16 KV, --max-context 8192, Campaign H's; B2: nvfp4 KV, --max-context 16384, Campaign G's, the plateau side), speculation arm (s0, MTP 2), level (1, 2):
     ctl   unprofiled control: the identical workload, no profiler                                   (matched control, mandatory)
     graph profiled, --cuda-graph-trace=graph, 10 s capture                                          (timeline: which path ran, GPU busy/idle, host sync; quantitative only with the 0.80 ratio)
     node  profiled, --cuda-graph-trace=node,  10 s capture                                          (node-level dispatch evidence; diagnostic_only by declaration, never a rate)
  B3 (confirmation, after B1/B2): level 4, the same trio, B1 configuration only.
Profiler lifecycle (every profiled cell): nsys profile --kill=none ... -- SERVER, agent_load --profiled-server-argv0: startup and warmup -> capture start (--delay) -> representative active decode
-> capture stop (--duration) with the server alive -> every benchmark request completes -> explicit SIGINT to the SERVER (not the wrapper) -> the wrapper exports .nsys-rep and .sqlite.
`profiler_lifecycle.evaluate` is written to report.json; a truncated cohort, a profiler-terminated server, an unclean shutdown or a missing export is `diagnostic_only` and never a rate.
Burst trains are sized so the capture window ([delay, delay + duration] from the profiler's launch of the server) lies inside decode with margin, from the FASTEST plausible burst time of the configuration:
Campaign H's frozen repeats (3 at level 2) ended before its own 32 s capture delay at Campaign H speed (2.5 s a burst) and would have captured nothing even without the termination defect."""
from __future__ import annotations
import argparse
import json
import math
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_f_cells as gf  # noqa: E402
import gen_gridlock_cells_h as ggh  # noqa: E402
import gen_wildfire2_a as ga  # noqa: E402
import profiler_lifecycle as pl  # noqa: E402
OUT = ROOT / "results" / "wildfire" / "wildfire2" / "plan-b-cells.json"
OUT_V2 = ROOT / "results" / "wildfire" / "wildfire2" / "plan-b-cells-v2.json"
REVISIONS = ("v1", "v2")
B1_PLAN_ID = {"v1": "wf2-b1-gridlock-traces-h-config-v1", "v2": "wf2-b1-gridlock-traces-h-config-v2"}
# Campaign H's H-01 verdict (instrumented_throughput_qualified true; host-side on/off 1.0004), copied byte for byte from results/campaign-h-ch-w1-r1/raw/run/h01-verdict/verdict.json
# (raw-manifest sha256 6f2789c7...). It is a hashed input of every B plan, so the label step reads a frozen file, not another run's directory.
H01_VERDICT = "results/wildfire/wildfire2/h01-verdict-ch-w1-r1.json"
H01_VERDICT_SHA256 = "6f2789c7cf7d56f554019121b15556b9b75b46d5066dac6de80bdb983f4461ed"
DELAY_S, DURATION_S, CAPTURE_MARGIN_S = 32, 10, 20
READY_S, FIRST_BURST_EXTRA_S, GAP_S, STOP_S, EXPORT_S = ggh.SERVER_READY_S, ggh.FIRST_BURST_EXTRA_S, 2.0, gf.STOP_S, 90
# Fastest plausible seconds per burst (512 tokens): Campaign H off/host arms (results/wildfire/wildfire2/repro-matrix-offline.json: 1.7 s at 1 session, 2.6 s at 2, s0), the Campaign G
# measured 1.8 / 12.6 s (s0) and 1.4 / 8.0 s (MTP 2) for the plateau configuration; the MTP 2 H figures are scaled from the s0 ones by the Campaign G s0:MTP2 ratio and rounded down on purpose.
BURST_S = {"B1": {"s0": {1: 1.7, 2: 2.5, 4: 3.4}, "mtp2": {1: 1.3, 2: 1.8, 4: 2.8}}, "B2": {"s0": {1: 1.8, 2: 12.6}, "mtp2": {1: 1.4, 2: 8.0}}}
CONFIG = {"B1": ("fp16", 8192), "B2": ("nvfp4", 16384), "B3": ("fp16", 8192)}
def repeats_for(group: str, arm: str, level: int) -> int:
    t = BURST_S["B1" if group == "B3" else group][arm][level]
    return int(math.ceil((DELAY_S + DURATION_S + CAPTURE_MARGIN_S - READY_S - FIRST_BURST_EXTRA_S) / (t + GAP_S)))
def est_s(group: str, arm: str, level: int, repeats: int, traced: bool) -> int:
    t = BURST_S["B1" if group == "B3" else group][arm][level]
    return int(round(READY_S + FIRST_BURST_EXTRA_S + repeats * (t + GAP_S) + STOP_S + (EXPORT_S if traced else 0), -1))
def build(group: str, arm: str, level: int, role: str, graph_trace: str | None = None) -> dict:
    kv, ctx = CONFIG[group]
    rep = repeats_for(group, arm, level)
    cid = f"wf2b-{group.lower()}-{role}-{arm}-l{level}-upgl"
    trace = (DELAY_S, DURATION_S, graph_trace) if graph_trace else None
    # `off` (FLIGHTCHECK v2): the speculation-off, instrumentation-DISABLED control: BASALT_QWEN4_SCHED_* and the reasons variable unset, no profiler. The instrumentation-enabled control (`ctl`, host-side
    # event categories on) stays: the pair is what shows the instrumentation costs nothing, and the graph/node traces are matched against the enabled control.
    c = json.loads(json.dumps(ggh.conc_cell("WF2-B", arm, "off" if role == "off" else "host", [level], rep, cid, trace=trace, isolate=True)))
    argv = c["argv"]
    j = argv.index("--")
    srv = argv[j + 1:]
    srv = ga.set_flag(ga.set_flag(srv, "--kv", kv), "--max-context", str(ctx))
    outs: list[str] = []
    if graph_trace:
        k = next(i for i, a in enumerate(srv) if "NSYS" in a)
        e = srv.index("--", k)
        wrapper, outs = pl.nsys_wrapper(cid, ggh.RUNROOT, DELAY_S, DURATION_S, graph_trace)
        srv = srv[:k] + wrapper + srv[e + 1:]
        argv = argv[:j] + ["--profiled-server-argv0", "${FOXFIRE_ENGINE_BIN_UPGL}", "--capture-delay", str(DELAY_S), "--capture-duration", str(DURATION_S), "--trace-outputs", ",".join(outs)] + ["--"]
        c["argv"] = argv + srv
        c["trace"] = dict(c["trace"], duration_s=DURATION_S, delay_s=DELAY_S, lifecycle="profiler_lifecycle.py: nsys profile --kill=none, explicit server SIGINT, export after server exit",
                          wrapper_defect_fixed="Campaign G/H wrappers had no --kill option: the default sigterm ended the server at the end of --duration (profiler_lifecycle.killing_wrapper_defect)")
    else:
        c["argv"] = argv[:j + 1] + srv
    c["kv"] = kv
    c["workload"] = dict(c["workload"], kv=kv, max_context=ctx, **({"config_axis": "campaign-g-configuration"} if group == "B2" else {}))
    c.update(plan="WF2-B", feat="FOXFIRE-WILDFIRE2", group=group, est_s=est_s(group, arm, level, rep, bool(graph_trace)))
    traced_extra = EXPORT_S if graph_trace else 0
    c["worst_s"] = int(round(ggh.CONC_LOAD_S + STOP_S + FIRST_BURST_EXTRA_S + rep * (1.75 * BURST_S["B1" if group == "B3" else group][arm][level] + GAP_S + 1) + ggh.CONC_SLACK_S + traced_extra, -1))
    c["controls"] = dict(c["controls"], matched_per_sequence=f"the conc pattern, 512-token budget, {kv} KV, --max-context {ctx}, {arm} arm, {rep} bursts of {level} session(s): identical in the control and the traces")
    if graph_trace:
        c["assertions"] = c["assertions"] + [
            "report.json `profiler_lifecycle.label` is `qualified_eligible` (states startup_warmup, capture_start, active_decode, capture_stop, requests_complete, clean_shutdown, export all reached); "
            "otherwise the cell is `diagnostic_only` and no rate is taken from it",
            f"capture window [{DELAY_S}, {DELAY_S + DURATION_S}] s lies inside the burst train with at least {CAPTURE_MARGIN_S} s of decode after it (the lifecycle verdict checks this from the request records)",
            "lifecycle.json shows the server alive at the capture end and an explicit stop after the last request; server.stdout has `[server] stopped`; .nsys-rep and .sqlite exist and are non-empty"]
        c["profiling_role"] = {"role": "profiled", "pair": f"wf2b-{group.lower()}-ctl-{arm}-l{level}-upgl", "overhead_limit_ratio": ga.ggh.pp.OVERHEAD_LIMIT_RATIO,
                              **({"declared_label": "diagnostic_only"} if graph_trace == "node" else {})}
    elif role == "off":
        c["profiling_role"] = {"role": "uninstrumented_control", "pair": f"wf2b-{group.lower()}-ctl-{arm}-l{level}-upgl",
                               "note": "instrumentation disabled (no BASALT_QWEN4_SCHED_* or reasons variable), no profiler; the matched instrumentation-enabled arm is the `ctl` cell"}
    else:
        c["profiling_role"] = {"role": "unprofiled_control", "pair": f"wf2b-{group.lower()}-graph-{arm}-l{level}-upgl"}
    if graph_trace:
        c["trace_outputs"] = outs
    return c
def label_cell(group: str, cells: list[dict]) -> dict:
    """The stage's last step: h_evidence.py classify reads Campaign H's H-01 verdict and labels every instrumented cell of the stage (fail closed: a missing verdict gives diagnostic_only)."""
    kinds = []
    for c in cells:
        role = c["profiling_role"]
        if role["role"] == "uninstrumented_control":
            kinds.append(f"{c['id']}:off")
            continue
        kinds.append(f"{c['id']}:" + ("ctl" if role["role"] == "unprofiled_control" else ("node" if "-node-" in c["id"] else "trace") + f":{role['pair']}"))
    q = f"wf2b-{group.lower()}"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/h_evidence.py", "classify", "--verdict", H01_VERDICT, "--root", ggh.RUNROOT, "--plan", "WF2-B"]
    for k in kinds:
        argv += ["--cell", k]
    argv += ["--out", f"{ggh.RUNROOT}/{q}-labels/labels.json"]
    c = ggh.cpu_h(f"{q}-labels", "FOXFIRE-WILDFIRE2", "WF2-B", argv,
                  ["writes labels.json: a control or trace is `qualified` only when the H-01 verdict says instrumented_throughput_qualified; node-level cells are `diagnostic_only` by declaration; a graph-level "
                   "trace also needs the 0.80 rate ratio to its control", "exits 0 whatever the labels are"], ggh.H_EVIDENCE_INPUTS + [H01_VERDICT], [f"{ggh.RUNROOT}/{q}-labels/labels.json"])
    c.update(group=group, est_s=10)
    return c
def enumerate_cell(node: dict) -> dict:
    """v2: node-level kernel enumeration of one node trace, from the trace's own sqlite (dispatch_families.py enumerate; CPU only, runs after the labels)."""
    arm, level = node["workload"]["spec"], node["workload"]["levels"][0]
    sqlite = next(o for o in node["trace_outputs"] if o.endswith(".sqlite"))
    cid = node["id"].replace("-node-", "-enum-")
    argv = ["${FOXFIRE_PY}", "tools/wildfire/dispatch_families.py", "enumerate", "--sqlite", sqlite, "--json", f"{ggh.RUNROOT}/{cid}/families.json"]
    c = ggh.cpu_h(cid, "FOXFIRE-WILDFIRE2", "WF2-B", argv,
                  ["exit 0 once families.json is written from the node trace's sqlite: launches per (area, family), the kernel names behind each and the names no rule maps; exit nonzero when the trace is absent or unreadable",
                   "node-level enumeration is diagnostic_only: it says which kernels ran inside the captured graphs, never how fast"],
                  ["tools/wildfire/dispatch_families.py", "tools/wildfire/nsight/parse_nsys.py", "tools/wildfire/nsight/report.py", "tools/wildfire/nsight/metrics.py", "tools/wildfire/nsight/parse_ncu.py"],
                  [f"{ggh.RUNROOT}/{cid}/families.json"])
    c.update(group=node["group"], est_s=10, enumerates=node["id"])
    return c
def compare_families_cell(arm_key: str, e1: dict, e2: dict) -> dict:
    cid = f"wf2b-b1-families-{arm_key}-l1-vs-l2-upgl"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/dispatch_families.py", "compare", "--a", e1["outputs"][0], "--b", e2["outputs"][0]]
    c = ggh.cpu_h(cid, "FOXFIRE-WILDFIRE2", "WF2-B", argv, ["exit 0: prints the families present at 1 session and not at 2 (and the reverse) with launch counts; diagnostic_only"],
                  ["tools/wildfire/dispatch_families.py", "tools/wildfire/nsight/parse_nsys.py", "tools/wildfire/nsight/report.py", "tools/wildfire/nsight/metrics.py", "tools/wildfire/nsight/parse_ncu.py"], [])
    c.update(group="B1", est_s=5)
    return c
def group_cells(group: str, levels: tuple[int, ...], revision: str = "v1") -> list[dict]:
    out = []
    for arm in ("s0", "mtp2"):
        for L in levels:
            if revision != "v1" and group == "B1" and arm == "s0":
                out.append(build(group, arm, L, "off"))
            out += [build(group, arm, L, "ctl"), build(group, arm, L, "graph", "graph"), build(group, arm, L, "node", "node")]
    tail = [label_cell(group, out)]
    if revision == "v1":
        for c in out:
            c.pop("trace_outputs", None)                  # v1 is the frozen WILDFIRE II data: no new key
    if revision != "v1" and group == "B1":
        enums = [enumerate_cell(c) for c in out if "-node-" in c["id"]]
        by = {(e["enumerates"]): e for e in enums}
        tail += enums + [compare_families_cell(arm, by[f"wf2b-b1-node-{arm}-l1-upgl"], by[f"wf2b-b1-node-{arm}-l2-upgl"]) for arm in ("s0", "mtp2")]
    return out + tail
def doc(revision: str = "v1") -> dict:
    groups = {"B1": group_cells("B1", (1, 2), revision), "B2": group_cells("B2", (1, 2)), "B3": group_cells("B3", (4,))}
    stages = {}
    for g, cs in groups.items():
        est = sum(c["est_s"] for c in cs)
        stages[g] = {"cells": [c["id"] for c in cs], "est_s": est, "budget_s": ga.budget_s(est), "configuration": {"kv": CONFIG[g][0], "max_context": CONFIG[g][1]},
                     "role": {"B1": "primary: the one-to-two-session timeline and node-level dispatch evidence at Campaign H's configuration, speculation off and MTP 2",
                              "B2": "the same at Campaign G's configuration (the plateau side); run after A1 says whether the configuration step matters (rule R1); engine is UPGL, not the original UP",
                              "B3": "confirmation at 4 sessions after B1; never a reason to delay B1"}[g]}
    extra = {} if revision == "v1" else {"revision": revision, "b1_plan_id": B1_PLAN_ID[revision], "b2": "not authorized by this revision: after A3 the report records only whether B2's problematic-configuration trace is justified",
                                         "lifecycle": "every experimental server runs in an owned process group (tools/wildfire/proc_scope.py): the next cell starts only when the previous supervisor, its engine children and every owned descendant are gone, the GPU is released and the port is free; readiness and requests are bound to the cell's own identity"}
    return {**extra, "schema": 1, "plan": "WF2-B", "campaign": "FOXFIRE WILDFIRE II section 4", "run": "never run by this tool; B0 (profiler_lifecycle fixture, CPU) must pass before any of these is frozen. No GPU use on this host.",
            "profiler": {"tool": "Nsight Systems 2026.1.3.425 (the pin of results/wildfire/nsight/stage-manifest.json); esnixi also carries 2026.3.2.476, not pinned",
                         "capture": f"--delay={DELAY_S} --duration={DURATION_S} --kill=none --trace=cuda --sample=none --cpuctxsw=none --cuda-memory-usage=false",
                         "lifecycle": pl.STATES, "overhead_limit_ratio": ga.ggh.pp.OVERHEAD_LIMIT_RATIO},
            "preconditions": {"B0": "tests/wildfire/test_profiler_lifecycle.py passes (dummy long-running process under the nsys lifecycle model)",
                              "B0b": "a one-minute CPU-only check on the GPU host before the first cell, inside the authorized window: `nsys profile --duration=3 --kill=none -- sleep 20` leaves sleep running and exports the report (the measured behaviour of 2026.1.3.425 on gremlin-1)"},
            "stages": stages, "cells": [c for cs in groups.values() for c in cs]}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--revision", choices=REVISIONS, default="v1", help="v1 (default) reproduces the frozen WILDFIRE II plan data; v2 is the FLIGHTCHECK B1")
    a = ap.parse_args(argv)
    text = json.dumps(doc(a.revision), indent=1, sort_keys=True) + "\n"
    out = OUT if a.revision == "v1" else OUT_V2
    if a.check:
        return 0 if out.exists() and out.read_text() == text else 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    d = json.loads(text)
    for k, s in d["stages"].items():
        print(f"stage {k}: {len(s['cells'])} cells, est {s['est_s']} s, budget {s['budget_s']} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())

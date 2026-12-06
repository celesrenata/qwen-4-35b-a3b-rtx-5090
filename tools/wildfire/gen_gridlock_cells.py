#!/usr/bin/env python3
"""Writes results/wildfire/gridlock/gridlock-cells.json (GRIDLOCK concurrency isolation, corrected MTP 8K/128K, focused Nsight Systems traces) and
results/wildfire/gridlock/dflash2-cells-g.json (the corrected DFlash2 diagnostics of gen_dflash2_cells_g.py). Data only: nothing here starts an engine or a server.
  gen_gridlock_cells.py [--check]    write, or with --check exit 1 when a committed file differs
Why (docs/FIREBREAK_CAMPAIGN_F_RESULTS.md): six agents reached 65 / 110 / 114 tok/s aggregate (s0 / MTP 2 / MTP 4) with a 72 ms median inter-token time, against
292 tok/s single-stream decode. These cells separate the candidates. Every GRIDLOCK cell runs engine UP, NVFP4 KV, --max-context 16384, --max-running 6, --prefill 256,
the same expert profile and reserve as F-06 (controls), arms s0 first, then MTP 2 and MTP 4:
  A  gl-a-*   decode-only saturation, nearest valid equivalent (agent_load.py --burst decode): synchronized bursts of 1, 2, 4, 6 short-prompt long-output requests;
              the window from the last first token to the first completion has every sequence decoding and none prefilling. The server has no decode-only mode
              and admission always prefills, so a clean decode-only measurement is impossible; this window is the closest equivalent.
  B  gl-b-*   synchronized arrival (agent_load.py --burst arrival): 1, 2, 4, 6 requests of the F-06 mix submitted together: batched prefill competing with decode.
  C  gl-c-*   the exact F-06 workload (agent_load.py sustained loop, unchanged arguments: 6 agents, seed 20260101, 30/240/30 s) on a fresh server.
  M  gl-m8k-*, gl-m128k-*   the MTP 8K and 128K speculation benchmarks Campaign F could not run, on the corrected workloads-v2 (every item fits prompt + max_new + 8).
  T  gl-trace-*   Nsight Systems (never Nsight Compute) on the server while six decode requests overlap and then six F-06-mix requests arrive at once:
              a decode-dominant interval and an interval where fresh prefills compete with decode; gridlock_trace.py classifies the per-iteration path.
Arrival schedules, output budgets, precision and engine identity are fixed per cell (workload); the GRIDLOCK report never compares a trace cell's rate with an untraced one."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import agent_load as al  # noqa: E402
import gen_dflash2_cells_g as gdg  # noqa: E402
import gen_f_cells as gf  # noqa: E402
import gen_server_cells as gsc  # noqa: E402
import profiling_plan as pp  # noqa: E402
OUT = ROOT / "results" / "wildfire" / "gridlock" / "gridlock-cells.json"
OUT_DF = ROOT / "results" / "wildfire" / "gridlock" / "dflash2-cells-g.json"
WL1 = gf.WL
WL2 = "results/wildfire/gridlock/workloads-v2"
RUNROOT, PORT = gf.RUNROOT, gf.PORT
ARMS = ["s0", "mtp2", "mtp4"]
LEVELS = [1, 2, 4, 6]
REPEATS = 2
CTX, KV, MAX_RUNNING, SEED = 16384, "nvfp4", 6, 20260101
# Campaign F findings this campaign preserves (docs/FIREBREAK_CAMPAIGN_F_RESULTS.md section 3, server-side `[server] ... done` rates, UP engine)
MTP_FINDINGS = {"32K_novel_s0_tok_s": 292.0, "32K_novel_mtp2_tok_s": 456.5, "32K_novel_mtp8_tok_s": 450.3, "32K_copy_heavy_mtp8_tok_s": 810.2,
                "reference_depth_novel": 2, "note": "depth 2 is the current novel-workload reference, not a universal optimum"}
SIX_AGENT_FINDINGS = {"s0_tok_s": 65.0, "mtp2_tok_s": 110.0, "mtp4_tok_s": 114.1, "inter_token_ms_median": 72.0, "fairness_min": 0.999, "windows_wider_than_1": 0.92}
TASK_QUALITY = {"runnable_passed": 12, "runnable": 12, "invalid_harness_cases": 2, "claim": "12/12 runnable plus 2 invalid harness cases; no 14/14 claim, no production parity claim"}
DECLARE = {"decode_rate_source": "server_done_lines", "output_tokens": "usage.completion_tokens", "eos": "stop_or_length"}
def controls() -> dict:
    c = gf.controls(KV)
    c["arrival"] = "fixed per cell: barrier-synchronized bursts (A, B) or the seeded F-06 agent loop (C)"
    c["engine_identity"] = "UP 91d60ed1 on every GRIDLOCK cell"
    return c
def server(arm: str, cid: str, ctx: int = CTX, kv: str = KV, running: int = MAX_RUNNING, wrapper: list[str] | None = None) -> tuple[list[str], str | None]:
    spec, _, _ = gf.ARMS[arm]
    dl = f"{RUNROOT}/{cid}/{cid}.draft.log" if spec >= 2 else None
    cmd = gf.server_command(arm, ctx, kv, dl, running)
    return (list(wrapper or []) + cmd), dl
def burst_items(pattern: str) -> list[dict]:
    """Every request a burst cell sends (all levels and repeats), for the preflight context check."""
    out, seen = [], set()
    for L in LEVELS:
        for rep in range(REPEATS):
            for item, msgs, mx in al.burst_requests(pattern, L, rep, SEED, ROOT / WL1):
                if item not in seen:
                    seen.add(item)
                    out.append((item, msgs, mx))
    return out
def burst_cell(pattern: str, arm: str, levels=LEVELS, repeats=REPEATS, trace: bool = False, lowoverhead: tuple[int, int] | None = None, cid: str | None = None) -> dict:
    """lowoverhead=(delay_s, duration_s) swaps the Campaign G nsys recipe for profiling_plan.py's (warm, bounded, narrow); cid renames a cell (the matched control)."""
    tag = {"decode": "a", "arrival": "b"}.get(pattern, "trace")
    cid = cid or (f"gl-{tag}-{arm}-up" if not trace else f"gl-trace-{arm}-up")
    wrapper, nsys_out = (None, [])
    if trace and lowoverhead:
        wrapper, nsys_out = pp.nsys_wrapper(cid, RUNROOT, *lowoverhead)
    elif trace:
        wrapper, nsys_out = gsc.nsys_wrapper(cid)
        wrapper = [x if not x.startswith("--duration") else "--duration=150" for x in wrapper]
        wrapper.insert(wrapper.index("--force-overwrite=true"), "--delay=75")
    srv, dl = server(arm, cid, wrapper=wrapper)
    argv = ["${FOXFIRE_PY}", "tools/wildfire/agent_load.py", "--base-url", f"http://127.0.0.1:{PORT}", "--out", f"{RUNROOT}/{cid}", "--burst", pattern,
            "--levels", ",".join(map(str, levels)), "--repeats", str(repeats), "--seed", str(SEED), "--workloads", WL1]
    spec = gf.ARMS[arm][0]
    if dl:
        argv += ["--draft-log", dl]
    argv += ["--"] + srv
    pats = pattern.split(",")
    reqs = [(i, m, x) for p in pats for (i, m, x) in burst_items(p)]
    n_req = sum(levels) * repeats * len(pats)
    per_burst = max(gf.request_seconds(gf.index().get(i, {}).get("n_prompt_tokens", 400), x) for i, _, x in reqs) + 30
    worst = int(round(gf.LOAD_S + gf.STOP_S + per_burst * len(levels) * repeats * len(pats) + 60 + (120 if trace else 0), -1))
    inline = [{"id": i, "messages": m, "max_new": x} for i, m, x in reqs if i.startswith("decode-")]
    items = [i for i, _, _ in reqs if not i.startswith("decode-")]
    evidence = [f"{RUNROOT}/{cid}/report.json", f"{RUNROOT}/{cid}/requests.json", f"{RUNROOT}/{cid}/server.stdout"] + ([dl] if dl else []) + nsys_out
    kind = "gridlock-trace" if trace else {"decode": "gridlock-decode", "arrival": "gridlock-arrival"}[pattern]
    c = {"id": cid, "feat": "FOXFIRE-GRIDLOCK", "kind": kind, "comparison": not trace, "engine_key": "UP", "mode": "serve", "plan": "GL-T" if trace else f"GL-{tag.upper()}",
         "argv": argv, "arm": gf.ARM_NAME[arm], "kv": KV,
         "inputs": ["tools/wildfire/agent_load.py", "tools/wildfire/spec_bench_client.py", "tools/wildfire/task_eval.py", f"{WL1}/workloads.json", gf.PROFILE],
         "est_s": worst // 2, "worst_s": worst, "evidence_class": "runtime dispatch" if trace else "qualified performance", "controls": controls(),
         "assertions": ["server healthy, SIGINT exit 0 (server_stop in report.json)", f"{n_req} requests, every one counts_valid (agent_load exits 1 otherwise)",
                        "every request has a matched `[server] sN done` line (done_matched == requests; a request without one is excluded from every server-side rate)"],
         "acceptance": ["per burst level: aggregate output tok/s in the saturation window (A) or over the burst (B), server per-request decode rates, overlap, queueing; "
                        "separated metrics never sum overlapping intervals"],
         "workload": {"pattern": pattern, "levels": levels, "repeats": repeats, "seed": SEED, "spec": spec, "drafter": gf.ARMS[arm][1], "kv": KV, "max_context": CTX,
                      "max_running": MAX_RUNNING, "concurrency": max(levels), "workloads": WL1, "inline_requests": inline, "agent_items": items},
         "preflight": dict(DECLARE, evidence=evidence)}
    if pattern == "decode":
        c["decode_only_note"] = ("no clean decode-only measurement exists in the engine: a request is admitted with its prefill, and the server has no decode-only switch; "
                                 "the nearest valid equivalent is the saturation window [last first token, first completion] of a burst of short prompts")
    if trace:
        c["trace"] = {"tool": "Nsight Systems (nsys profile; no Nsight Compute)", "delay_s": 75, "duration_s": 150, "intervals": ["decode-dominant: the decode burst at 6", "prefill competing with decode: the arrival burst at 6"],
                      "analyzer": "tools/wildfire/gridlock_trace.py --sqlite <cid>.sqlite --draft-log <draft log>", "outputs": nsys_out,
                      "never_compare_rates_with": "untraced cells (nsys adds launch overhead): the trace answers which path runs, not how fast"}
        c["acceptance"] = ["gridlock_trace.py reports per scheduler iteration: active and serviced sequences, verify rows, packed rows, target invocations, launches, dispatch families, "
                           "expert union, graph use, GPU busy/idle, CPU sync spans, prefill vs decode; and the classification of the 72 ms inter-token time"]
    return c
def exact_f06_cell(arm: str) -> dict:
    c = json.loads(json.dumps(gf.agent_cell(arm)))
    old = c["id"]
    cid = f"gl-c-{arm}-up"
    c["argv"] = [x.replace(old, cid) for x in c["argv"]]
    dl = next((x for x in c["argv"] if x.endswith(".draft.log")), None)
    c.update(id=cid, feat="FOXFIRE-GRIDLOCK", plan="GL-C", controls=controls(), preflight=dict(DECLARE, evidence=[f"{RUNROOT}/{cid}/report.json", f"{RUNROOT}/{cid}/requests.json",
                                                                                                                  f"{RUNROOT}/{cid}/server.stdout"] + ([dl] if dl else [])))
    c["workload"] = dict(c["workload"], concurrency=6)
    c["exact_f06"] = {"from_cell": old, "unchanged": "agent_load.py arguments, server flags, seed, phases and task set are F-06's; only the run directory differs",
                      "separated_metrics": "report.json `separated` is added from server.stdout; compute_metrics (the F-06 figures) is unchanged"}
    c["assertions"] = c["assertions"] + ["report.json `separated.done_unmatched` is 0"]
    return c
def mtp_cell(label: str, arm: str, classes: list[str]) -> dict:
    idx = json.loads((ROOT / WL2 / "workloads.json").read_text())["items"]
    picked = {i: e for i, e in idx.items() if e["label"] == label and e["k"] == 0 and e["scheduled"] and e["cls"] in classes}
    c = json.loads(json.dumps(gf.bench_cell(label, arm, picked)).replace(WL1, WL2))
    old = c["id"]
    cid = f"gl-m{label.lower()}-{arm}-up"
    c["argv"] = [x.replace(old, cid) for x in c["argv"]]
    a = c["argv"]
    a[a.index("--"):a.index("--")] = ["--items", ",".join(sorted(picked)), "--done-log", f"{RUNROOT}/{cid}/bench.server.stdout"]
    c.update(id=cid, feat="FOXFIRE-MTP-CORRECTED", plan=f"GL-M{label}", preflight=dict(DECLARE, evidence=[f"{RUNROOT}/{cid}/bench.json", f"{RUNROOT}/{cid}/bench.server.stdout"]))
    c["measure"] = dict(c["measure"], decode_rate_source="server_done_lines",
                        decode="the server's `[server] sN done ... tg=N R t/s` line per request (the client's event-spacing rate reads about 2x high and is not used)")
    c["corrected_from"] = {"cell": old, "why": "Campaign F F-05a/F-05c stopped at their first step: structured_json-8K-0 and novel_code-128K-0 exceeded prompt + max_new + CTX_SLACK 8",
                           "workloads": WL2}
    return c
def lowoverhead_cells(arm: str, levels=(6,), delay_s: int = 75, duration_s: int = 30) -> list[dict]:
    """The lower-overhead profiling pair of docs/GRIDLOCK_PROFILING_METHOD.md for one arm: the unprofiled control and the profiled cell run the identical workload
    (same pattern, levels, seed, flags). delay_s must be taken from the control's timeline (engine warm) before the pair is frozen. Never part of cells(): Campaign G's
    frozen plan is unchanged; the pair is written by `--lowoverhead-out`."""
    ctl = burst_cell("decode", arm, levels=list(levels), repeats=1, cid=f"gl-lo-ctl-{arm}-up")
    tr = burst_cell("decode", arm, levels=list(levels), repeats=1, trace=True, lowoverhead=(delay_s, duration_s), cid=f"gl-lo-trace-{arm}-up")
    ctl["profiling_role"] = {"role": "unprofiled_control", "pair": tr["id"]}
    tr["profiling_role"] = {"role": "profiled", "pair": ctl["id"], "recipe": {k: v["decision"] for k, v in pp.RECIPE.items()}, "overhead_limit_ratio": pp.OVERHEAD_LIMIT_RATIO,
                            "label_rule": "profiling_plan.py evidence_label: quantitative only with a matched control within the limit and a clean shutdown, else diagnostic_only"}
    tr["trace"] = dict(tr["trace"], delay_s=delay_s, duration_s=duration_s, domains="cuda only", graph_trace="graph", scheduler_events="same interval, CLOCK_MONOTONIC",
                       analyzer="tools/wildfire/gridlock_trace.py analyze --workers 16 and tools/wildfire/gridlock_critical_path.py --cell <cell dir>")
    tr["assertions"] = tr["assertions"] + ["server_stop returncode 0, killed_after_grace false and `[server] stopped` in server.stdout (clean shutdown evidence)",
                                           "profiled / unprofiled decode-active rate reported next to the label (profiling_plan.py)"]
    return [ctl, tr]
def cells() -> list[dict]:
    out = []
    for arm in ARMS:
        out.append(burst_cell("decode", arm))
    for arm in ARMS:
        out.append(burst_cell("arrival", arm))
    for arm in ARMS:
        out.append(exact_f06_cell(arm))
    import gen_spec_workloads as gw
    for arm in ("s0", "mtp2", "mtp4", "mtp8"):
        out.append(mtp_cell("8K", arm, list(gw.CLASSES)))
    for arm in ("s0", "mtp2", "mtp8"):
        out.append(mtp_cell("128K", arm, ["novel_code", "debugging", "repo_copy"]))
    for arm in ("s0", "mtp2"):
        out.append(burst_cell("decode,arrival", arm, levels=[6], repeats=1, trace=True))
    return out
def document() -> dict:
    cs = cells()
    return {"schema": 1, "campaign": "FOXFIRE GRIDLOCK", "run": "never run by this tool; Phase 2 freezes plans from these cells after preflight.py certifies them. No GPU use on this host.",
            "preserved_findings": {"mtp": MTP_FINDINGS, "six_agents": SIX_AGENT_FINDINGS, "task_quality": TASK_QUALITY},
            "arm_order": "s0 first, then MTP 2, then MTP 4 (A, B, C); the trace cells s0 then MTP 2",
            "limits": ["est_s is half of worst_s (an assumption until measured)", "a clean decode-only measurement is impossible in this server; cell A is the nearest equivalent",
                       "GPU prefill/decode/idle time comes only from the trace cells (gridlock_trace.py), never from client timestamps"],
            "cells": cs}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--lowoverhead-out", help="also write the lower-overhead profiling pairs (control + profiled, arms s0 and mtp2) to this file; not part of the frozen cells")
    a = ap.parse_args(argv)
    if a.lowoverhead_out:
        pathlib.Path(a.lowoverhead_out).write_text(json.dumps({"schema": 1, "method": "docs/GRIDLOCK_PROFILING_METHOD.md",
                                                               "cells": [c for arm in ("s0", "mtp2") for c in lowoverhead_cells(arm)]}, indent=1) + "\n")
    text = json.dumps(document(), indent=1) + "\n"
    df = json.dumps({"schema": 1, "campaign": "FOXFIRE FIREBREAK recovery (corrected F-01/F-02)", "window_2": "HELD: no DFlash2 performance cell exists here",
                     "cells": gdg.cells()}, indent=1) + "\n"
    if a.check:
        return 0 if OUT.exists() and OUT.read_text() == text and OUT_DF.exists() and OUT_DF.read_text() == df else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    OUT_DF.write_text(df)
    d = json.loads(text)
    print(f"{len(d['cells'])} GRIDLOCK cells -> {OUT}; {len(json.loads(df)['cells'])} DFlash2 cells -> {OUT_DF}")
    for c in d["cells"]:
        print(f"  {c['id']:28s} {c['kind']:18s} worst {c['worst_s']:5d} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())

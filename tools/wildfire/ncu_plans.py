#!/usr/bin/env python3
"""OVERDRIVE phase 2 FEAT-006: Nsight Compute plan identities (data only; nothing here runs ncu, an engine or a GPU).
  ncu_plans.py [--check]   write results/wildfire/overdrive2/ncu-cells.json, or with --check exit 1 when the committed file differs

Why a redesign (docs/NCU_REDESIGN.md): Campaign O's o-03 profiled one hc8_norm launch and then went silent until its 80 s kill, and o-04 (launch-skip 200)
printed 'captured the 1-token window' and profiled nothing in 170 s. The UP decode runs inside CUDA graphs with programmatic dependent launch, persistent
one-CTA-per-SM kernels (hc_fused_kernel, k_mid) that wait on counters in global memory, and side branches at stream priority -5; kernel replay serializes
all of that. That is a source-derived and log-derived suspicion, not a measurement. The three plan identities, cheapest and most isolated first:
  o2-ncu-graph-probe    (A) ncu --graph-profiling graph on a 1K-prompt, 2-token run, one metric: do graph launches profile at all
  o2-ncu-eager-probe    (B) --no-capture --no-pool eager path, NVTX or a counted launch-skip, --launch-count 3 (preceded by the counting step o2-ncu-eager-count)
  o2-ncu-kernel-replay  (C) the compiled parity programs of flake output basalt-ncu-replay: each kernel launched outside any graph with plain device buffers
Step limits are a function (derive_limit) of the measurements recorded in MEASURED and of a stated per-launch upper bound; none is a raised timeout."""
from __future__ import annotations
import argparse
import json
import math
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire" / "nsight"))
import metrics as ncu_metrics  # noqa: E402
OUT = ROOT / "results" / "wildfire" / "overdrive2" / "ncu-cells.json"
RUN = "${FOXFIRE_RUN_ROOT}"
NCU = "${FOXFIRE_NCU_BIN}"
PROFILE = "results/firstlight/expert-profile-qwen4exp-40x256.prof"
IDS_1K = "results/wildfire/ids/coding_1K.txt"
# ---------------------------------------------------------------------------------------------- recorded measurements (source: Campaign O raw evidence)
MEASURED = {
    "source": "results/overdrive/raw/co-w1-r1 (gitignored; SHA-256 of the files named in docs/NCU_REDESIGN.md): executor-*/result.json step walls, o-03/o-04 engine stderr",
    "unprofiled_cold_step_wall_s": 18.7,      # executor-o-01 dec8K_A1: first engine start of the window, 8K prompt, 128 new tokens (engine load + prefill + decode, pack not yet warm)
    "unprofiled_warm_step_wall_s": 7.88,      # slowest other warm step of the same family (executor-o-07 corr_ctrl_8K_c256, 8K prompt); includes load
    "ncu_prefill_tok_per_s": 231.5,           # o-03 ncu_probe.stderr 'prefill 725 tokens in 3 chunks, 3131.7 ms (231.5 tok/s)': prefill under ncu interception
    "ncu_prefill_8K_tok_per_s": 279.1,        # o-04 ncu_decode.stderr 'prefill 7662 tokens in 30 chunks, 27455.8 ms'
    "o03_killed_after_s": 80.0, "o04_killed_after_s": 170.0,   # both ended by the step limit with no profiled launch past the first
    "decode_round_period_us_median": 4555.7, "decode_rounds_in_window": 19,   # nsys_up_dec8K.json rounds
}
# stated upper bounds that are NOT measured (named so tests and the doc keep them apart from MEASURED)
STATED = {"ncu_per_launch_upper_s": 3.0, "ncu_fixed_upper_s": 20.0, "parity_program_upper_s": 30.0, "graph_launch_upper_s": 3.0}
WINDOW_CEILING_S = 2700          # the absolute outage ceiling of the approved window pattern
MAX_STEP_SHARE = 0.05            # no step may take more than this share of the window ceiling
MAX_PLAN_SHARE = 0.25            # no plan more than this share
def ceil10(x: float) -> int:
    return int(math.ceil(x / 10.0) * 10)
def derive_limit(prompt_tokens: int, launches: int, *, engine: bool = True, per_launch_s: float | None = None) -> dict:
    """Step limit in seconds and its derivation. engine: an engine process is started (cold start wall, measured, covers load and a prefill without ncu)
    and the prompt is prefetched under ncu interception at the measured ncu rate; plus a stated per-launch bound and a fixed bound."""
    per = STATED["ncu_per_launch_upper_s"] if per_launch_s is None else per_launch_s
    start = MEASURED["unprofiled_cold_step_wall_s"] if engine else STATED["parity_program_upper_s"]
    prefill = prompt_tokens / MEASURED["ncu_prefill_tok_per_s"] if engine else 0.0
    total = start + prefill + per * launches + STATED["ncu_fixed_upper_s"]
    return {"limit_s": ceil10(total), "start_s": start, "prefill_under_ncu_s": round(prefill, 1), "per_launch_s": per, "launches": launches,
            "fixed_s": STATED["ncu_fixed_upper_s"],
            "formula": "ceil10(start + prompt_tokens / ncu_prefill_tok_per_s + per_launch_s * launches + fixed_s)",
            "inputs": {"measured": ["unprofiled_cold_step_wall_s" if engine else "none (no process of this kind was ever run)", "ncu_prefill_tok_per_s"],
                       "stated_upper_bound_not_measured": ["ncu_per_launch_upper_s", "ncu_fixed_upper_s"] + ([] if engine else ["parity_program_upper_s"])}}
def metric_set(full: bool) -> list[str]:
    if not full:
        return ["gpu__time_duration.sum"]
    names = [m for g in ("time", "memory_throughput", "occupancy", "warp_stalls") for m in ncu_metrics.METRICS[g]]
    assert set(names) <= set(ncu_metrics.all_metrics())
    return names
def ncu_argv(out: str, *, replay: str, cache: str, extra: list[str], metrics: list[str]) -> list[str]:
    return [NCU, "--replay-mode", replay, "--clock-control", "none", "--cache-control", cache, "--target-processes", "all", "--force-overwrite", "-o", out,
            *extra, "--metrics", ",".join(metrics)]
def engine_args(new: int, extra: list[str]) -> list[str]:
    return ["--model", "${FOXFIRE_PACK}", "--tokens-file", IDS_1K, "--max-context", "8192", "--kv", "fp16", "--spec", "2", "--prefill", "256", "--greedy", "--gpu", "0",
            "--vram-reserve-mib", "1024", "--expert-profile", PROFILE, *extra, "--max-new", str(new)]
PROMPT_1K = 726   # tokens of results/wildfire/ids/coding_1K.txt (tests recount)
def cell(cid, plan, order, mode, engine_key, argv, inputs, lim, evidence, assertions, acceptance, **more):
    c = {"id": cid, "feat": "FEAT-006", "plan": plan, "chain_order": order, "engine_key": engine_key, "mode": mode, "argv": argv, "inputs": inputs,
         "est_s": round(lim["limit_s"] / 3, 1), "worst_s": lim["limit_s"], "limit_derivation": lim, "evidence_class": evidence,
         "privileged": "only the profiled process (ncu), nothing persistent: no profiling permission, driver, sysctl or unit change; if the unit itself must be root, the approved "
                       "secret-masking drop-in pattern b09c5dd9 is the fallback and needs a new owner approval",
         "fail_fast": "a nonzero exit, a step limit hit, or zero profiled launches ends the chain: later cells of the plan do not run",
         "assertions": assertions, "acceptance": acceptance}
    c.update(more)
    return c
def build() -> dict:
    cells = []
    # ---- (A) graph granularity: does a graph launch profile at all
    out = f"{RUN}/o2-ncu-graph-probe/graph_probe"
    lim = derive_limit(PROMPT_1K, 1)
    argv = ncu_argv(out, replay="kernel", cache="none", extra=["--graph-profiling", "graph", "--launch-count", "1"], metrics=metric_set(False))
    cells.append(cell("o2-ncu-graph-probe", "o2-ncu-graph-probe", 1, "ncu", "UP", argv + ["${FOXFIRE_ENGINE_BIN_UP}"] + engine_args(2, []),
                      [IDS_1K, PROFILE], lim, "runtime dispatch",
                      ["exit 0 within the derived limit", "the report has at least one profiled workload whose name is a graph (ncu_graph_probe.ncu-rep, tools/wildfire/nsight/parse_ncu.py)",
                       "unprofiled first-token ids equal the same run without ncu (profiling must not change them)"],
                      ["PASS: a graph workload with gpu__time_duration.sum is reported. Then the chain goes to B only to localize kernels inside the graph; cache-control is none because a "
                       "graph is one workload (no per-kernel flush)",
                       "FAIL (limit hit or zero workloads): graph profiling does not work for this graph (PDL / persistent kernels / side streams): record it and continue with B",
                       "ncu durations are instrumented, never production timings"],
                      expected_outputs=[f"{out}.ncu-rep"], profiled_launches=1, cache_control="none", graph_profiling="graph"))
    # ---- (B) eager path: counting step then ncu with NVTX or a counted launch-skip
    cnt_out = f"{RUN}/o2-ncu-eager-count/eager_count"
    lim_c = derive_limit(PROMPT_1K, 0)
    lim_c = dict(lim_c, limit_s=ceil10(3 * lim_c["limit_s"] / 2 + 30), formula=lim_c["formula"] + " then x1.5 + 30 s for nsys")
    cnt = ["${FOXFIRE_NSYS_BIN}", "profile", "--trace=cuda,nvtx", "--sample=none", "--cpuctxsw=none", "--duration=60", "--force-overwrite=true", "--export=sqlite", "-o", cnt_out]
    cells.append(cell("o2-ncu-eager-count", "o2-ncu-eager-probe", 2, "generate", "UP", cnt + ["${FOXFIRE_ENGINE_BIN_UP}"] + engine_args(2, ["--no-capture", "--no-pool"]),
                      [IDS_1K, PROFILE], lim_c, "runtime dispatch",
                      ["exit 0 within the derived limit", "the sqlite is parsed by tools/wildfire/nsight/parse_nsys.py: kernel names and launch order of the eager path, and whether NVTX rows exist (domain basalt)",
                       "kernel names are compared with the UP graph trace results/overdrive/nsys/nsys_up_dec8K.json; hc_fused_kernel and k_mid are expected ABSENT (source: only the verify and draft graphs call hc_fused_read / mid_chain)"],
                      ["the output of this cell sets o2-ncu-eager-probe's selector: NVTX rows present -> --nvtx-include basalt@decode_window]; absent -> --launch-skip N computed from the first matching launch order",
                       "--no-capture needs --no-pool (the engine refuses otherwise): the run omits the routed experts, so it is a different model and a GPU-only floor, not the production decode; "
                       "no numerical or performance claim about the production path follows from it"],
                      expected_outputs=[f"{cnt_out}.sqlite"], supplies="NCU_EAGER_SELECTOR"))
    out = f"{RUN}/o2-ncu-eager-probe/eager_probe"
    lim = derive_limit(PROMPT_1K, 3)
    argv = ncu_argv(out, replay="kernel", cache="all", extra=["--nvtx", "--nvtx-include", "basalt@decode_window]", "--launch-count", "3"], metrics=metric_set(True))
    cells.append(cell("o2-ncu-eager-probe", "o2-ncu-eager-probe", 3, "ncu", "UP", argv + ["${FOXFIRE_ENGINE_BIN_UP}"] + engine_args(2, ["--no-capture", "--no-pool"]),
                      [IDS_1K, PROFILE], lim, "runtime dispatch",
                      ["exit 0 within the derived limit", "3 profiled launches, kernel names listed and classified present / not_collected / not_applicable (parse_ncu)",
                       "the profiled kernel names are a subset of the names of o2-ncu-eager-count"],
                      ["PASS only for the kernels the eager path launches; kernels absent from the eager path are reported 'needs C', never inferred",
                       "if o2-ncu-eager-count shows no NVTX rows the staging step replaces --nvtx/--nvtx-include by --launch-skip N (a counted value) before freezing",
                       "cache-control all: weights are cold per layer in decode"],
                      expected_outputs=[f"{out}.ncu-rep"], profiled_launches=3, cache_control="all", selector_pending="NCU_EAGER_SELECTOR"))
    # ---- (C) isolated real-shape kernel replay: the compiled parity programs of basalt-ncu-replay
    progs = [("hc_fused", "ncu_replay_hc_fused_parity", ["3", "1", "8", "--check-only"], "hc_fused_kernel", "hc_fused_kernel<2,false>: 81 launches per round"),
             ("k_mid", "ncu_replay_mid_chain_parity", ["3"], "k_mid", "mkmid_a3b::k_mid<2,14,14,14>: 30 launches per round"),
             ("native_grouped", "ncu_replay_native_grouped_parity", ["--bench"], "native_gu_multi_kernel|native_down_sub8_kernel",
              "native_gu_multi_kernel<40>, native_down_sub8_kernel<40>: 40 launches per round each"),
             ("dense_tc", "ncu_replay_dense_tc_parity", ["--bench-only"], "dense_tc_one_kernel|dense_tc_tile_kernel", "dense_tc_one_kernel: 30 per round"),
             ("hc8", "ncu_replay_hc8_parity", ["--a3b"], "hc8_(down|up)_kernel", "hc8_down/up: outside the graphs"),
             ("dec_commit", "ncu_replay_dec_commit_parity", [], "gdn_commit_layers_dyn_kernel", "gdn_commit_layers_dyn_kernel: 1 per round"),
             ("output_head_q80", "ncu_replay_q80_vhead_parity", ["248320", "3"], "native_small_q80_kernel|native_mmvq_multi_kernel", "output head (Q8_0)"),
             ("output_head_q6k", "ncu_replay_q6k_head_parity", ["248320", "3"], "native_mmvq_multi_kernel|native_q6_k_mmvq_kernel", "output head (Q6_K)")]
    for i, (name, exe, args, regex, why) in enumerate(progs):
        out = f"{RUN}/o2-ncu-kernel-replay/{name}"
        lim = derive_limit(0, 3, engine=False)
        argv = ncu_argv(out, replay="kernel", cache="all", extra=["--kernel-name", f"regex:{regex}", "--kernel-name-base", "function", "--launch-count", "3"], metrics=metric_set(True))
        cells.append(cell(f"o2-ncu-replay-{name}", "o2-ncu-kernel-replay", 4 + i, "ncu", "NCUREPLAY", argv + ["${FOXFIRE_ENGINE_ROOT_NCUREPLAY}/bin/" + exe] + args,
                          [], lim, "compiled",
                          ["exit 0 within the derived limit", "3 profiled launches of the named kernel family (parse_ncu), none inferred",
                           "the program is the parity executable of flake output basalt-ncu-replay (bin SHA-256 in identities.json NCUREPLAY): synthetic real-shape inputs, not the pack's weights"],
                          [f"target: {why}", "isolated process, seconds long, root only for this process; kernels need no Verifier object",
                           "the program's own parity checks run before the profiled launches; --launch-skip is not used because --kernel-name selects only the target family"],
                          expected_outputs=[f"{out}.ncu-rep"], profiled_launches=3, cache_control="all", needs_engine_state=False))
    return {"schema": 1, "feat": "FEAT-006",
            "run": "never run by this tool; each cell is an independently authorized GPU experiment staged by FEAT-009. No GPU use on this host.",
            "chain": ["o2-ncu-graph-probe", "o2-ncu-eager-count", "o2-ncu-eager-probe", "o2-ncu-replay-*"],
            "decision_rule": "A passes -> B localizes kernels inside the graph; A fails -> go to B. B profiles only the kernels the eager path launches; hc_fused / k_mid / mid-chain helpers "
                             "are NOT in it (source) so they are always profiled by C. C is the expansion and the preferred final method.",
            "window_ceiling_s": WINDOW_CEILING_S, "max_step_share": MAX_STEP_SHARE, "max_plan_share": MAX_PLAN_SHARE,
            "measured": MEASURED, "stated_not_measured": STATED, "cells": cells}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    text = json.dumps(build(), indent=1) + "\n"
    if a.check:
        if not OUT.exists() or OUT.read_text() != text:
            print(f"{OUT} differs from the generator")
            return 1
        return 0
    OUT.write_text(text)
    return 0
if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""OVERDRIVE Campaign O: frozen plans in ONE window with one absolute deadline (cap 2,700 s). Deterministic; CPU only; records no authorization.
Writes recipes/foxfire/wildfire/campaign-o/<id>.yaml, results/wildfire/campaign-o/frozen-plans.json and the identity-binding stage scripts
results/wildfire/campaign-o/stage/co-authorize.sh and co-window.sh. The schema is gen_campaign_r.py's, read unchanged by tools/wildfire/campaign.py
and tools/deploy/qwen4-campaign.sh. Admission is the controller's: the full plan budget (estimate + 60 s allowance + kill grace + release + monitoring)
is reserved before the 210 s restoration reserve, rechecked at spawn, never clipped.
Order (docs/OVERDRIVE_CAMPAIGN_O_REQUEST.md): the core plans O-01..O-04 first, then the deferrable O-05, O-07, O-08. O-06 (FP4 expert benchmark) is not
built and is listed under `omitted`. Correctness cells run before performance, dispatch and concurrency cells inside a plan. No plan combines anything
with CUDA 13.5 except O-01 (the toolchain A/B) and the O-05 dispatch traces of that A/B.
Timing model (Campaign R recalibration, docs/COMBUSTION_CAMPAIGN_R_RESULTS.md section 9): step worst case = 45 s + prompt/1,000 tok/s + new/50 tok/s,
expected = 8 s + prompt/3,000 + new/200. Nsight Systems steps: worst = 3x the plain worst + 30 s, expected = 3x + 30 s. Nsight Compute steps use a SEPARATE
model that no run has measured: worst = plain worst + 3 s per profiled launch + 30 s, expected = plain expected + 0.5 s per launch + 10 s. It is conservative
and labelled UNMEASURED; O-03 and O-04 report the real per-launch cost for the next window.
Identity: every engine is an environment variable of the plan (FOXFIRE_ENGINE_BIN = control CUDA 13.3 2a4a5a79, _135 = CUDA 13.5 86a4db34, _GW = ghostwire
candidate, _UP = upstream assimilation candidate), so each cell names its binary in its argv and in the frozen plan hash."""
from __future__ import annotations
import hashlib
import json
import math
import pathlib
import sys
import yaml
ROOT = pathlib.Path(__file__).resolve().parents[2]
for d in ("tools", "tools/firstlight", "tools/wildfire", "tools/wildfire/nsight"):
    sys.path.insert(0, str(ROOT / d))
import foxfire_env  # noqa: E402,F401
import campaign as cp  # noqa: E402
import gen_campaign_r as gcr  # noqa: E402
import gen_campaign_specs as gcs  # noqa: E402
import gen_specs as gs  # noqa: E402
import metrics as ncu_metrics  # noqa: E402
import partition as part  # noqa: E402
import spectre_matrix as sm  # noqa: E402
CAMPAIGN_ID = "overdrive-o-v1"
OUT_DIR = ROOT / "recipes" / "foxfire" / "wildfire" / "campaign-o"
MANIFEST = ROOT / "results" / "wildfire" / "campaign-o" / "frozen-plans.json"
STAGE_DIR = ROOT / "results" / "wildfire" / "campaign-o" / "stage"
CAP_S = 2700
CORE = ("o-01-cuda133-vs-135-abba", "o-02-spectre-controls", "o-03-ncu-hc8", "o-04-ncu-decode-kernels")
RUN_ROOT = f"{gcs.HOST_RUNS}/co-w1-r1"
IDS, HARNESS = gcr.IDS, gcr.HARNESS
FREEZE_S, RELEASE_S = gcr.FREEZE_S, gcr.RELEASE_S
START_MARGIN_S = 30          # stop, validate and T0 before the first admission
LOAD_WORST, LOAD_EXP = 45, 8
NCU_LAUNCH_WORST_S, NCU_LAUNCH_EXP_S, NCU_FIXED_WORST_S, NCU_FIXED_EXP_S = 3.0, 0.5, 20, 10    # UNMEASURED
VERSION_S = 20
PACK_SHA = "6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa"
# engine key -> (suffix of the FOXFIRE_* variables, host out path, bin SHA-256, description)
ENGINES_O = {
    "A": ("", gcs.ENGINES["control"]["out"], "2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a", "control, CUDA 13.3"),
    "B": ("_135", "/nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2", "86a4db349a6b9a650c88dc98c7e1a240e949fc3688cb8b2ecd44eafdb9b74c75", "candidate, CUDA 13.5"),
    "GW": ("_GW", "/nix/store/z25giglsyc3ylz4v1rdc5f7akk3p6hmk-basalt-qwen4-ghostwire-candidate-0.6.2",
           "717facadc6a7767c6b264b65fc11ef4a396aac0183e5500854e334255c92bf29", "ghostwire candidate (patch 0005), CUDA 13.3"),
    "UP": ("_UP", "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
           "91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b", "upstream assimilation bd262913 + patch 0004, CUDA 13.3"),
}
CLOSURES = {"B": "cuda135-closure-manifest.txt", "GW": "ghostwire-closure-manifest.txt", "UP": "upstream-assimilation-closure-manifest.txt"}
EXTRA_HOST_VARS = {
    "FOXFIRE_ENGINE_BIN_GW": ENGINES_O["GW"][1] + "/bin/basalt", "FOXFIRE_ENGINE_ROOT_GW": ENGINES_O["GW"][1],
    "FOXFIRE_CLOSURE_MANIFEST_GW": f"{gcs.HOST_REPO}/results/wildfire/closure/{CLOSURES['GW']}",
    "FOXFIRE_ENGINE_BIN_UP": ENGINES_O["UP"][1] + "/bin/basalt", "FOXFIRE_ENGINE_ROOT_UP": ENGINES_O["UP"][1],
    "FOXFIRE_CLOSURE_MANIFEST_UP": f"{gcs.HOST_REPO}/results/wildfire/closure/{CLOSURES['UP']}",
    "FOXFIRE_NCU_BIN": "/nix/store/z84w409g6h741fy2d0r7jsp1fnnkw4zn-cuda13.3-nsight_compute-2026.2.1.5/bin/ncu",
    "FOXFIRE_NCU_ROOT": "/nix/store/z84w409g6h741fy2d0r7jsp1fnnkw4zn-cuda13.3-nsight_compute-2026.2.1.5",
}
HOST_VARS_O = {**gcs.HOST_VARS, **EXTRA_HOST_VARS}
def binvar(key: str) -> str:
    return "${FOXFIRE_ENGINE_BIN" + ENGINES_O[key][0] + "}"
def engine_vars(key: str) -> list[str]:
    s = ENGINES_O[key][0]
    return [f"FOXFIRE_ENGINE_BIN{s}", f"FOXFIRE_ENGINE_ROOT{s}", f"FOXFIRE_CLOSURE_MANIFEST{s}"]
# ---------------------------------------------------------------- timing model
def ceil10(x: float) -> int:
    return int(math.ceil(x / 10.0) * 10)
def prompt_tokens(ids_name: str) -> int:
    return len((ROOT / IDS / f"{ids_name}.txt").read_text().strip().split(","))
def plain_worst(prompt: int, new: int) -> int:
    return ceil10(LOAD_WORST + prompt / 1000 + new / 50)
def plain_expected(prompt: int, new: int) -> float:
    return round(LOAD_EXP + prompt / 3000 + new / 200, 1)
# ---------------------------------------------------------------- steps
def eargs(context: int, chunk: int = 256, kv: str = "fp16", spec: int = 2, new: int = 32, extra: list[str] | None = None) -> list[str]:
    return ["--max-context", str(context), "--kv", kv, "--spec", str(spec), "--prefill", str(chunk), "--greedy", "--gpu", "0",
            "--vram-reserve-mib", "1024", "--expert-profile", gs.PROFILE] + (extra or []) + ["--max-new", str(new)]
def context_for(prompt: int, new: int) -> int:
    for c in (8192, 16384, 32768, 65536):
        if prompt + new + 64 <= c:
            return c
    raise ValueError("prompt too long for the O contexts")
def ostep(eid: str, name: str, ids_name: str, args: list[str], new: int, engine: str = "A", kind: str = "performance") -> dict:
    prompt = prompt_tokens(ids_name)
    run = f"{gs.RUN}/{eid}"
    argv = ["${FOXFIRE_PY}", HARNESS, "run", "--step", name, "--smi-interval", "0.5", "--mkdir", f"{gs.RUN}/home", "--mkdir", f"{gs.RUN}/tmp",
            "--mkdir", run, "--stdout-file", f"{run}/{name}.stdout", "--stderr-file", f"{run}/{name}.stderr"]
    for e in gcr.EXPECT:
        argv += ["--expect", e]
    argv += ["--", binvar(engine), "--model", "${FOXFIRE_PACK}", "--tokens-file", f"{IDS}/{ids_name}.txt"] + args
    return {"id": name, "argv": argv, "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True, "timeout_s": plain_worst(prompt, new),
            "outputs": [f"{run}/{name}.stdout", f"{run}/{name}.stderr", f"{run}/{name}.stdout.gpu.jsonl"],
            "_expected_s": plain_expected(prompt, new), "_kind": kind, "_engine": engine, "_ids": ids_name}
def version(engine: str) -> dict:
    return {"id": f"version_{engine}", "argv": [binvar(engine), "--version"], "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True, "timeout_s": VERSION_S,
            "_expected_s": 1.0, "_kind": "version", "_engine": engine}
def splice_profiler(st: dict, prof: list[str], engine: str, dashdash: bool) -> None:
    a = st["argv"]
    i = a.index(binvar(engine))
    st["argv"] = a[:i] + prof + (["--"] if dashdash else []) + a[i:]
def nsys_step(eid: str, name: str, ids_name: str, args: list[str], new: int, engine: str = "A", kind: str = "dispatch", duration: int = 150) -> dict:
    st = ostep(eid, name, ids_name, args, new, engine, kind)
    out = f"{gs.RUN}/{eid}/{name}"
    splice_profiler(st, ["${FOXFIRE_NSYS_BIN}", "profile", "--trace=cuda,nvtx,osrt", "--cuda-graph-trace=node", "--sample=none", "--cpuctxsw=none",
                         f"--duration={duration}", "--force-overwrite=true", "--export=sqlite", "-o", out], engine, True)
    st["outputs"] += [f"{out}.nsys-rep", f"{out}.sqlite"]
    st["timeout_s"] = ceil10(3 * st["timeout_s"] + 30)
    st["_expected_s"] = round(3 * st["_expected_s"] + 30, 1)
    return st
def ncu_step(eid: str, name: str, ids_name: str, args: list[str], new: int, regex: str, skip: int, count: int, full: bool, kind: str = "performance") -> dict:
    """Nsight Compute under kernel replay. Decisions recorded in the argv: --clock-control none (no change of GPU clocks or driver state),
    --cache-control all (caches flushed between replay passes: cold-cache bytes, representative of decode where every layer reads different weights)."""
    st = ostep(eid, name, ids_name, args, new, "A", kind)
    out = f"{gs.RUN}/{eid}/{name}"
    prof = ["${FOXFIRE_NCU_BIN}", "--replay-mode", "kernel", "--clock-control", "none", "--cache-control", "all", "--kernel-name", f"regex:{regex}",
            "--kernel-name-base", "function", "--launch-skip", str(skip), "--launch-count", str(count), "--target-processes", "all", "--force-overwrite",
            "-o", out] + (ncu_metrics.ncu_args() if full else ["--metrics", "gpu__time_duration.sum"])
    splice_profiler(st, prof, "A", False)
    st["outputs"].append(f"{out}.ncu-rep")
    st["timeout_s"] = ceil10(st["timeout_s"] + NCU_LAUNCH_WORST_S * count + NCU_FIXED_WORST_S)
    st["_expected_s"] = round(st["_expected_s"] + NCU_LAUNCH_EXP_S * count + NCU_FIXED_EXP_S, 1)
    st["_launches"] = count
    return st
def serve_cell(eid: str, label: str, spec_n: int, kind: str) -> dict:
    st = gcs._server_step(label, spec_n, 18190, "tokenize,completion", 8192, 64, eid, draft_log=True)
    st["timeout_s"] = 100                                  # bound: server load (45 s worst) + one 64-token completion + stop; an assumption until measured
    st.update({"_expected_s": 30.0, "_kind": kind, "_engine": "A"})
    return st
def spec(eid: str, desc: str, steps: list[dict], acceptance: list[str], engines: tuple[str, ...] = ("A",), nsys: bool = False, ncu: bool = False,
         serve: bool = False) -> dict:
    ids = sorted({f"{IDS}/{c['_ids']}.txt" for c in steps if "_ids" in c})
    code = [HARNESS, "tools/wildfire/spec_counters.py", "tools/quantize/kv_alloc.py", "tools/wildfire/ab_compare.py", "tools/wildfire/spectre_reconcile.py"]
    inputs = [{"kind": "file", "path": p} for p in ids + code]
    for k in engines:
        if k != "A":
            inputs += [{"kind": "tree", "path": "${FOXFIRE_ENGINE_ROOT" + ENGINES_O[k][0] + "}"}, {"kind": "file", "path": "${FOXFIRE_CLOSURE_MANIFEST" + ENGINES_O[k][0] + "}"}]
    s = gs.base(eid, desc, round(sum(c["timeout_s"] for c in steps) / 3600, 2), steps, inputs, acceptance, serve=serve)
    extra = [v for k in engines if k != "A" for v in engine_vars(k)]
    if nsys:
        extra += ["FOXFIRE_NSYS_BIN", "FOXFIRE_NSYS_ROOT"]
        s["inputs"].append({"kind": "tree", "path": "${FOXFIRE_NSYS_ROOT}"})
    if ncu:
        extra += ["FOXFIRE_NCU_BIN", "FOXFIRE_NCU_ROOT"]
        s["inputs"].append({"kind": "tree", "path": "${FOXFIRE_NCU_ROOT}"})
    s["variables"] = list(s["variables"]) + extra
    s["authorization_step"] = f"gpu:{eid}"
    return gcs.finalize(s)
ABBA = (("A1", "A"), ("B1", "B"), ("B2", "B"), ("A2", "A"))
# ---------------------------------------------------------------- plans
def plan_o01() -> tuple[dict, list[dict]]:
    eid = CORE[0]
    steps = [version("A"), version("B")]
    for tag, ids_name, chunk, new, kind in (("dec8K", "coding_8K", 256, 128, "performance"), ("pf32K", "coding_32K", 4096, 64, "performance")):
        n = prompt_tokens(ids_name)
        for label, arm in ABBA:
            steps.append(ostep(eid, f"{tag}_{label}", ids_name, eargs(context_for(n, new), chunk=chunk, new=new, extra=["--stats"]), new, arm, kind))
    s = spec(eid, "CUDA 13.3 (A, control 2a4a5a79) versus CUDA 13.5 (B, 86a4db34) toolchain ABBA with identical pack, prompt ids, KV format (fp16), chunk, "
             "--spec 2 flags, greedy sampling, context, generation length and measurement boundaries (baseline_harness: clocks, power, temperature, RSS). "
             "dec8K: 8K coding prompt at chunk 256, 128 new tokens (FIRST LIGHT flags). pf32K: 32K coding prompt at chunk 4096 (native FP4 prefill), 64 new tokens, "
             "which also gives the 32K decode rate. Fresh process per arm. A toolchain A/B: nvcc, cuBLAS, CCCL, nvrtc and cudart all differ",
             steps, ["every step exits 0 and the closure manifest of B records bin SHA-256 86a4db34...",
                     "within each workload the generated ids of A1, B1, B2 and A2 are identical (tools/wildfire/ab_compare.py evaluate, run once per workload); a difference is a finding",
                     "decode tok/s, prefill tok/s and time to first token per arm with the ABBA means; GPU clocks, power and temperature per run from the harness; the 13.3 arm is the control",
                     "runtime kernel dispatch is read from the O-05 nsys pair, never from these cells; 13.5 is retained only if both performance and correctness pass"],
             engines=("A", "B"))
    return s, ["correctness", "performance"]
def plan_o02() -> tuple[dict, list[str]]:
    eid = CORE[1]
    cells = {c["id"]: c for c in sm.cells()}
    steps = [version("A")]
    for cid in ("sp-g-default", "sp-g-lookup-off"):
        c = cells[cid]
        steps.append(ostep(eid, cid, "coding_8K", c["args"], c["max_new"], "A", "performance"))
    steps += [serve_cell(eid, "sp-s-off", 0, "control"), serve_cell(eid, "sp-s-on", 2, "performance")]
    s = spec(eid, "SPECTRE controls: the true no-speculation reference (server --spec 0, drafter not loaded) against the same server with --spec 2 and --draft-log "
             "counters, plus generate-mode MTP with prompt lookup (the Campaign R configuration, width cap 4) and MTP alone (--suffix-draft 0) on the 8K coding prompt, "
             "256 fixed new tokens. The remaining cells of results/wildfire/overdrive/spectre-control-matrix.json (depths 3, 4, 6, 8 and --mtp-max-t 1) are not scheduled",
             steps, ["every step exits 0",
                     "committed tokens per GPU millisecond is computed from unprofiled rounds by tools/wildfire/spectre_reconcile.py, not from acceptance alone",
                     "sp-g-default reconciles: delivered = rounds + accepted - undelivered tokens of the truncated last window",
                     "sp-s-off has no speculation windows; sp-s-on's /metrics and --draft-log are reconciled by tools/wildfire/spec_counters.py (violations listed)",
                     "serve and generate numbers are never mixed in one comparison"], serve=True)
    return s, ["control", "performance"]
HC_REGEX = "hc8_(down|up|norm)_kernel"
DECODE_REGEX = "native_gu_multi_kernel|native_down_multi_kernel|dense_tc_tile_kernel|native_small_q80_kernel|gdn_commit_layers_dyn_kernel"
def plan_o03() -> tuple[dict, list[str]]:
    eid = CORE[2]
    steps = [version("A"),
             ncu_step(eid, "ncu_probe", "coding_1K", eargs(8192, new=2), 2, HC_REGEX, 0, 1, False, "probe"),
             ncu_step(eid, "ncu_hc8", "coding_8K", eargs(8192, new=64), 64, HC_REGEX, 300, 24, True)]
    s = spec(eid, "Nsight Compute on the decode hyper-connection kernels hc8_down, hc8_up and hc8_norm (control engine, --spec 2, 8K coding prompt, 64 new tokens): "
             "a fail-fast probe (one launch, one metric) first, then 24 launches (8 reads) after the first 300 matching launches, kernel replay, "
             "--clock-control none, --cache-control all. Needs root: the unit would run as root, requested of the owner and not yet approved (FL_USER=root; no profiling permission or driver change)",
             steps, ["ncu_probe exits 0; otherwise the plan ends there (permission failure, ERR_NVGPUCTRPERM) and the reason is recorded",
                     "ncu_hc8 leaves a .ncu-rep whose requested metrics are classified present / not_collected / not_applicable per kernel (tools/wildfire/nsight/report.py ncu)",
                     "the first 64 generated ids of ncu_hc8 equal the first 64 ids of Campaign R cr-03 base_8K_a (profiling did not mutate recurrent state); a difference stops all state-sensitive conclusions",
                     "measured seconds per profiled launch replace the unmeasured model for the next window; ncu durations are instrumented, never production timings"],
             ncu=True)
    return s, ["probe", "performance"]
def plan_o04() -> tuple[dict, list[str]]:
    eid = CORE[3]
    steps = [version("A"), ncu_step(eid, "ncu_decode", "coding_8K", eargs(8192, new=64), 64, DECODE_REGEX, 200, 30, True)]
    s = spec(eid, "Nsight Compute on the next decode kernels of the Campaign R ranking: routed experts (native_gu_multi, native_down_multi), GDN projections (dense_tc_tile) and "
             "commit (gdn_commit_layers_dyn), output head (native_small_q80): 30 launches after the first 200 matching launches, same options as O-03. The launch window does not "
             "guarantee that every kernel appears; kernels that do not are reported not_collected",
             steps, ["ncu_decode exits 0 and leaves a .ncu-rep", "the first 64 generated ids equal Campaign R cr-03 base_8K_a",
                     "kernels of the regex that are absent from the 30 launches are reported not_collected, never inferred"], ncu=True)
    return s, ["performance"]
def plan_o05() -> tuple[dict, list[str]]:
    eid = "o-05-kv-alloc-and-dispatch"
    kv = lambda fmt, cap: ostep(eid, f"kv_{fmt}_{cap}", "coding_1K", eargs(cap, kv=fmt, new=1), 1, "A", "allocation")
    steps = [version("A"), version("B"), kv("nvfp4", 8192), kv("nvfp4", 32768), kv("fp16", 32768),
             nsys_step(eid, "nsys_dec8K_A", "coding_8K", eargs(8192, new=64), 64, "A"), nsys_step(eid, "nsys_dec8K_B", "coding_8K", eargs(8192, new=64), 64, "B")]
    s = spec(eid, "NVFP4 allocation points (--max-context 8192 and 32768 with --kv nvfp4, fp16 at 32768 as the reference; 65536 is the last step of O-08) read by "
             "tools/wildfire/kv_measure.py, and the runtime kernel-dispatch pair for the CUDA 13.3 / 13.5 A/B (nsys, 8K decode, 64 new)",
             steps, ["every step exits 0", "kv_measure.py fits are labelled measured only for >= 2 capacities of one format; the indexer/main split stays unmeasured",
                     "kernel names of nsys_dec8K_A and nsys_dec8K_B are compared by tools/wildfire/nsight; a dispatch difference is reported, never assumed"],
             engines=("A", "B"), nsys=True)
    return s, ["allocation", "dispatch"]
def plan_o07() -> tuple[dict, list[str]]:
    eid = "o-07-candidate-smoke"
    steps = [version("A"), version("GW"), version("UP"),
             ostep(eid, "corr_ctrl_8K_c256", "coding_8K", eargs(8192, new=128), 128, "A", "correctness"),
             ostep(eid, "corr_up_8K_c256", "coding_8K", eargs(8192, new=128), 128, "UP", "correctness"),
             ostep(eid, "corr_ctrl_8K_c1024", "coding_8K", eargs(8192, chunk=1024, new=32, extra=["--stats"]), 32, "A", "correctness"),
             ostep(eid, "corr_gw_8K_c1024", "coding_8K", eargs(8192, chunk=1024, new=32, extra=["--stats"]), 32, "GW", "correctness"),
             nsys_step(eid, "nsys_up_dec8K", "coding_8K", eargs(8192, new=32), 32, "UP", "dispatch"),
             nsys_step(eid, "nsys_gw_pf16K_c1024", "coding_16K", eargs(16384, chunk=1024, new=1), 1, "GW", "dispatch")]
    s = spec(eid, "Candidate smoke, one candidate per cell and each against a same-window control, nothing combined with CUDA 13.5: ghostwire (patch 0005: prefill D2H copy only "
             "when a CPU expert reads it) and the upstream assimilation engine (bd262913, fused a3b hyper-connection read, MTP default). Correctness cells (token equality with the "
             "control) run before the dispatch traces. No concurrency cell is frozen (see results/wildfire/upstream/gate-cells.json: not reached). DFlash2 is not scheduled",
             steps, ["every step exits 0", "generated ids of corr_up_8K_c256 equal corr_ctrl_8K_c256, and corr_gw_8K_c1024 equals corr_ctrl_8K_c1024, or the first divergence is reported",
                     "nsys_gw_pf16K_c1024: tools/wildfire/ghostwire_d2h.py counts D2H copies (control cr-05 trace: 4.834 GiB); a nonzero count is a finding",
                     "nsys_up_dec8K: kernel names show whether hc_fused_a3b replaces hc8_* in verify graphs (a dispatch fact, not a performance claim)"],
             engines=("A", "GW", "UP"), nsys=True)
    return s, ["correctness", "dispatch"]
def plan_o08() -> tuple[dict, list[str]]:
    eid = "o-08-prefill-qualification"
    steps = [version("A")]
    for w, c in (("reasoning", 256), ("reasoning", 1024), ("reasoning", 4096), ("tool_call", 256), ("tool_call", 4096)):
        ids_name = f"{w}_8K"
        steps.append(ostep(eid, f"pq_{w}_8K_c{c}", ids_name, eargs(8192, chunk=c, new=32, extra=["--stats"]), 32, "A", "performance"))
    steps.append(ostep(eid, "kv_nvfp4_65536", "coding_1K", eargs(65536, kv="nvfp4", new=1), 1, "A", "allocation"))
    s = spec(eid, "Prefill qualification subset on held-out prompts (reasoning and tool_call at 8K; chunks 256, 1024, 4096) with the chunk-256 cell of each prompt as the reference, "
             "then the 64K NVFP4 allocation point as the LAST step of the LAST plan (an allocation failure ends the window by design). Cells: results/wildfire/overdrive/prefill-matrix.json",
             steps, ["every step exits 0", "generated ids per chunk are compared with the c256 cell of the same prompt (first divergence position)",
                     "kv_nvfp4_65536 is read by kv_measure.py; if it refuses to allocate, nothing is scheduled after it"])
    return s, ["performance", "allocation"]
PLANS = [plan_o01, plan_o02, plan_o03, plan_o04, plan_o05, plan_o07, plan_o08]
OMITTED = [{"id": "O-06", "reason": "FP4 expert end-to-end benchmark is not built: docs/TENSORFIRE_E2E_PLAN.md is a design only; no frozen plan exists"},
           {"id": "O-07/dflash2", "reason": "DFlash2 needs a new pack artifact on a copy (docs/UPSTREAM_ASSIMILATION.md section 5.1); not built, not scheduled"},
           {"id": "O-07/concurrency", "reason": "upstream concurrency, cache-reuse and slot-reuse cells (results/wildfire/upstream/gate-cells.json) have no serve harness here; not frozen"},
           {"id": "O-01/64K", "reason": "no 64K coding prompt is generated and the 64K allocation is unmeasured; the longer prefill is limited to 32K at chunk 4096"}]
# ---------------------------------------------------------------- manifest
def strip_private(s: dict) -> tuple[dict, list[float], list[dict]]:
    exp, cells = [], []
    for c in s["commands"]:
        exp.append(c.pop("_expected_s"))
        cells.append({"step": c["id"], "kind": c.pop("_kind"), "engine": c.pop("_engine"), **({"launches": c.pop("_launches")} if "_launches" in c else {})})
        c.pop("_ids", None)
    return s, exp, cells
def admission_total_s(estimate_s: int, ports: list[int]) -> float:
    """The controller's plan_budget total (campaign.Controller.plan_budget) with its default poll and query timeouts."""
    monitor = 2 * 1.0 + cp.GPU_QUERY_TIMEOUT_S + cp.SPAWN_SLACK_S + cp.PORT_TIMEOUT_S * len(ports)
    return estimate_s + cp.EXEC_ALLOWANCE_S + part.KILL_GRACE_S + part.GPU_FREE_BUDGET_S + monitor
def precompute(spec_: dict, run_root: str) -> str:
    saved_vars = dict(gcs.HOST_VARS)
    gcs.HOST_VARS.update(EXTRA_HOST_VARS)
    try:
        return gcs.precompute(spec_, "control", run_root)
    finally:
        gcs.HOST_VARS.clear()
        gcs.HOST_VARS.update(saved_vars)
def make(out_dir: pathlib.Path = OUT_DIR) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.yaml"):
        old.unlink()
    plans = []
    for order, builder in enumerate(PLANS, 1):
        s, order_kinds = builder()
        s, exp, cells = strip_private(s)
        path = out_dir / f"{s['id']}.yaml"
        path.write_text(f"# OVERDRIVE Campaign O plan {s['id']}. Prepared only: needs its own scoped authorization for its exact host plan hash.\n"
                        "# Generated by tools/wildfire/gen_campaign_o.py. Do not edit.\n" + yaml.safe_dump(s, sort_keys=False, width=200))
        reloaded = yaml.safe_load(path.read_text())
        ports = gcs.ports_of(reloaded)
        est = part.plan_estimate_s([c["timeout_s"] for c in s["commands"]], FREEZE_S, RELEASE_S)
        engines = sorted({c["engine"] for c in cells} - {"A"})
        plans.append({"order": order, "priority": "core" if s["id"] in CORE else "deferrable", "experiment_id": s["id"], "authorization_step": s["authorization_step"],
                      "engine_role": "control", "spec_path": f"recipes/foxfire/wildfire/campaign-o/{s['id']}.yaml", "spec_sha256": cp.spec_canonical_sha256(reloaded),
                      "plan_sha256_precomputed": precompute(reloaded, RUN_ROOT), "plan_sha256": None, "window": 1, "run_root": RUN_ROOT,
                      "run_dir": f"{RUN_ROOT}/executor-{s['id']}", "estimate_s": est, "admission_total_s": admission_total_s(est, ports),
                      "expected_s": round(sum(exp) + gcr.MEASURED["freeze_s_approx"] + 5, 1), "steps": [c["id"] for c in s["commands"]],
                      "step_timeouts_s": {c["id"]: c["timeout_s"] for c in s["commands"]}, "cells": cells, "cell_kind_order": order_kinds, "memory": dict(gcs.MEMORY),
                      "ports": ports, "required_evidence": cp.required_evidence(reloaded),
                      "staging_prerequisites": [f"stage the {ENGINES_O[k][3]} engine closure and write results/wildfire/closure/{CLOSURES[k]}" for k in engines if k in CLOSURES]
                      + (["stage nsight_compute (pins/nsight.lock) for FOXFIRE_NCU_BIN; run as root (FL_USER=root)"] if "FOXFIRE_NCU_BIN" in s["variables"] else []),
                      "split_from": None, "engine": {"role": "control", **{k: gcs.ENGINES["control"][k] for k in ("flake_output", "out", "built")}}, "also_uses_engines": engines})
    b = part.Budgets()
    core = [p for p in plans if p["experiment_id"] in CORE]
    core_admission = sum(p["admission_total_s"] for p in core) + b.restore_s + b.kill_grace_s + START_MARGIN_S
    window = {"index": 1, "plans": [p["experiment_id"] for p in plans], "plan_s": sum(p["estimate_s"] for p in plans), "overhead_s": b.overhead_s, "total_s": CAP_S, "cap_s": CAP_S,
              "exceeds_cap": False, "required_cap_s": None, "exceeds_max_window": False, "max_outage_s": CAP_S, "run_root": RUN_ROOT,
              "semantics": "total_s is the absolute outage cap; plans whose full admission budget no longer fits are not started (deferred, authorization unconsumed)",
              "core_plans": [p["experiment_id"] for p in core], "core_worst_case_admission_s": round(core_admission, 1), "core_slack_s": round(CAP_S - core_admission, 1),
              "expected_s": round(sum(p["expected_s"] for p in plans) + 15, 1)}
    return {"schema": 1, "campaign_id": CAMPAIGN_ID, "base_commit": "174cb7e", "precomputed": True, "host_frozen": False, "host": gcr.HOST, "measured_basis": gcr.MEASURED,
            "cap": {"default_s": CAP_S, "used_s": CAP_S, "owner_may_change": True, "basis": "OVERDRIVE plan: Campaign O maximum outage 2,700 s"},
            "budgets": {"stop_s": b.stop_s, "gpu_free_s": b.gpu_free_s, "kill_grace_s": b.kill_grace_s, "restore_s": b.restore_s, "overhead_s": b.overhead_s,
                        "freeze_s": FREEZE_S, "plan_release_s": RELEASE_S, "max_window_s": part.MAX_WINDOW_S, "exec_allowance_s": cp.EXEC_ALLOWANCE_S,
                        "estimate": f"step worst case {LOAD_WORST} s + prompt/1000 tok/s + new/50 tok/s (nsys: 3x + 30 s; ncu: + {NCU_LAUNCH_WORST_S} s per launch + {NCU_FIXED_WORST_S} s, UNMEASURED); plan = steps + freeze + release",
                        "expected": f"{LOAD_EXP} s + prompt/3000 + new/200 per step (nsys 3x + 30 s; ncu + {NCU_LAUNCH_EXP_S} s per launch + {NCU_FIXED_EXP_S} s), + 27 s freeze + 5 s release per plan"},
            "identity": {"pack_sha256": PACK_SHA, "engines": {k: {"variable_suffix": v[0], "out": v[1], "bin_sha256": v[2], "what": v[3]} for k, v in ENGINES_O.items()}},
            "precomputed_assumptions": gcs.PRECOMPUTED_ASSUMPTIONS[:1] + ["closure manifests of the ghostwire, upstream and 13.5 engines and the nsight_compute root are staged later"],
            "host_python": gcs.HOST_PYTHON, "host_vars": {k: v for k, v in sorted(HOST_VARS_O.items())}, "plans": plans, "windows": [window], "templates": [], "omitted": OMITTED,
            "conditional": {"o-08-prefill-qualification": "last plan; its last step is the 64K allocation point and an allocation failure ends the window",
                            "o-03-ncu-hc8": "ncu_probe fails fast when the unit cannot read GPU counters; later steps of that plan do not run"}}
# ---------------------------------------------------------------- stage scripts
def sha(path: str) -> str:
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
SMI = "/nix/store/iwdk4445cxvbvdjpdj8chlvqf7pb7r5q-nvidia-x11-620.85.02-bin/bin/nvidia-smi"
SMI_SHA = "256b75084376da03b7b215cb945a034d70cbe614659ad3b9d36c795de80ab227"
COMMON = """MANIFEST_SHA=@HOST_MANIFEST_SHA@
ARCHIVE_SHA=@ARCHIVE_SHA@
TREE_SHA=@TREE_SHA@
CONTROLLER_SHA={controller}
WRAPPER_SHA={wrapper}
SMI={smi}
SMI_SHA={smi_sha}
PACK_SHA_PREFIX=6dd4272a
ENG_A={a}; ENG_A_SHA={a_sha}        # control, CUDA 13.3 (2a4a5a79)
ENG_B={b}; ENG_B_SHA={b_sha}        # CUDA 13.5 (86a4db34)
ENG_GW={gw}; ENG_GW_SHA={gw_sha}    # ghostwire candidate
ENG_UP={up}; ENG_UP_SHA={up_sha}    # upstream assimilation candidate
fail() {{ echo "co: $*; $ON_FAIL"; exit 1; }}
h() {{ sha256sum "$1" | cut -c1-64; }}
case "$MANIFEST_SHA$ARCHIVE_SHA$TREE_SHA" in *@*) fail "stage script identities are not bound (replace the three @...@ placeholders after the host freeze; docs/OVERDRIVE_CAMPAIGN_O_REQUEST.md)";; esac
[ "$(h $M)" = $MANIFEST_SHA ] || fail "host manifest changed"
[ "$(cat $R/.foxfire-archive-sha256)" = $ARCHIVE_SHA ] || fail "repository is not archive $ARCHIVE_SHA"
[ "$(cd $R && find . -type f ! -path ./docs/QUANTIZATION_EXECUTION_LEDGER.md ! -name .foxfire-archive-sha256 -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)" = $TREE_SHA ] || fail "repository tree differs from archive $ARCHIVE_SHA"
[ "$(h $R/tools/wildfire/campaign.py)" = $CONTROLLER_SHA ] || fail "controller changed"
[ "$(h $R/tools/deploy/qwen4-campaign.sh)" = $WRAPPER_SHA ] || fail "campaign wrapper changed"
for e in A B GW UP; do eval "p=\\$ENG_$e; s=\\$ENG_${{e}}_SHA"; [ "$(h $p/bin/basalt)" = "$s" ] || fail "engine $e binary is not $s"; done
for g in current booted; do [ "$(readlink -f /run/$g-system/sw/bin/nvidia-smi)" = $SMI ] || fail "$g-system nvidia-smi is not $SMI"; done
[ "$(h $SMI)" = $SMI_SHA ] || fail "nvidia-smi binary changed"
grep -q " 620.85.02 " /proc/driver/nvidia/version || fail "loaded driver is not 620.85.02"
ID="manifest=$MANIFEST_SHA archive=$ARCHIVE_SHA controller=$CONTROLLER_SHA pack=$PACK_SHA_PREFIX engines=2a4a5a79/86a4db34/717facad/91d60ed1"
"""
def stage_scripts() -> dict[str, str]:
    eng = {}
    for k, key in (("a", "A"), ("b", "B"), ("gw", "GW"), ("up", "UP")):
        eng[k], eng[f"{k}_sha"] = ENGINES_O[key][1], ENGINES_O[key][2]
    common = COMMON.format(controller=sha("tools/wildfire/campaign.py"), wrapper=sha("tools/deploy/qwen4-campaign.sh"), smi=SMI, smi_sha=SMI_SHA, **eng)
    auth = ("#!/usr/bin/env bash\n# OVERDRIVE Campaign O: records one single-use authorization per frozen plan, each scoped to (gpu:<id>, <id>, host plan_sha256) from the host manifest.\n"
            "# Refuses unless the manifest, repository archive and tree, controller, wrapper, the four engine binaries and nvidia-smi are the identities below (the three @...@\n"
            "# values are bound after the host freeze). The note of every record carries manifest, archive, controller, pack and engines. Touches nothing but the ledger.\n"
            "set -euo pipefail\nname=${1:?usage: co-authorize.sh \"<owner name>\" \"<note>\"}; note=${2:?note}\nON_FAIL=\"nothing recorded\"\n"
            "M=/var/lib/foxfire/stage/co-host-frozen-plans.json\nR=/var/lib/foxfire/repo\n" + common +
            "cd $R\nexec runuser -u vllm -- env -i PATH=/run/current-system/sw/bin PYTHONDONTWRITEBYTECODE=1 " + gcs.HOST_VARS["FOXFIRE_PY"] + " -c '\n"
            "import json, sys; sys.path.insert(0, \"tools\"); import foxfire_env; from foxfire_quantize import ledger\nm = json.load(open(sys.argv[3]))\n"
            "for p in m[\"plans\"]:\n    e = ledger.record_authorization(p[\"authorization_step\"], sys.argv[1], note=sys.argv[2], experiment_id=p[\"experiment_id\"], plan_sha256=p[\"plan_sha256\"])\n"
            "    print(\"recorded\", e[\"auth_id\"], p[\"experiment_id\"], e[\"plan_sha256\"])' \"$name\" \"$note; $ID\" \"$M\"\n")
    need = " ".join(sorted({v for v in EXTRA_HOST_VARS if v.endswith(("BIN_GW", "BIN_UP", "NCU_BIN"))} | {"FOXFIRE_ENGINE_BIN_135"}))
    win = ("#!/usr/bin/env bash\n# OVERDRIVE Campaign O, part C: ONE maintenance window, absolute deadline T0 + 2,700 s. Stops inkling2-rtx once, runs the frozen plans in manifest order\n"
           "# through the controller (full-budget admission, 210 s restoration reserve), restores and verifies production on any end. Refuses before anything is stopped unless\n"
           "# every identity below matches. FL_USER=root is requested of the owner (not yet approved) for Nsight Compute (RmProfilingAdminOnly=1): it changes the execution identity of the transient\n"
           "# unit only (FL_SANDBOX stays 1); no profiling permission, driver or NixOS setting changes. tools/deploy/qwen4-window.sh is not edited.\n"
           "set -euo pipefail\nON_FAIL=\"nothing was changed\"\nM=/var/lib/foxfire/stage/co-host-frozen-plans.json\nR=/var/lib/foxfire/repo\n" + common +
           f"for v in {need}; do grep -q \"^$v=\" /var/lib/foxfire/stage/campaign.env || fail \"campaign.env lacks $v\"; done\n"
           "export WINDOW_SH=/nix/store/wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window/bin/qwen4-window\n"
           "export CAMPAIGN_ENV_FILE=/var/lib/foxfire/stage/campaign.env REPO_ROOT=$R\n"
           "export FOXFIRE_PY=" + gcs.HOST_VARS["FOXFIRE_PY"] + " PYTHONDONTWRITEBYTECODE=1\n"
           "export FL_USER=root FL_SANDBOX=1\ncd $R\nexec bash tools/deploy/qwen4-campaign.sh run \"$M\" 1 " + str(CAP_S) + "\n")
    return {"co-authorize.sh": auth, "co-window.sh": win}
def main() -> int:
    m = make()
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    for name, text in stage_scripts().items():
        (STAGE_DIR / name).write_text(text)
    w = m["windows"][0]
    print(f"wrote {MANIFEST.relative_to(ROOT)}: {len(m['plans'])} plans, core worst-case admission {w['core_worst_case_admission_s']} s of {CAP_S} s (slack {w['core_slack_s']} s), expected {w['expected_s']} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""FOXFIRE Campaign H cells (data only; nothing here starts an engine or a server). Writes results/wildfire/gridlock-h/cells.json.
Campaign H is the next campaign after Campaign G (docs/FOXFIRE_STAGE_E_RESULTS.md). Every cell runs engine UPGL (series.upstream-gridlock: UPDF + scheduler events, DFlash 2 reasons,
expert counters, dump status; every variable unset dispatches as UPDF, so the off control is the same binary). Plans:
  H-01  instrumentation validation: task_eval on a fixed greedy task set, MTP 2, three arms on three fresh servers: off (variables unset), host-on (iter,rows,graph,state,prefill,sync,kpath
        and the DFlash 2 reasons log) and expert-on (category expert, perturbing). `sched_events.py control` decides after the window (token ids, proposal content, width histogram, 0.97 floor).
  H-02  corrected DFlash 2 loader and proposal gate: BF16 R0D, prompt lookup off, no forced proposal, four sequential coding tasks; needs >= 3 natural windows with verifier consumption.
  H-03  corrected first-draft capture: no --no-capture/--no-pool, explicit --expert-cache 10240 (docs/FOXFIRE_G02_VRAM_BUDGET.md), smallest valid context 4096, residency lines required, dump on.
  H-04  concurrency s0 at 1, 2, 4 (pattern conc: sequence i sends the same prompt and 512-token budget at every level), fp16 KV, off / host-on / expert-on arms and the bounded Nsight pair at level 2.
  H-05  concurrency MTP 2 at 1, 2, 4, the same three arms.
  H-06  corrected 8K MTP 2 (fp16 KV, as Campaign G) plus the precision-matched pair 8K nvfp4 KV (s0 and MTP 2); the 8K and 128K s0 evidence is recovered offline (Stage A), not rerun.
  H-07  corrected 128K MTP 2 (nvfp4 KV).
  H-08  level 6 confirmation (s0 and MTP 2, host-on arm).
Why 8K-prompt concurrency cells were rejected: an 8K prompt prefills in 2.5 s at 3,021 tok/s (the Campaign G server line), while 512 tokens decode in about 1.7 s, so the first sequence of a four-session
burst finishes before the last one has its first token and the decode-active intervals cannot overlap. The conc pattern uses the short decode prompts: per-sequence context, token budget, precision
and residency are identical at every level, and agent_load's own `overlap` field (saturation window over union of active intervals) is the overlap evidence (gate decode-overlap, minimum 0.80)."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_campaign_f as gcf  # noqa: E402
import gen_dflash2_cells_g as gdg  # noqa: E402
import gen_f_cells as gf  # noqa: E402
import gen_gridlock_cells as ggc  # noqa: E402
import gen_server_cells as gsc  # noqa: E402
import profiling_plan as pp  # noqa: E402
OUT = ROOT / "results" / "wildfire" / "gridlock-h" / "cells.json"
UPGL_IDENTITY = ROOT / "results" / "wildfire" / "gridlock" / "engine-upgl-identity.json"
WL2 = ggc.WL2
RUNROOT, PORT = gf.RUNROOT, gf.PORT
EXPERT_CACHE = 10240                    # docs/FOXFIRE_G02_VRAM_BUDGET.md: the profile's full size, equal to what `auto` resolved to
H03_CONTEXT = 4096                      # smallest valid context for the natural-workload prompts (same document)
CONC_LEVELS, CONC_REPEATS, CONC_CTX, CONC_KV, MAX_RUNNING, SEED = [1, 2, 4], 3, 8192, "fp16", 6, 20260101
LO_LEVEL, LO_REPEATS, LO_DELAY_S, LO_DURATION_S = 2, 8, 80, 20     # bounded nsys interval at level 2: server load 65 s, decode bursts from about 70 s
OVERLAP_MIN = 0.80
HOST_CATEGORIES = "iter,rows,graph,state,prefill,sync,kpath"
NATURAL_TASKS = ["co-fizz", "co-merge", "co-roman", "co-wordfreq"]     # co-fizz first: its 84 prompt tokens bind the provenance stamp (gen_dflash2_cells_g.CO_FIZZ_PROMPT_TOKENS)
# ---------------------------------------------------------------- UPGL engine registration (additive: no existing key or value changes)
def register_upgl() -> dict:
    ident = json.loads(UPGL_IDENTITY.read_text())
    gcf.SUFFIX.setdefault("UPGL", "_UPGL")
    gsc.SUFFIX.setdefault("UPGL", "_UPGL")
    gcf.CLOSURE.setdefault("UPGL", ident["closure_manifest"])
    gcf.LABEL.setdefault("UPGL", "UPDF + patches 0015-0018 (scheduler events, DFlash 2 reasons and batch-round proposal log, expert counters, dump status; env-gated, unset = UPDF)")
    gcf.IDENT["engines"].setdefault("UPGL", {"store_path": ident["store_path"], "bin_sha256": ident["bin_sha256"], "closure_manifest": ident["closure_manifest"],
                                              "closure_manifest_sha256": ident["closure_manifest_sha256"], "series": ident["series"]})
    return ident
IDENT_UPGL = register_upgl()
def host_vars_h() -> dict[str, str]:
    """Campaign F's host variables plus the UPGL engine's three (the base dict is not modified)."""
    out = dict(gcf.HOST_VARS_F)
    s, o = "_UPGL", IDENT_UPGL["store_path"]
    out.update({f"FOXFIRE_ENGINE_BIN{s}": o + "/bin/basalt", f"FOXFIRE_ENGINE_ROOT{s}": o, f"FOXFIRE_CLOSURE_MANIFEST{s}": f"{gcf.gcs.HOST_REPO}/{IDENT_UPGL['closure_manifest']}"})
    return out
# ---------------------------------------------------------------- environment of an arm
def arm_env(cid: str, variant: str) -> dict:
    ev = f"{RUNROOT}/{cid}/sched.jsonl"
    if variant == "off":
        return {}
    if variant == "host":
        return {"BASALT_QWEN4_SCHED_EVENTS": ev, "BASALT_QWEN4_SCHED_CATEGORIES": HOST_CATEGORIES, "BASALT_QWEN4_DFLASH2_REASONS": f"{RUNROOT}/{cid}/reasons.jsonl"}
    if variant == "expert":
        return {"BASALT_QWEN4_SCHED_EVENTS": ev, "BASALT_QWEN4_SCHED_CATEGORIES": "expert"}
    raise ValueError(variant)
def arm_label(variant: str) -> dict:
    return {"off": {"instrumentation": "off", "note": "BASALT_QWEN4_SCHED_* unset: the UPDF dispatch, the strict off control"},
            "host": {"instrumentation": "host-side categories " + HOST_CATEGORIES, "note": "no device work added; throughput must stay within 3 % of off"},
            "expert": {"instrumentation": "expert counters (patch 0017)", "perturbing": True, "note": "adds one counting kernel per MoE layer to every captured graph: labelled perturbing, token ids only, never a throughput claim"}}[variant]
def to_upgl(c: dict) -> dict:
    """A Campaign G/F cell built for engine UP, rewritten for UPGL (binary variable and engine key only)."""
    text = json.dumps(c).replace("${FOXFIRE_ENGINE_BIN_UP}", "${FOXFIRE_ENGINE_BIN_UPGL}")
    c = json.loads(text)
    c["engine_key"] = "UPGL"
    return c
def server_h(arm: str, ctx: int, kv: str, cid: str, running: int, wrapper: list[str] | None = None) -> tuple[list[str], str | None]:
    spec = gf.ARMS[arm][0]
    dl = f"{RUNROOT}/{cid}/{cid}.draft.log" if spec >= 2 else None
    cmd = [x.replace("${FOXFIRE_ENGINE_BIN_UP}", "${FOXFIRE_ENGINE_BIN_UPGL}") for x in gf.server_command(arm, ctx, kv, dl, running)]
    return list(wrapper or []) + cmd, dl
# ---------------------------------------------------------------- H-01
def h01_cell(variant: str) -> dict:
    cid = f"h01-{variant}-mtp2-upgl"
    srv, dl = server_h("mtp2", 8192, "fp16", cid, 1)
    tasks = {t["id"]: t for t in gf.te.all_tasks()}
    est, worst = gf.bounds(gf.LOAD_S + gf.STOP_S + 120 + sum(gf.request_seconds(tasks[i].get("approx_prompt_tokens", 400), gf.te.MAX_NEW[tasks[i]["kind"]]) for i in NATURAL_TASKS))
    argv = ["${FOXFIRE_PY}", "tools/wildfire/task_eval.py", "run", "--base-url", f"http://127.0.0.1:{PORT}", "--out", f"{RUNROOT}/{cid}", "--tasks", ",".join(NATURAL_TASKS), "--"] + srv
    env = dict(arm_env(cid, variant), BASALT_QWEN4_PROPOSAL_LOG=f"{RUNROOT}/{cid}/proposals.jsonl")
    ev = [f"{RUNROOT}/{cid}/report.json", f"{RUNROOT}/{cid}/outputs.json", f"{RUNROOT}/{cid}/proposals.jsonl", dl] + [v for k, v in env.items() if k.endswith(("EVENTS", "REASONS"))]
    return {"id": cid, "feat": "FOXFIRE-H-01", "kind": "instrumentation-control", "comparison": True, "engine_key": "UPGL", "mode": "serve", "plan": "H-01", "argv": argv, "env": env,
            "arm": "mtp2", "kv": "fp16", "instrumentation": arm_label(variant), "inputs": ["tools/wildfire/task_eval.py", gsc.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")],
            "est_s": est, "worst_s": worst, "evidence_class": "runtime dispatch", "controls": ggc.controls() | {"control_identity": "the three H-01 arms differ only in the instrumentation variables; same binary, flags, tasks (greedy), fresh server each"},
            "assertions": ["server healthy, SIGINT exit 0", f"{len(NATURAL_TASKS)} greedy tasks graded, outputs.json written (token text of every request)",
                           "events file ends with an `end` record and has no dropped records (sched_events.py check)" if variant != "off" else "no BASALT_QWEN4_SCHED_* variable is set"],
            "acceptance": ["offline: `sched_events.py control --off <off dir> --on <on dir>` (--perturbing for expert): tokens_equal, proposal_content_equal, window_width_hist_equal and, for the host-side arm, on/off decode tok/s >= 0.97"],
            "workload": {"spec": 2, "drafter": "mtp", "kv": "fp16", "max_context": 8192, "max_running": 1, "tasks": NATURAL_TASKS, "task": NATURAL_TASKS[0]},
            "preflight": dict(ggc.DECLARE, evidence=ev)}
# ---------------------------------------------------------------- H-02 and H-03
def _dflash2_server(cid: str, plan: str, ctx: int, extra_flags: list[str], env: dict, tasks: list[str], kind: str, acceptance: list[str], assertions: list[str], expert_cache: int | None = None) -> dict:
    spec_tasks = {t["id"]: t for t in gf.te.all_tasks()}
    est, worst = gf.bounds(gf.LOAD_S + gf.STOP_S + 120 + sum(gf.request_seconds(spec_tasks[i].get("approx_prompt_tokens", 400), gf.te.MAX_NEW[spec_tasks[i]["kind"]]) for i in tasks))
    dl = f"{RUNROOT}/{cid}/{cid}.draft.log"
    extra = gcf.dflash2_extra("bf16", lookup=False) + extra_flags
    srv = gcf.server_cmd("UPGL", gcf.PACK_R0D_VAR, 8, extra, dl, ctx, 1)
    if expert_cache is not None:
        srv += ["--expert-cache", str(expert_cache)]
    argv = ["${FOXFIRE_PY}", "tools/wildfire/task_eval.py", "run", "--base-url", f"http://127.0.0.1:{PORT}", "--out", f"{RUNROOT}/{cid}", "--tasks", ",".join(tasks), "--"] + srv
    env = dict(env, HOME="${RUN}/home", XDG_CACHE_HOME="${RUN}/home/.cache", BASALT_QWEN4_PROPOSAL_LOG=f"{RUNROOT}/{cid}/proposals.jsonl",
               BASALT_QWEN4_DFLASH2_REASONS=f"{RUNROOT}/{cid}/reasons.jsonl")
    ev = [f"{RUNROOT}/{cid}/report.json", "${RUN}/home/.cache/basalt".replace("${RUN}", f"{gdg.RUN}/{cid}"), env["BASALT_QWEN4_PROPOSAL_LOG"], env["BASALT_QWEN4_DFLASH2_REASONS"]] \
        + ([env["BASALT_QWEN4_DFLASH2_DUMP"]] if "BASALT_QWEN4_DFLASH2_DUMP" in env else [])
    return {"id": cid, "feat": "FOXFIRE-" + plan, "kind": kind, "comparison": True, "engine_key": "UPGL", "mode": "serve", "plan": plan, "argv": argv, "env": env, "server_log": "${RUN}/server",
            "mkdirs": [f"{RUNROOT}/{cid}/home/.cache"] + ([f"{RUNROOT}/{cid}/dump"] if "BASALT_QWEN4_DFLASH2_DUMP" in env else []), "isolated_home": f"{gdg.RUN}/{cid}/home",
            "inputs": ["tools/wildfire/task_eval.py", gsc.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", ""), "tools/wildfire/dflash2_repr_check.py", "results/wildfire/gridlock/workloads/dflash2-natural.json"],
            "est_s": est, "worst_s": worst, "evidence_class": "runtime dispatch", "controls": gcf.controls("R0D BF16, prompt lookup off, no forced or corrupted proposal"),
            "assertions": assertions, "acceptance": acceptance,
            "workload": {"spec": 8, "drafter": "dflash2", "dflash2_weights": "bf16", "prompt_lookup": False, "kv": "fp16", "max_context": ctx, "max_running": 1, "tasks": tasks, "task": tasks[0],
                         "natural_windows_required": 3, "forced_proposals": False, "expert_cache": expert_cache},
            "preflight": {"output_tokens": "usage.completion_tokens", "eos": "stop_or_length", "evidence": ev, "log_location": "engine_log under the isolated HOME (named by the server's `[server] engine log:` stdout line)"}}
def _with_cpu_checks(c: dict) -> list[dict]:
    """The provenance stamp before and the serve-check after a DFlash 2 server cell; both are CPU steps of the UPGL engine's plan (gen_dflash2_cells_g builds them for UPDF)."""
    pre, post = gdg.prov_cell(c, gdg.CO_FIZZ_PROMPT_TOKENS), gdg.check_cell(c, "bf16")
    for x in (pre, post):
        x["engine_key"] = "UPGL"
    pre["argv"] = [a.replace(gcf.IDENT["engines"]["UPDF"]["bin_sha256"], IDENT_UPGL["bin_sha256"]).replace("_UPDF}", "_UPGL}") for a in pre["argv"]]
    return [pre, c, post]
def h02_cells() -> list[dict]:
    c = _dflash2_server("h02-natural-gate-upgl", "H-02", 8192, [], {}, NATURAL_TASKS, "loader-verification",
                        ["the engine logs `dflash2: weights requested=bf16 loaded=bf16` and the dispatch line; the reasons log (patch 0016) holds a record for every drafter decision (eligibility, feature history, suppression, early termination, confidence rejection, submission)",
                         "at least 3 natural dflash2 windows with nonzero proposals whose proposals the verifier consumed (dflash2_repr_check.py serve-check, proposals.jsonl now written by batched rounds as well)",
                         "opportunity floor: >= 24 draft calls in the reasons log (dflash2_zero_proposals.py); below it the run is a short workload and the verdict is INCONCLUSIVE, not REPAIR"],
                        ["server healthy, SIGINT exit 0", "no --spec-oracle, --spec-corrupt, --no-capture or --no-pool in argv (preflight rule); no forced proposal is evidence of natural drafting",
                         f"{len(NATURAL_TASKS)} coding tasks, greedy, sequential"])
    c["gate"] = "natural-windows"
    return _with_cpu_checks(c)
def h03_cells() -> list[dict]:
    cid = "h03-first-draft-upgl"
    env = {"BASALT_QWEN4_DFLASH2_DUMP": f"{RUNROOT}/{cid}/dump", "BASALT_QWEN4_DFLASH2_DUMP_DRAFTS": "4"}
    c = _dflash2_server(cid, "H-03", H03_CONTEXT, [], env, NATURAL_TASKS[:2], "first-draft-capture",
                        ["the first four draft calls are dumped (taps, stage tensors) with capture and the CPU pool ON (patch 0018: the dump needs neither --no-capture nor --no-pool)",
                         "residency lines in the engine log: `expert cache 10240 slots`, `pre-filled 10240 of 10240 slots from the profile`, `100% VRAM resident`; no `needs the profile-filled VRAM expert tier` line",
                         "offline after the window: `dflash2_oracle.py replay --dump <dump>/call-* --out replay.json` (independent NumPy), then dflash2_zero_proposals.py decide: PROCEED needs 3 natural windows, residency and NumPy agreement"],
                        ["server healthy, SIGINT exit 0", f"argv has --expert-cache {EXPERT_CACHE} and --max-context {H03_CONTEXT}, no --no-capture, no --no-pool",
                         "dump directory holds call-0..call-3"], expert_cache=EXPERT_CACHE)
    c["diagnostic_note"] = "the verifier keeps its profile-filled VRAM tier (graph capture and CPU pool on); VRAM budget: docs/FOXFIRE_G02_VRAM_BUDGET.md (margin +8,632.5 MiB)"
    return _with_cpu_checks(c)
# ---------------------------------------------------------------- concurrency cells (H-04, H-05, H-08)
def conc_cell(plan: str, arm: str, variant: str, levels: list[int], repeats: int, cid: str, trace: tuple[int, int] | None = None) -> dict:
    wrapper, nsys_out = (None, [])
    if trace:
        wrapper, nsys_out = pp.nsys_wrapper(cid, RUNROOT, *trace)
    srv, dl = server_h(arm, CONC_CTX, CONC_KV, cid, MAX_RUNNING, wrapper)
    argv = ["${FOXFIRE_PY}", "tools/wildfire/agent_load.py", "--base-url", f"http://127.0.0.1:{PORT}", "--out", f"{RUNROOT}/{cid}", "--burst", "conc", "--levels", ",".join(map(str, levels)),
            "--repeats", str(repeats), "--seed", str(SEED), "--workloads", gf.WL]
    if dl:
        argv += ["--draft-log", dl]
    argv += ["--"] + srv
    spec = gf.ARMS[arm][0]
    reqs = [ggc.al.burst_requests("conc", L, r, SEED, ROOT / gf.WL) for L in levels for r in range(repeats)]
    per_burst = max(gf.request_seconds(100, x) for rq in reqs for _, _, x in rq) + 30
    worst = int(round(gf.LOAD_S + gf.STOP_S + per_burst * len(levels) * repeats + 60 + (120 if trace else 0), -1))
    inline = {i: {"id": i, "messages": m, "max_new": x} for rq in reqs for i, m, x in rq}
    env = arm_env(cid, variant)
    ev = [f"{RUNROOT}/{cid}/report.json", f"{RUNROOT}/{cid}/requests.json", f"{RUNROOT}/{cid}/server.stdout"] + ([dl] if dl else []) + [v for k, v in env.items() if k.endswith(("EVENTS", "REASONS"))] + nsys_out
    c = {"id": cid, "feat": "FOXFIRE-GRIDLOCK-H", "kind": "gridlock-trace" if trace else "gridlock-concurrency", "comparison": not trace, "engine_key": "UPGL", "mode": "serve", "plan": plan,
         "argv": argv, "env": env, "arm": gf.ARM_NAME[arm], "kv": CONC_KV, "instrumentation": arm_label(variant) if not trace else {"instrumentation": "off", "note": "profiled cell: no scheduler events (the unprofiled control is the same cell without nsys)"},
         "inputs": ["tools/wildfire/agent_load.py", "tools/wildfire/spec_bench_client.py", "tools/wildfire/task_eval.py", f"{gf.WL}/workloads.json", gf.PROFILE],
         "est_s": worst // 2, "worst_s": worst, "evidence_class": "runtime dispatch" if trace else "qualified performance", "controls": ggc.controls() | {"engine_identity": "UPGL on every Campaign H cell",
                  "matched_per_sequence": f"sequence i sends decode prompt i and a 512-token budget at every level; fp16 KV, --max-context {CONC_CTX}, 10,240-slot residency, --max-running {MAX_RUNNING}"},
         "assertions": ["server healthy, SIGINT exit 0 (server_stop in report.json)", f"{sum(levels) * repeats} requests, every one counts_valid", "every request has its `[server] sN done` line (done_gate pass)",
                        f"gate decode-overlap: every burst of level >= 2 has overlap >= {OVERLAP_MIN} (saturation window over the union of active intervals)"],
         "acceptance": ["per level: server decode tok/s per request, aggregate in the saturation window, overlap; the 1 -> 2 transition is read from the events (kernel path, graph key, rows) of the host arm, not from this cell's rates"],
         "workload": {"pattern": "conc", "levels": levels, "repeats": repeats, "seed": SEED, "spec": spec, "drafter": gf.ARMS[arm][1], "kv": CONC_KV, "max_context": CONC_CTX, "max_running": MAX_RUNNING,
                      "concurrency": max(levels), "workloads": gf.WL, "inline_requests": list(inline.values()), "agent_items": [], "overlap_min": OVERLAP_MIN},
         "preflight": dict(ggc.DECLARE, evidence=ev)}
    if trace:
        c["trace"] = {"tool": "Nsight Systems (no Nsight Compute)", "delay_s": trace[0], "duration_s": trace[1], "domains": "cuda only", "graph_trace": "graph", "recipe": {k: v["decision"] for k, v in pp.RECIPE.items()},
                      "overhead_limit_ratio": pp.OVERHEAD_LIMIT_RATIO, "analyzer": "tools/wildfire/gridlock_trace.py analyze --workers 16; gridlock_critical_path.py",
                      "label_rule": "quantitative only when profiled/unprofiled decode tok/s >= 0.80 with a clean shutdown (profiling_plan.py evidence_label), else diagnostic_only"}
    return c
def conc_arm_cells(plan: str, arm: str) -> list[dict]:
    tag = {"s0": "s0", "mtp2": "mtp2"}[arm]
    return [conc_cell(plan, arm, v, CONC_LEVELS, CONC_REPEATS, f"{plan.lower().replace('-', '')}-conc-{tag}-{v}-upgl") for v in ("off", "host", "expert")]
def h04_cells() -> list[dict]:
    out = conc_arm_cells("H-04", "s0")
    ctl = conc_cell("H-04", "s0", "off", [LO_LEVEL], LO_REPEATS, "h04-lo-ctl-s0-upgl")
    tr = conc_cell("H-04", "s0", "off", [LO_LEVEL], LO_REPEATS, "h04-lo-trace-s0-upgl", trace=(LO_DELAY_S, LO_DURATION_S))
    ctl["profiling_role"] = {"role": "unprofiled_control", "pair": tr["id"]}
    tr["profiling_role"] = {"role": "profiled", "pair": ctl["id"], "overhead_limit_ratio": pp.OVERHEAD_LIMIT_RATIO}
    tr["assertions"] += ["server_stop returncode 0, killed_after_grace false and `[server] stopped` in server.stdout (clean shutdown evidence)"]
    return out + [ctl, tr]
def h05_cells() -> list[dict]:
    return conc_arm_cells("H-05", "mtp2")
def h08_cells() -> list[dict]:
    return [conc_cell("H-08", arm, "host", [6], 3, f"h08-conc6-{arm}-host-upgl") for arm in ("s0", "mtp2")]
# ---------------------------------------------------------------- H-06 and H-07: corrected MTP
def mtp_cell_h(label: str, arm: str, classes: list[str], kv: str, cid: str, plan: str) -> dict:
    idx = json.loads((ROOT / WL2 / "workloads.json").read_text())["items"]
    picked = {i: e for i, e in idx.items() if e["label"] == label and e["k"] == 0 and e["scheduled"] and e["cls"] in classes}
    saved = dict(gf.BENCH[label])
    gf.BENCH[label] = dict(saved, kv=kv)
    try:
        c = json.loads(json.dumps(gf.bench_cell(label, arm, picked)).replace(gf.WL, WL2))
    finally:
        gf.BENCH[label] = saved
    old = c["id"]
    c["argv"] = [x.replace(old, cid) for x in c["argv"]]
    a = c["argv"]
    a[a.index("--"):a.index("--")] = ["--items", ",".join(sorted(picked)), "--done-log", f"{RUNROOT}/{cid}/bench.server.stdout"]
    c = to_upgl(c)
    c.update(id=cid, feat="FOXFIRE-MTP-CORRECTED-H", plan=plan, kv=kv, preflight=dict(ggc.DECLARE, evidence=[f"{RUNROOT}/{cid}/bench.json", f"{RUNROOT}/{cid}/bench.server.stdout"]))
    c["measure"] = dict(c["measure"], decode_rate_source="server_done_lines", decode="the server's `[server] sN done ... tg=N R t/s` line per request (the parser reads the server format since Stage A)")
    c["corrected_from"] = {"cell": f"gl-m{label.lower()}-{arm}-up", "why": "Campaign G GL-M8K/GL-M128K measured their requests but the done-line gate counted 0 matches (the parser read batch DONE lines only); Stage A fixed the parser",
                           "workloads": WL2}
    return c
def h06_cells() -> list[dict]:
    import gen_spec_workloads as gw
    return [mtp_cell_h("8K", "mtp2", list(gw.CLASSES), "fp16", "h06-8k-mtp2-fp16-upgl", "H-06"),
            mtp_cell_h("8K", "s0", list(gw.CLASSES), "nvfp4", "h06-8k-s0-nvfp4-upgl", "H-06"),
            mtp_cell_h("8K", "mtp2", list(gw.CLASSES), "nvfp4", "h06-8k-mtp2-nvfp4-upgl", "H-06")]
def h07_cells() -> list[dict]:
    return [mtp_cell_h("128K", "mtp2", ["novel_code", "debugging", "repo_copy"], "nvfp4", "h07-128k-mtp2-nvfp4-upgl", "H-07")]
# ---------------------------------------------------------------- the document
def cells_by_plan() -> dict[str, list[dict]]:
    return {"H-01": [h01_cell(v) for v in ("off", "host", "expert")], "H-02": h02_cells(), "H-03": h03_cells(), "H-04": h04_cells(), "H-05": h05_cells(),
            "H-06": h06_cells(), "H-07": h07_cells(), "H-08": h08_cells()}
def document() -> dict:
    by = cells_by_plan()
    return {"schema": 1, "campaign": "FOXFIRE GRIDLOCK H", "run": "never run by this tool; the plans are frozen from these cells after preflight.py certifies them. No GPU use on this host.",
            "engine": {"key": "UPGL", "store_path": IDENT_UPGL["store_path"], "bin_sha256": IDENT_UPGL["bin_sha256"]},
            "recovered_offline_not_rerun": ["8K s0 (fp16 KV): Stage A, results/campaign-g-cg-w1-r1/analysis/correction-1", "128K s0 (nvfp4 KV): Stage A", "Campaign G GL-A/GL-B corrected accounting: Stage A"],
            "held": "F-03/F-04 DFlash 2 performance: no plan contains a DFlash 2 performance cell",
            "cells": [c for cs in by.values() for c in cs]}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    text = json.dumps(document(), indent=1) + "\n"
    if a.check:
        return 0 if OUT.exists() and OUT.read_text() == text else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    d = json.loads(text)
    print(f"{len(d['cells'])} Campaign H cells -> {OUT}")
    for c in d["cells"]:
        print(f"  {c['id']:34s} {c['kind']:22s} worst {c['worst_s']:5d} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())

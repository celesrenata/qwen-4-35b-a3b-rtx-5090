#!/usr/bin/env python3
"""FOXFIRE Campaign G: the smallest independently frozen GPU plans for the GRIDLOCK and FIREBREAK-recovery diagnostics. Deterministic; CPU only; records no authorization and runs nothing.
Writes recipes/foxfire/wildfire/campaign-g/<id>.yaml, results/wildfire/gridlock/frozen-plans.json, results/wildfire/gridlock/frozen-identities.json and results/campaign-g/*.sha256,
and docs/FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md. The plan schema, controller, step wrapper and window rules are Campaign F's (gen_campaign_f.py, imported unchanged);
campaign.py, the wrappers, the ledger, the packs and the engine identities are not touched.
Plans (one experiment id, one single-use authorization, one run root each); the cells come from gen_gridlock_cells.py / gen_dflash2_cells_g.py plus one retrieval cell pair:
  G-01  corrected F-01 loader verification (BF16 and NVFP4 arms, UP vs UPDF equality), engine-log provenance
  G-02  corrected F-02 first-draft capture (--no-capture with --no-pool), the 256/1024 noise-floor pair
  GL-A-s0, GL-A-mtp  decode-saturation equivalent; GL-B-s0, GL-B-mtp  synchronized arrival; GL-C-s0, GL-C-mtp  the exact F-06 workload (arm order s0, MTP 2, MTP 4)
  GL-T  focused Nsight Systems trace; GL-M8K, GL-M128K  corrected MTP; GL-R  corrected retrieval qualification
Windows: first-fit in the order of PLAN_ORDER by the controller's full-budget admission (steps + freeze + release + allowance + kill grace + GPU release + monitoring)
plus the 210 s restoration reserve and 30 s start margin, under the 2,700 s cap. GRIDLOCK A shares windows 1 and 2 with the DFlash2 diagnostics G-01 and G-02. The DFlash2 performance gates
(Campaign F window 2: F-03, F-04) are HELD: no plan here contains a DFlash2 performance cell, and a test asserts it. Before any plan is written, preflight.py certifies every cell and
the manifest (cli_conformance.gate with preflight_cells and manifest)."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import yaml
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_campaign_f as gfc  # noqa: E402   (puts tools, tools/firstlight, tools/wildfire and tools/wildfire/nsight on sys.path)
import campaign as cp  # noqa: E402
import cli_conformance as cc  # noqa: E402
import gen_campaign_specs as gcs  # noqa: E402
import gen_campaign_r as gcr  # noqa: E402
import gen_f_cells as gf  # noqa: E402
import gen_gridlock_cells as ggc  # noqa: E402
import o2_cells  # noqa: E402
import partition as part  # noqa: E402
import preflight  # noqa: E402
CAMPAIGN_ID = "foxfire-gridlock-g-v1"
OUT_DIR = ROOT / "recipes" / "foxfire" / "wildfire" / "campaign-g"
RES_DIR = ROOT / "results" / "wildfire" / "gridlock"
MANIFEST = RES_DIR / "frozen-plans.json"
IDENTITIES = RES_DIR / "frozen-identities.json"
SHA_DIR = ROOT / "results" / "campaign-g"
REQUEST_DOC = ROOT / "docs" / "FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md"
LEDGER = ROOT / "docs" / "QUANTIZATION_EXECUTION_LEDGER.md"
CAP_S = gfc.CAP_S
RETRIEVAL_TASKS = ["rt-8k-d25-v2", "rt-8k-d75-v2", "rt-32k-d25-v2", "rt-32k-d75-v2"]
PID = {"G-01": "g-01-loader-verification-v1", "G-02": "g-02-first-draft-capture-v1",
       "GL-A-s0": "gl-a-decode-s0-v1", "GL-A-mtp": "gl-a-decode-mtp-v1", "GL-B-s0": "gl-b-arrival-s0-v1", "GL-B-mtp": "gl-b-arrival-mtp-v1",
       "GL-C-s0": "gl-c-f06-s0-v1", "GL-C-mtp": "gl-c-f06-mtp-v1", "GL-T": "gl-t-trace-v1", "GL-M8K": "gl-m8k-mtp-v1", "GL-M128K": "gl-m128k-mtp-v1", "GL-R": "gl-r-retrieval-v1"}
PLAN_ORDER = ["G-01", "GL-A-s0", "G-02", "GL-A-mtp", "GL-R", "GL-B-s0", "GL-B-mtp", "GL-C-s0", "GL-C-mtp", "GL-T", "GL-M8K", "GL-M128K"]
def retrieval_cell(arm: str) -> dict:
    cid = f"glr-tasks-{arm}-up"
    spec, drafter, lookup = gf.ARMS[arm]
    tasks = {t["id"]: t for t in gf.te.all_tasks() + gf.te.retrieval_tasks_v2()}
    secs = sum(5 + tasks[i].get("approx_prompt_tokens", 400) / 1000 + gf.te.MAX_NEW[tasks[i]["kind"]] / 50 for i in RETRIEVAL_TASKS)
    est, worst = gf.bounds(gf.LOAD_S + gf.STOP_S + secs)
    dl = f"{gf.RUNROOT}/{cid}/{cid}.draft.log"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/task_eval.py", "run", "--base-url", f"http://127.0.0.1:{gf.PORT}", "--out", f"{gf.RUNROOT}/{cid}", "--tasks", ",".join(RETRIEVAL_TASKS), "--"] \
        + gf.server_command(arm, 40960, "fp16", dl, 1)
    return {"id": cid, "feat": "FOXFIRE-RETRIEVAL-V2", "kind": "task-quality", "comparison": True, "engine_key": "UP", "mode": "serve", "plan": "GL-R", "argv": argv, "arm": gf.ARM_NAME[arm], "kv": "fp16",
            "inputs": ["tools/wildfire/task_eval.py", "results/wildfire/gridlock/task-subset-v2.json", gf.PROFILE], "est_s": est, "worst_s": worst, "evidence_class": "measured numerical correctness",
            "controls": ggc.controls(), "preflight": dict(ggc.DECLARE, evidence=[f"{gf.RUNROOT}/{cid}/report.json", f"{gf.RUNROOT}/{cid}/outputs.json"]),
            "assertions": ["server healthy, SIGINT exit 0", f"report.json grades all {len(RETRIEVAL_TASKS)} v2 retrieval tasks; a missing output is a failed task, never skipped",
                           "every prompt is at most label - max_new - CTX_SLACK tokens (preflight.py check_tasks), so a context refusal cannot occur"],
            "acceptance": ["pass or fail per task with the retrieved value; v1 results (two 400s from over-context prompts) are not reused. One run per arm: no parity or 14/14 claim"],
            "workload": {"spec": spec, "drafter": drafter, "prompt_lookup": lookup, "kv": "fp16", "tasks": RETRIEVAL_TASKS, "max_running": 1, "max_context": 40960}}
def all_cells() -> dict[str, list[dict]]:
    dg = {c["plan"]: [] for c in json.loads(ggc.OUT_DF.read_text())["cells"]}
    for c in json.loads(ggc.OUT_DF.read_text())["cells"]:
        dg[c["plan"]].append(c)
    gl = json.loads(ggc.OUT.read_text())["cells"]
    by = {"G-01": dg["G-01"], "G-02": dg["G-02"]}
    for tag in ("A", "B", "C"):
        cs = [c for c in gl if c["plan"] == f"GL-{tag}"]
        by[f"GL-{tag}-s0"] = [c for c in cs if "-s0-" in c["id"]]
        by[f"GL-{tag}-mtp"] = [c for c in cs if "-s0-" not in c["id"]]
    by["GL-T"] = [c for c in gl if c["plan"] == "GL-T"]
    by["GL-M8K"] = [c for c in gl if c["plan"] == "GL-M8K"]
    by["GL-M128K"] = [c for c in gl if c["plan"] == "GL-M128K"]
    by["GL-R"] = [retrieval_cell("s0"), retrieval_cell("mtp2")]
    return by
CELLS_BY_PLAN = all_cells()
CELLS = {c["id"]: c for cs in CELLS_BY_PLAN.values() for c in cs}
assert len(CELLS) == sum(len(v) for v in CELLS_BY_PLAN.values()) and set(CELLS_BY_PLAN) == set(PID) == set(PLAN_ORDER)
_errs = [e for c in CELLS.values() for e in o2_cells.validate_cell(c, set(gfc.IDENT["engines"])) if "mode 'cpu'" not in e]
assert not _errs, _errs
PLAN_DOC = {
    "G-01": ("Corrected F-01: BF16 and NVFP4 DFlash2 loader verification, each with an isolated HOME, a provenance stamp, the explicit `--dflash2-weights` flag and a serve-check of the real engine log "
             "(representation requested and loaded, dispatch, proposals and verifier consumption); UP vs UPDF equality on the original pack.",
             "the provenance and serve-check steps are the controls of each arm; f01-eq-up is the control of the UPDF equality arm.",
             ["every step exits 0 (a nonzero serve-check invalidates its cell)", "BF16 loads and dispatches as in Campaign F (preserved); NVFP4 arm proven by the engine log", "g01-eq-compare exits 0"]),
    "G-02": ("Corrected F-02: first-draft tensor capture with `--no-capture --no-pool`, prompt lookup off; short prompt, one 8K prompt, and the same 8K prompt at `--prefill 1024` (noise floor). "
             "Diagnostic only: no performance is compared with the captured production-style path.",
             "the 256 and 1024 chunk dumps are the noise-floor pair; the short-prompt dump is the control for position handling.",
             ["every step exits 0 including provenance and serve-check", "the dump holds four draft calls per cell", "offline: the NumPy replay (dflash2_oracle.py) must be complete before any verdict (f_gates.py write-verdict-g02)"]),
    "GL-A-s0": ("GRIDLOCK A, speculation off: decode-saturation equivalent (synchronized bursts of 1, 2, 4, 6 short-prompt long-output requests, `--max-running 6`, NVFP4 KV, UP).",
                "this is the s0 control of GL-A-mtp (same engine, context, budgets and seed; a different window, same pack and engine identity).",
                ["server exits 0, every request counts_valid and matched to a done line", "separated metrics reported; overlapping GPU intervals never summed"]),
    "GL-A-mtp": ("GRIDLOCK A with MTP depth 2 and depth 4.", "GL-A-s0.", ["as GL-A-s0", "windows wider than 1 counted separately from tokens committed"]),
    "GL-B-s0": ("GRIDLOCK B, speculation off: synchronized arrival of 1, 2, 4, 6 requests of the F-06 mix (batched prefill competing with decode).", "control of GL-B-mtp.",
                ["server exits 0, every request counts_valid and matched to a done line", "queueing and prefill-induced decode stalls reported apart"]),
    "GL-B-mtp": ("GRIDLOCK B with MTP depth 2 and depth 4.", "GL-B-s0.", ["as GL-B-s0"]),
    "GL-C-s0": ("GRIDLOCK C, speculation off: the exact Campaign F F-06 six-agent workload (agent_load.py arguments unchanged) plus the separated metrics.", "control of GL-C-mtp.",
                ["server exits 0, report.json `separated.done_unmatched` is 0", "the F-06 figures use the unchanged compute_metrics"]),
    "GL-C-mtp": ("GRIDLOCK C with MTP depth 2 and depth 4.", "GL-C-s0.", ["as GL-C-s0"]),
    "GL-T": ("Focused Nsight Systems trace (never Nsight Compute), 150 s from 75 s: six overlapping decode requests, then six F-06-mix requests arriving together; s0 and MTP 2. "
             "Answers which path runs and why inter-token time is 72 ms; trace rates are never compared with untraced cells.", "s0 is the control of MTP 2 inside the same trace plan.",
             ["server exits 0 and the .nsys-rep and .sqlite exist", "gridlock_trace.py classifies one batched target path vs per-session execution"]),
    "GL-M8K": ("Corrected 8K MTP benchmark on workloads-v2 (every item fits prompt + max_new + CTX_SLACK): s0, MTP 2, 4 and 8.", "s0 is the control.",
               ["every request counts_valid and workload-valid; decode rates from the server's done lines"]),
    "GL-M128K": ("Corrected 128K MTP benchmark on workloads-v2: s0, MTP 2 and MTP 8 on novel_code, debugging and repo_copy.", "s0 is the control.",
                 ["every request counts_valid and workload-valid; the 128K peak is recorded"]),
    "GL-R": ("Corrected retrieval qualification: the four v2 retrieval tasks (8,113 to 32,684 prompt tokens, depths 25 % and 75 %) at 40,960 context with s0 and MTP 2.", "s0 is the control.",
             ["every task graded; no context refusal", "no 14/14 or parity claim"]),
}
PLAN_DEFS = [{"gate": g, "id": PID[g], "group": "diagnosis+gridlock" if g in ("G-01", "G-02") else "gridlock", "depends_on": None, "desc": PLAN_DOC[g][0], "control": PLAN_DOC[g][1],
              "acceptance": PLAN_DOC[g][2], "cells": [c["id"] for c in CELLS_BY_PLAN[g]], "feat": "FOXFIRE-" + g} for g in PLAN_ORDER]
# ---------------------------------------------------------------- steps (the step wrapper of Campaign F, over this campaign's cells)
def plan_engines(defn: dict) -> list[str]:
    keys: list[str] = []
    for cid in defn["cells"]:
        k = CELLS[cid]["engine_key"]
        if k not in keys:
            keys.append(k)
    return keys
def build_spec(defn: dict) -> dict:
    pid, cells, engines = defn["id"], [CELLS[c] for c in defn["cells"]], plan_engines(defn)
    steps = [gfc.version_step(k) for k in engines] + [gfc.cell_step(pid, c) for c in cells]
    used = set(gfc.re.findall(r"\$\{(FOXFIRE_[A-Z0-9_]+)\}", json.dumps([[s["argv"], s["env"]] for s in steps])))
    extra_vars: list[str] = []
    for k in engines:
        extra_vars += gfc.engine_vars(k)
    for v in sorted(used):
        if v not in gfc.gs.VARIABLES and v not in extra_vars:
            extra_vars.append(v)
    paths: list[str] = []
    for c in cells:
        for p in c["inputs"]:
            p = p if "/" in p else f"{gfc.OVERDRIVE2}/{p}"
            if p not in paths:
                paths.append(p)
    code = [gfc.HARNESS, "tools/wildfire/spec_counters.py", "tools/wildfire/serve_stdin.py", "tools/wildfire/agreement_parse.py", "tools/wildfire/divergence.py", "tools/wildfire/f_gates.py",
            "tools/wildfire/preflight.py", "tools/wildfire/dflash2_repr_check.py", "tools/wildfire/gridlock_trace.py", "tools/wildfire/agent_load.py"]
    ins = [{"kind": "file", "path": p} for p in paths + [x for x in code if x not in paths]]
    for c in cells:
        for flag in ("--tokens-file",):
            if flag in c["argv"]:
                p = c["argv"][c["argv"].index(flag) + 1]
                if {"kind": "file", "path": p} not in ins:
                    ins.append({"kind": "file", "path": p})
    for k in engines:
        ins += [{"kind": "tree", "path": "${FOXFIRE_ENGINE_ROOT" + gfc.SUFFIX[k] + "}"}, {"kind": "file", "path": "${FOXFIRE_CLOSURE_MANIFEST" + gfc.SUFFIX[k] + "}"}]
    if "FOXFIRE_PACK_DFLASH2" in used:
        ins.append({"kind": "file", "path": "${FOXFIRE_PACK_DFLASH2}"})
    if "FOXFIRE_NSYS_BIN" in used:
        ins.append({"kind": "tree", "path": "${FOXFIRE_NSYS_ROOT}"})
        extra_vars += [x for x in ("FOXFIRE_NSYS_BIN", "FOXFIRE_NSYS_ROOT") if x not in extra_vars]
    if {"FOXFIRE_SERVE_PY", "FOXFIRE_REPO_ROOT"} & used:
        ins.append({"kind": "tree", "path": "${FOXFIRE_SERVE_PY}"})
    s = gfc.gs.base(pid, defn["desc"], round(sum(x["timeout_s"] for x in steps) / 3600, 2), steps, ins, defn["acceptance"], serve=False)
    s["variables"] = list(s["variables"]) + [v for v in extra_vars if v not in s["variables"]]
    s["authorization_step"] = f"gpu:{pid}"
    return gcs.finalize(s)
def strip_private(s: dict) -> tuple[dict, list[float], list[dict]]:
    exp, meta = [], []
    for c in s["commands"]:
        exp.append(c.pop("_expected_s"))
        cid, eng = c.pop("_cell", None), c.pop("_engine", None)
        meta.append({"step": c["id"], "cell": cid, "engine": eng or (CELLS[cid]["engine_key"] if cid else None)})
    return s, exp, meta
def run_root(window: int) -> str:
    return f"{gcs.HOST_RUNS}/cg-w{window}-r1"
def assign_windows(plans: list[dict]) -> int:
    """First-fit in PLAN_ORDER by the controller's full-budget admission plus the 240 s (210 s restoration reserve + 30 s start margin) of one window."""
    used: dict[int, float] = {}
    for p in plans:
        est, adm, ports = gfc.admission_of(p["spec"])
        p.update(estimate_s=est, admission_total_s=adm, ports=ports)
        if adm + gfc.reserve_s() > CAP_S:
            raise ValueError(f"{p['spec']['id']}: admission {adm} s does not fit one window of {CAP_S} s")
        w = next((w for w in used if used[w] + adm + gfc.reserve_s() <= CAP_S), None)
        if w is None:
            w = len(used) + 1
            used[w] = 0.0
        used[w] += adm
        p["window"] = w
    return len(used)
LEDGER_BASE = "f3d3a3d"      # the last commit before Campaign G's own ledger entry; the manifest binds that prefix, so appending later entries never changes the manifest
def ledger_state() -> dict:
    b = subprocess.run(["git", "-C", str(ROOT), "show", f"{LEDGER_BASE}:docs/QUANTIZATION_EXECUTION_LEDGER.md"], check=True, capture_output=True).stdout
    return {"base_commit": LEDGER_BASE, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(),
            "note": "the generator never opens the ledger for writing; the ledger at base_commit must be a byte prefix of the current ledger (tested): append-only"}
DECISIONS = [
    {"id": "gridlock-first", "decision": "GRIDLOCK A is in the first two windows next to the DFlash2 diagnostics: window 1 holds G-01 and GL-A-s0, window 2 holds G-02 and GL-A-mtp", "evidence": "directive section 9: prioritize GRIDLOCK alongside DFlash2 diagnostics; G-01 and G-02 together (1,776 s of admission) leave no room for any GRIDLOCK plan, so each diagnostic is paired with one GRIDLOCK A plan; first-fit in PLAN_ORDER"},
    {"id": "dflash2-performance-held", "decision": "no DFlash2 performance plan (Campaign F F-03/F-04, window 2) exists in this campaign", "evidence": "window 2 was never authorized; a corrected G-01/G-02 verdict must exist first"},
    {"id": "arm-split", "decision": "GL-A, GL-B and GL-C are split into an s0 plan and an MTP plan", "evidence": "one three-arm plan needs about 1,500 s of steps and does not share a window with the diagnostics; s0 and MTP use the same engine, pack, seed and budgets (control identity is in the cells)"},
    {"id": "gpu-only-contracts", "decision": "contracts that no CPU check can establish are listed, each with its short diagnostic gate", "evidence": "preflight.GPU_ONLY_CONTRACTS"},
]
def make(write: bool = False, out_dir: pathlib.Path = OUT_DIR) -> dict:
    plans = []
    for defn in PLAN_DEFS:
        s, exp, meta = strip_private(build_spec(defn))
        plans.append({"defn": defn, "spec": s, "expected": exp, "meta": meta})
    n_windows = assign_windows(plans)
    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        for old in out_dir.glob("*.yaml"):
            old.unlink()
    records = []
    for order, p in enumerate(plans, 1):
        defn, s, w = p["defn"], p["spec"], p["window"]
        rr = run_root(w)
        path = out_dir / f"{s['id']}.yaml"
        text = (f"# FOXFIRE Campaign G plan {s['id']} (plan {defn['gate']}, window {w}). Prepared only: needs its own scoped authorization for its exact host plan hash.\n"
                "# Generated by tools/wildfire/gen_campaign_g.py. Do not edit.\n" + yaml.safe_dump(s, sort_keys=False, width=200))
        if write:
            path.write_text(text)
        reloaded = yaml.safe_load(text)
        engines = sorted({m["engine"] for m in p["meta"] if m["engine"]})
        records.append({"order": order, "gate": defn["gate"], "group": defn["group"], "depends_on": None, "independent": True, "requested": True, "experiment_id": s["id"], "feat": defn["feat"],
                        "authorization_step": s["authorization_step"], "single_use": True, "engine_role": "control", "spec_path": f"recipes/foxfire/wildfire/campaign-g/{s['id']}.yaml",
                        "spec_sha256": cp.spec_canonical_sha256(reloaded), "plan_sha256_precomputed": gfc.precompute(reloaded, rr), "plan_sha256": None, "window": w, "run_root": rr,
                        "run_dir": f"{rr}/executor-{s['id']}", "estimate_s": p["estimate_s"], "admission_total_s": p["admission_total_s"],
                        "expected_s": round(sum(p["expected"]) + gcr.MEASURED["freeze_s_approx"] + 5, 1), "steps": [c["id"] for c in s["commands"]],
                        "step_timeouts_s": {c["id"]: c["timeout_s"] for c in s["commands"]},
                        "cells": [gfc.cell_record(c, CELLS.get(m["cell"]) if m["cell"] else None, m) for c, m in zip(s["commands"], p["meta"])], "control": defn["control"], "acceptance": defn["acceptance"],
                        "memory": dict(gcs.MEMORY), "ports": p["ports"], "required_evidence": cp.required_evidence(reloaded),
                        "pack_variables": sorted({v for v in ("FOXFIRE_PACK", "FOXFIRE_PACK_DFLASH2") if v in s["variables"]}), "split_from": None,
                        "engine": {"role": "control", **{k: gcs.ENGINES["control"][k] for k in ("flake_output", "out", "built")}}, "also_uses_engines": engines})
    b = part.Budgets()
    windows = []
    for wi in range(1, n_windows + 1):
        ps = [r for r in records if r["window"] == wi]
        adm = sum(r["admission_total_s"] for r in ps) + gfc.reserve_s()
        windows.append({"index": wi, "group": "+".join(sorted({r["group"] for r in ps})), "plans": [r["experiment_id"] for r in ps], "gates": [r["gate"] for r in ps], "plan_s": sum(r["estimate_s"] for r in ps),
                        "overhead_s": b.overhead_s, "total_s": CAP_S, "cap_s": CAP_S, "exceeds_cap": False, "max_outage_s": CAP_S, "run_root": run_root(wi),
                        "semantics": "total_s is the absolute outage cap; plans whose full admission budget no longer fit are not started (deferred, authorization unconsumed)",
                        "core_plans": [r["experiment_id"] for r in ps], "core_worst_case_admission_s": round(adm, 1), "core_slack_s": round(CAP_S - adm, 1),
                        "restoration_reserve_s": b.restore_s + b.kill_grace_s, "start_margin_s": gfc.go.START_MARGIN_S, "expected_s": round(sum(r["expected_s"] for r in ps) + 15, 1)})
    used = sorted({e for r in records for e in r["also_uses_engines"]} | {"A"})
    identity = {"pack_sha256": gfc.IDENT["pack"]["r0"]["sha256"], "pack_bytes": gfc.IDENT["pack"]["r0"]["bytes"], "pack_dflash2_sha256": gfc.IDENT["pack"]["r0_dflash2"]["sha256"],
                "pack_dflash2_bytes": gfc.IDENT["pack"]["r0_dflash2"]["bytes"], "pack_dflash2_host_path": gfc.PACK_R0D, "new_pack": None, "production_execstart_identity": preflight.PROD_IDENTITY,
                "engines": {k: {"variable_suffix": gfc.SUFFIX[k], "out": gfc.engine_out(k), "bin_sha256": gfc.IDENT["engines"][k]["bin_sha256"], "what": gfc.LABEL[k], "closure_manifest": gfc.CLOSURE[k],
                                "requested": k in used} for k in sorted(gfc.SUFFIX) if k in used}}
    m = {"schema": 1, "campaign_id": CAMPAIGN_ID, "base_campaign": "foxfire-firebreak-f-v1", "precomputed": True, "host_frozen": False, "host": gcr.HOST,
         "cap": {"default_s": CAP_S, "used_s": CAP_S, "owner_may_change": True, "basis": "the unchanged controller's 2,700 s maximum outage per window"},
         "budgets": {"stop_s": b.stop_s, "gpu_free_s": b.gpu_free_s, "kill_grace_s": b.kill_grace_s, "restore_s": b.restore_s, "overhead_s": b.overhead_s, "freeze_s": gfc.FREEZE_S,
                     "plan_release_s": gfc.RELEASE_S, "max_window_s": part.MAX_WINDOW_S, "exec_allowance_s": cp.EXEC_ALLOWANCE_S, "admission_s": gf.ADMISSION_S, "reserve_s": preflight.RESERVE_S,
                     "estimate": "step timeout = the cell's worst_s; est_s = half of worst_s is an ASSUMPTION until a window measures it"},
         "identity": identity, "decisions": DECISIONS, "ledger_untouched": ledger_state(), "gpu_only_contracts": preflight.GPU_ONLY_CONTRACTS,
         "dflash2_performance_window": "HELD (Campaign F window 2: F-03, F-04); not planned here", "host_python": gcs.HOST_PYTHON, "host_vars": dict(sorted(gfc.HOST_VARS_F.items())),
         "plans": records, "windows": windows}
    cells = [CELLS[c] for r in records for c in r["steps"] if c in CELLS]
    m["preflight"] = cc.gate({p["spec"]["id"]: p["spec"] for p in plans}, {v: k for k, v in gfc.SUFFIX.items()}, gfc.IDENT, preflight_cells=cells, manifest=m)      # raises: no freeze on a defect
    return m
def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
def identities(m: dict, manifest_sha: str) -> dict:
    return {"schema": "foxfire-frozen-identities-v1", "campaign_id": m["campaign_id"], "manifest": "results/wildfire/gridlock/frozen-plans.json", "manifest_sha256": manifest_sha,
            "plans": {p["experiment_id"]: {"gate": p["gate"], "window": p["window"], "spec_path": p["spec_path"], "spec_sha256": p["spec_sha256"], "plan_sha256_precomputed": p["plan_sha256_precomputed"],
                                           "admission_total_s": p["admission_total_s"], "authorization_step": p["authorization_step"]} for p in m["plans"]},
            "note": "plan_sha256_precomputed is the host plan hash computed from the recipe; the host-frozen plan_sha256 is bound at staging. The ledger is append-only."}
def sha_files(m: dict, manifest_sha: str, ident_sha: str) -> dict[str, str]:
    out = {"frozen-plans.json.sha256": f"{manifest_sha}  results/wildfire/gridlock/frozen-plans.json\n", "frozen-identities.json.sha256": f"{ident_sha}  results/wildfire/gridlock/frozen-identities.json\n"}
    out["plans.sha256"] = "".join(f"{p['spec_sha256']}  {p['spec_path']}\n" for p in m["plans"])
    return out
# ---------------------------------------------------------------- owner request (text generated from the manifest, never edited)
def fmt(x: float) -> str:
    return f"{round(x):,}"
def render_request(m: dict, manifest_sha: str) -> str:
    wins, plans, ids = m["windows"], m["plans"], m["identity"]
    res = m["budgets"]["reserve_s"]
    o = ["# FOXFIRE owner authorization request: GRIDLOCK and FIREBREAK recovery (NOT AUTHORIZED, NOT RECORDED, NOT HOST-FROZEN)", "",
         f"Generated by `tools/wildfire/gen_campaign_g.py` from `results/wildfire/gridlock/frozen-plans.json` (SHA-256 `{manifest_sha}`); `tests/wildfire/test_campaign_g.py` fails when any plan id, SHA-256, "
         "window or budget in this text differs from the manifest. Nothing here authorizes any GPU use. Plan identities are in `results/wildfire/gridlock/frozen-identities.json` and `results/campaign-g/*.sha256`.", "",
         "## What is asked", "",
         f"{len(wins)} independent maintenance windows on esnixi, each with an **absolute maximum outage of {CAP_S:,} s**. Each window stops `inkling2-rtx.service` once, runs its plans under the unchanged controller "
         f"and restores and verifies production on any end. **Each authorization is single-use and binds one plan id and one plan hash.** A plan is admitted only when its full budget plus the {res} s restoration reserve "
         f"(and the {m['windows'][0]['start_margin_s']} s start margin) fits before the deadline; otherwise it is deferred and its authorization is not consumed.", "",
         "| Window | Plans (id, plan SHA-256 of the recipe) | Estimated outage | Worst-case outage incl. reserve | Slack to cap | Run root |", "|---|---|---:|---:|---:|---|"]
    for w in wins:
        cells = "<br>".join(f"{p['gate']} `{p['experiment_id']}` `{p['spec_sha256'][:16]}...` ({fmt(p['admission_total_s'])} s)" for p in plans if p["window"] == w["index"])
        o.append(f"| {w['index']} | {cells} | {fmt(w['expected_s'] + res)} s | {fmt(w['core_worst_case_admission_s'])} s | {fmt(w['core_slack_s'])} s | `{w['run_root']}` |")
    o += ["", "Estimated outage = expected step time (half of each worst-case timeout, an assumption until a window measures it) + freeze + the 210 s reserve. Worst-case outage = the sum of the plans' full admission budgets "
          f"+ {fmt(m['windows'][0]['restoration_reserve_s'])} s restoration reserve + {m['windows'][0]['start_margin_s']} s start margin, which is below the {CAP_S:,} s cap by the slack shown.", "",
          "## Plan-to-window table", "", "| Plan | Plan id | Window | Cells (steps) | Admission | Spec SHA-256 (full) |", "|---|---|---:|---:|---:|---|"]
    for p in plans:
        o.append(f"| {p['gate']} | `{p['experiment_id']}` | {p['window']} | {len(p['steps'])} | {fmt(p['admission_total_s'])} s | `{p['spec_sha256']}` |")
    o += ["", f"Manifest SHA-256: `{manifest_sha}`.", "", "## Campaign F window 2 (DFlash2 performance gates) stays held", "",
          "The DFlash2 performance gates (Campaign F window 2: F-03 and F-04; not one of the numbered windows above) were never authorized and are **held**. Nothing here contains a DFlash2 performance cell. They need a complete NumPy replay and a "
          "`proceed` verdict from G-02 first, and a new request.", "",
          "## GPU-only contracts", "",
          "A CPU check cannot establish the contracts below. Each has a short diagnostic gate that must pass first on the GPU, inside a plan above:", ""]
    for g in m["gpu_only_contracts"]:
        o.append(f"- **{g['id']}**: {g['contract']}. Gate: {g['gate_cell']}.")
    o += ["", "## Restoration checks after every window", "",
          f"1. `inkling2-rtx.service` active, ExecStart identity `{ids['production_execstart_identity']}`, holding the GPU lease (`5090.lock`).",
          "2. The GPU query exits 0 and shows only production's process.", "3. `/v1/models` answers and a chat completion works.", "4. No experimental process and no armed window remains.", "",
          "The window helper that runs these plans must pass `preflight.check_restoration_helper` (it waits for `LAUNCHED`, waits for the window to end, then asserts every check above including the ExecStart identity; Campaign F's "
          "helper printed the identity without asserting it and ran its first check before launch). No helper is shipped with this request: staging binds identities after the owner reads it.", "",
          "## Fixed identities", "", "| | |", "|---|---|"]
    for k, v in ids["engines"].items():
        o.append(f"| Engine {k}: {v['what']} | `{v['out']}`, `bin/basalt` SHA-256 `{v['bin_sha256'][:8]}...` |")
    o += [f"| Pack R0 | SHA-256 `{ids['pack_sha256'][:8]}...`, {ids['pack_bytes']:,} B (unchanged) |", f"| Pack R0D | SHA-256 `{ids['pack_dflash2_sha256'][:8]}...`, {ids['pack_dflash2_bytes']:,} B (unchanged) |", "",
          "## Not authorized", "",
          "Any GPU use outside these plans; a second run of any plan; production promotion of any candidate; changes to Inkling, its unit, files or routing, the driver, NixOS, OmniRoute, profiling permissions; "
          "any production benchmark of Inkling (prepared in `docs/FOXFIRE_INKLING_MATCHED_DESIGN.md`, needs its own request); publishing. Target weights never change.", ""]
    return "\n".join(o)
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="exit 1 when any committed output differs from what the generator produces")
    a = ap.parse_args(argv)
    m = make(write=not a.check)
    text = json.dumps(m, indent=1, sort_keys=True) + "\n"
    msha = sha(text)
    ident_text = json.dumps(identities(m, msha), indent=1, sort_keys=True) + "\n"
    outs = {MANIFEST: text, IDENTITIES: ident_text, REQUEST_DOC: render_request(m, msha)}
    outs.update({SHA_DIR / k: v for k, v in sha_files(m, msha, sha(ident_text)).items()})
    if a.check:
        bad = [str(p.relative_to(ROOT)) for p, t in outs.items() if not p.exists() or p.read_text() != t]
        bad += [f"{OUT_DIR.relative_to(ROOT)}/{n}" for n in sorted(set(f.name for f in OUT_DIR.glob('*.yaml')) ^ {f"{p['experiment_id']}.yaml" for p in m['plans']})]
        print("differs:", bad) if bad else print("campaign G outputs are current")
        return 1 if bad else 0
    for p, t in outs.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    print(f"wrote {MANIFEST.relative_to(ROOT)}: {len(m['plans'])} plans in {len(m['windows'])} windows; manifest sha256 {msha}")
    for w in m["windows"]:
        print(f"  window {w['index']}: {w['gates']} worst-case admission {w['core_worst_case_admission_s']} s of {CAP_S} s (slack {w['core_slack_s']} s)")
    return 0
if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""FOXFIRE Campaign H: the smallest independently frozen GPU plans for the concurrency transition, the DFlash 2 diagnostics and the corrected MTP measurements. Deterministic; CPU only; records no
authorization and runs nothing. Writes recipes/foxfire/wildfire/campaign-h/<id>.yaml, results/wildfire/gridlock-h/{frozen-plans,frozen-identities}.json and results/campaign-h/*.sha256.
The plan schema, controller, step wrapper and the Campaign F/G machinery are imported unchanged (gen_campaign_f.py); campaign.py (d37f3add...), qwen4-campaign.sh and qwen4-window.sh are not touched.
Plans (one experiment id, one single-use authorization, one run root each); cells come from gen_gridlock_cells_h.py:
  H-01 instrumentation validation   H-02 DFlash 2 loader and natural-proposal gate   H-03 first-draft capture   H-04 concurrency s0 at 1/2/4 (+ bounded Nsight pair)
  H-05 concurrency MTP 2 at 1/2/4   H-06 corrected 8K MTP (+ nvfp4 precision pair)   H-07 corrected 128K MTP   H-08 level-6 confirmation
Window decision (owner, this workflow: a homelab with no user load, outages do not matter): ONE continuous window holds every plan, as Campaign G's single-session input did. The outage ceiling is
the owner's absolute 11,200 s (re-freeze approval): the sum of the plans' full admission budgets plus the 210 s restoration reserve and 30 s start margin must fit inside it (asserted, not derived with
a margin). The controller admits each plan only when its own full budget plus the reserve still fits before that deadline, exactly as before; the plans stay separately authorized, single-use and
independently hashed, and the order inside the window is the priority order (instrumentation qualification, DFlash 2, concurrency 1 -> 2 then 4, corrected MTP, level 6 last).
Before any plan is written, preflight.py certifies every cell and the manifest (cli_conformance.gate with preflight_cells and manifest)."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import pathlib
import subprocess
import sys
import yaml
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_gridlock_cells_h as ghc  # noqa: E402   (registers engine UPGL in the Campaign F globals before they are read below)
import gen_campaign_f as gfc  # noqa: E402
import campaign as cp  # noqa: E402
import cli_conformance as cc  # noqa: E402
import gen_campaign_specs as gcs  # noqa: E402
import gen_campaign_r as gcr  # noqa: E402
import gen_f_cells as gf  # noqa: E402
import o2_cells  # noqa: E402
import partition as part  # noqa: E402
import preflight  # noqa: E402
CAMPAIGN_ID = "foxfire-gridlock-h-v1"
OUT_DIR = ROOT / "recipes" / "foxfire" / "wildfire" / "campaign-h"
RES_DIR = ROOT / "results" / "wildfire" / "gridlock-h"
MANIFEST = RES_DIR / "frozen-plans.json"
IDENTITIES = RES_DIR / "frozen-identities.json"
SHA_DIR = ROOT / "results" / "campaign-h"
LEDGER = ROOT / "docs" / "QUANTIZATION_EXECUTION_LEDGER.md"
G_CAP_S = gfc.CAP_S                      # Campaign G's per-window cap (2,700 s); Campaign H does not use it
OWNER_CEILING_S = 11200                  # the owner's absolute outage ceiling for the one window (re-freeze approval); never raised by this generator
PID = {"H-01": "h-01-instrumentation-validation-v1", "H-02": "h-02-dflash2-natural-gate-v1", "H-03": "h-03-first-draft-capture-v1", "H-04": "h-04-concurrency-s0-v1",
       "H-05": "h-05-concurrency-mtp2-v1", "H-06": "h-06-mtp-8k-corrected-v1", "H-07": "h-07-mtp-128k-corrected-v1", "H-08": "h-08-level6-confirmation-v1"}
PLAN_ORDER = list(PID)
HOST_VARS_H = ghc.host_vars_h()
BY_PLAN = ghc.cells_by_plan()
CELLS = {c["id"]: c for cs in BY_PLAN.values() for c in cs}
assert len(CELLS) == sum(len(v) for v in BY_PLAN.values()) and set(BY_PLAN) == set(PID)
_errs = [e for c in CELLS.values() for e in o2_cells.validate_cell(c, set(gfc.IDENT["engines"])) if "mode 'cpu'" not in e]
assert not _errs, _errs
PLAN_DOC = {
    "H-01": ("Scheduler instrumentation validation on UPGL (engine UPGL 19c488ac, series upstream-gridlock): MTP 2, four greedy coding tasks, three fresh servers: instrumentation off (variables unset), host-side categories on, "
             "expert counters on (perturbing); then the verdict step writes verdict.json, which gates every later instrumented throughput.",
             "the off arm is the control of both on arms (same binary, flags and tasks).",
             ["every step exits 0", "events files end with an `end` record without drops", "verdict.json: host-on tokens, proposal content and width histogram equal, throughput ratio >= 0.97; expert-on token ids equal; "
              "instrumented_throughput_qualified false makes every later instrumented cell diagnostic_only"]),
    "H-02": ("Corrected DFlash 2 loader and proposal gate (BF16, R0D, UPGL): prompt lookup off, no forced proposal, four sequential coding tasks, reasons log and the batched-round proposal log on; "
             "a reconcile step ties proposals, accepted drafts, prompt lookup, committed and delivered tokens and the EOS truncation together.",
             "the provenance and serve-check steps are the controls of the arm.",
             ["BF16 loads and dispatches (engine log)", ">= 3 natural dflash2 windows with nonzero proposals and verifier consumption", "reasons log holds a record for every drafter decision (opportunity floor 24 draft calls)",
              "reconcile.json passes: no lookup window, committed = accepted + windows, delivered = counted tokens, EOS truncation within its bound"]),
    "H-03": ("Corrected first-draft capture: capture and CPU pool on, explicit --expert-cache 10240, context 4096, residency lines required, first four draft calls dumped; a VRAM step measures the step's allocation changes and minimum free VRAM.",
             "the provenance and serve-check steps; the dump is read offline by the independent NumPy replay.",
             ["residency lines present and equal; no verifier-tier refusal", "dump holds four draft calls", "vram.json: baseline, allocation changes, peak used and minimum free VRAM >= the 1,024 MiB reserve",
              "offline replay complete before any PROCEED/REPAIR/INCONCLUSIVE verdict"]),
    "H-04": ("Concurrency transition without speculation: 1, 2 and 4 matched sessions (fp16 KV, 8,192 context, 512 tokens, 10,240-slot residency). Sweeps: expert counters, host-side events (one server through 1 -> 2 -> 4) and the "
             "uninstrumented off control. Per level a matched trio on the host-side arm: the unprofiled control, a bounded graph-level Nsight Systems cell (timing) and, at levels 1 and 2, a node-level cell (kernel names inside the graphs: "
             "dispatch families). A label step reads the H-01 verdict.", "the off sweep is the throughput control; each unprofiled control is the control of its profiled cells.",
             ["every request counts_valid with its server done line", "decode-overlap >= 0.80 at levels 2 and 4", "profiled/unprofiled ratio decides quantitative versus diagnostic_only (0.80); node-level cells are diagnostic_only by declaration",
              "labels.json written; an H-01 failure gives diagnostic_only for every instrumented cell"]),
    "H-05": ("Concurrency transition with MTP 2: the same cells as H-04; the node-level pass also runs at level 4 (12 packed rows, above the 8-row boundary of the fused GDN recurrence and the screened head).",
             "H-04 (same engine, workload and levels, speculation off).", ["as H-04"]),
    "H-06": ("Corrected 8K MTP 2 on workloads-v2 (fp16 KV, as Campaign G) and the precision-matched pair at nvfp4 KV (s0 and MTP 2). 8K s0 at fp16 is recovered offline (Stage A), not rerun.",
             "s0 nvfp4 is the control of MTP 2 nvfp4; the recovered Campaign G s0 fp16 figures are the control of MTP 2 fp16.", ["every request counts_valid and workload-valid; decode rates from the server's done lines (done gate pass)"]),
    "H-07": ("Corrected 128K MTP 2 (nvfp4 KV) on novel_code, debugging and repo_copy. 128K s0 is recovered offline (Stage A).", "the recovered Campaign G 128K s0 figures (same KV precision).",
             ["every request counts_valid and workload-valid; the 128K peak is recorded"]),
    "H-08": ("Level 6 confirmation of the concurrency transition: s0 and MTP 2, host events arm, same matched workload; a compare step applies the numeric criterion against the unprofiled host-side controls of H-04/H-05 at levels 1, 2 and 4.",
             "the unprofiled host-side controls of H-04 and H-05 (levels 1, 2, 4) are the lower-concurrency reference.",
             ["as H-04", "compare.json verdict per arm: plateau_confirmed (0.90 <= aggregate(6)/aggregate(4) <= 1.10 and 0.90 <= aggregate(4)/aggregate(2) <= 1.10), plateau_contradicted_scaling (>= 1.25), "
              "plateau_contradicted_decline (< 0.90) or inconclusive; label qualified only with a passing H-01 verdict"]),
}
PLAN_DEFS = [{"gate": g, "id": PID[g], "group": "diagnosis" if g in ("H-01", "H-02", "H-03") else "gridlock", "depends_on": None, "desc": PLAN_DOC[g][0], "control": PLAN_DOC[g][1],
              "acceptance": PLAN_DOC[g][2], "cells": [c["id"] for c in BY_PLAN[g]], "feat": "FOXFIRE-" + g} for g in PLAN_ORDER]
# ---------------------------------------------------------------- steps (Campaign F's step wrapper over this campaign's cells; identical to gen_campaign_g.build_spec)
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
            "tools/wildfire/preflight.py", "tools/wildfire/dflash2_repr_check.py", "tools/wildfire/gridlock_trace.py", "tools/wildfire/agent_load.py", "tools/wildfire/sched_events.py",
            "tools/wildfire/dflash2_zero_proposals.py", "tools/wildfire/dflash2_oracle.py", "tools/wildfire/runtime_gates.py"]
    ins = [{"kind": "file", "path": p} for p in paths + [x for x in code if x not in paths]]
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
RUN_ROOT = f"{gcs.HOST_RUNS}/ch-w1-r1"
def precompute(spec_: dict, rr: str) -> str:
    saved = dict(gcs.HOST_VARS)
    gcs.HOST_VARS.update(HOST_VARS_H)
    try:
        return gcs.precompute(spec_, "control", rr)
    finally:
        gcs.HOST_VARS.clear()
        gcs.HOST_VARS.update(saved)
def window_cap(total_admission_s: float) -> int:
    """The single window's outage cap: the owner's absolute ceiling. Every plan's full admission + the restoration reserve and start margin must fit inside it (ValueError otherwise)."""
    need = total_admission_s + gfc.reserve_s()
    if need > OWNER_CEILING_S:
        raise ValueError(f"worst case {need} s (admissions {total_admission_s} + reserve and start margin {gfc.reserve_s()}) exceeds the owner's {OWNER_CEILING_S} s ceiling")
    return OWNER_CEILING_S
LEDGER_BASE = "fa1f797"      # the last commit before Campaign H's ledger entries; the manifest binds that prefix, so appending later entries never changes the manifest
def ledger_state() -> dict:
    b = subprocess.run(["git", "-C", str(ROOT), "show", f"{LEDGER_BASE}:docs/QUANTIZATION_EXECUTION_LEDGER.md"], check=True, capture_output=True).stdout
    return {"base_commit": LEDGER_BASE, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(),
            "note": "the generator never opens the ledger for writing; the ledger at base_commit must be a byte prefix of the current ledger (tested): append-only"}
DECISIONS = [
    {"id": "single-window", "decision": "all eight plans share one continuous window with the owner's absolute 11,200 s ceiling (see windows[0].cap_s)",
     "evidence": "owner instruction in this workflow: homelab, no user load, outages do not matter, group everything into a single window (Campaign G's cg-all-input.json is the precedent). "
                 "Authorizations stay single-use per plan and per host plan_sha256; the controller still admits a plan only when its full budget plus the 210 s reserve fits before the deadline"},
    {"id": "priority-order", "decision": "order inside the window: H-01, H-02, H-03, H-04, H-05, H-06, H-07, H-08",
     "evidence": "owner re-freeze directive section 3: instrumentation qualification, DFlash 2 natural proposals and first-draft capture, the 1 -> 2 transition, concurrency 4, corrected 8K/128K MTP, six sessions last. Inside H-04/H-05 the "
                 "level-1 and level-2 cells run before level 4. The worst case fits the ceiling with every plan, so no plan is dropped; if a plan ran long the controller would defer the LAST plans first"},
    {"id": "h01-gates-later-instrumented-throughput", "decision": "an H-01 failure automatically labels every later instrumented throughput diagnostic_only",
     "evidence": "H-01's last step writes verdict.json (h_evidence.py h01-verdict); the last step of H-04, H-05 and H-08 reads it (h_evidence.py classify / h08-compare) and fails closed: a missing or failing verdict gives diagnostic_only. "
                 "No controller change: the labels are written by CPU steps inside the frozen plans"},
    {"id": "trace-interval-from-measured-load-time", "decision": "Nsight cells start collecting 40 s after launch for 10 s, one level per cell, with a matched unprofiled control",
     "evidence": "Campaign G's gl-a-s0-up gpu.jsonl: weights resident at 4 s and first decode at about 10 s; the Campaign H plan's 80 s delay would have missed a level-2 burst train that ends near 60 s"},
    {"id": "matched-concurrency-prompts", "decision": "concurrency cells use the short decode prompts (pattern conc), not 8K prompts",
     "evidence": "an 8K prompt prefills in 2.5 s (Campaign G server line, 3,021 tok/s) and 512 tokens decode in about 1.7 s: sessions of an 8K burst cannot overlap their decode-active intervals"},
    {"id": "no-rerun-of-recoverable-evidence", "decision": "8K and 128K s0 and the GL-A/GL-B corrected accounting are not rerun", "evidence": "recovered offline in Stage A (analysis correction 1)"},
    {"id": "dflash2-performance-held", "decision": "no DFlash 2 performance plan (F-03/F-04) exists in this campaign", "evidence": "needs a PROCEED from H-02/H-03 first and a new request"},
    {"id": "gpu-only-contracts", "decision": "contracts that no CPU check can establish are listed with their gates", "evidence": "preflight.GPU_ONLY_CONTRACTS; runtime_gates CAMPAIGN_H_GATES"},
]
def make(write: bool = False, out_dir: pathlib.Path = OUT_DIR) -> dict:
    plans = []
    for defn in PLAN_DEFS:
        s, exp, meta = strip_private(build_spec(defn))
        plans.append({"defn": defn, "spec": s, "expected": exp, "meta": meta})
    for p in plans:
        est, adm, ports = gfc.admission_of(p["spec"])
        p.update(estimate_s=est, admission_total_s=adm, ports=ports, window=1)
    total_adm = sum(p["admission_total_s"] for p in plans)
    cap = window_cap(total_adm)
    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        for old in out_dir.glob("*.yaml"):
            old.unlink()
    records = []
    for order, p in enumerate(plans, 1):
        defn, s = p["defn"], p["spec"]
        rr = RUN_ROOT
        path = out_dir / f"{s['id']}.yaml"
        text = (f"# FOXFIRE Campaign H plan {s['id']} (plan {defn['gate']}, window 1). Prepared only: needs its own scoped authorization for its exact host plan hash.\n"
                "# Generated by tools/wildfire/gen_campaign_h.py. Do not edit.\n" + yaml.safe_dump(s, sort_keys=False, width=200))
        if write:
            path.write_text(text)
        reloaded = yaml.safe_load(text)
        engines = sorted({m["engine"] for m in p["meta"] if m["engine"]})
        records.append({"order": order, "gate": defn["gate"], "group": defn["group"], "depends_on": None, "independent": True, "requested": True, "experiment_id": s["id"], "feat": defn["feat"],
                        "authorization_step": s["authorization_step"], "single_use": True, "engine_role": "control", "spec_path": f"recipes/foxfire/wildfire/campaign-h/{s['id']}.yaml",
                        "spec_sha256": cp.spec_canonical_sha256(reloaded), "plan_sha256_precomputed": precompute(reloaded, rr), "plan_sha256": None, "window": 1, "run_root": rr,
                        "run_dir": f"{rr}/executor-{s['id']}", "estimate_s": p["estimate_s"], "admission_total_s": p["admission_total_s"],
                        "expected_s": round(sum(p["expected"]) + gcr.MEASURED["freeze_s_approx"] + 5, 1), "steps": [c["id"] for c in s["commands"]],
                        "step_timeouts_s": {c["id"]: c["timeout_s"] for c in s["commands"]},
                        "cells": [gfc.cell_record(c, CELLS.get(m["cell"]) if m["cell"] else None, m) for c, m in zip(s["commands"], p["meta"])], "control": defn["control"], "acceptance": defn["acceptance"],
                        "memory": dict(gcs.MEMORY), "ports": p["ports"], "required_evidence": cp.required_evidence(reloaded),
                        "pack_variables": sorted({v for v in ("FOXFIRE_PACK", "FOXFIRE_PACK_DFLASH2") if v in s["variables"]}), "split_from": None,
                        "engine": {"role": "control", **{k: gcs.ENGINES["control"][k] for k in ("flake_output", "out", "built")}}, "also_uses_engines": engines})
    b = part.Budgets()
    adm = sum(r["admission_total_s"] for r in records) + gfc.reserve_s()
    window = {"index": 1, "group": "+".join(sorted({r["group"] for r in records})), "plans": [r["experiment_id"] for r in records], "gates": [r["gate"] for r in records],
              "plan_s": sum(r["estimate_s"] for r in records), "overhead_s": b.overhead_s, "total_s": cap, "cap_s": cap, "exceeds_cap": False, "max_outage_s": cap, "run_root": RUN_ROOT,
              "semantics": "total_s is the absolute outage cap of the one window; a plan whose full admission budget no longer fits is not started (deferred, authorization unconsumed)",
              "core_plans": [r["experiment_id"] for r in records], "core_worst_case_admission_s": round(adm, 1), "core_slack_s": round(cap - adm, 1),
              "restoration_reserve_s": b.restore_s + b.kill_grace_s, "start_margin_s": gfc.go.START_MARGIN_S,
              "expected_s": round(sum(r["expected_s"] for r in records) + 15, 1), "cap_basis": f"the owner's absolute ceiling of {OWNER_CEILING_S:,} s; the sum of full admissions + reserve + start margin must fit inside it"}
    used = sorted({e for r in records for e in r["also_uses_engines"]} | {"A"})
    ident = ghc.gcf.IDENT
    identity = {"pack_sha256": ident["pack"]["r0"]["sha256"], "pack_bytes": ident["pack"]["r0"]["bytes"], "pack_dflash2_sha256": ident["pack"]["r0_dflash2"]["sha256"],
                "pack_dflash2_bytes": ident["pack"]["r0_dflash2"]["bytes"], "pack_dflash2_host_path": gfc.PACK_R0D, "new_pack": None, "production_execstart_identity": preflight.PROD_IDENTITY,
                "engines": {k: {"variable_suffix": gfc.SUFFIX[k], "out": gfc.engine_out(k), "bin_sha256": ident["engines"][k]["bin_sha256"], "what": gfc.LABEL[k], "closure_manifest": gfc.CLOSURE[k],
                                "requested": k in used} for k in sorted(gfc.SUFFIX) if k in used}}
    m = {"schema": 1, "campaign_id": CAMPAIGN_ID, "base_campaign": "foxfire-gridlock-g-v1", "precomputed": True, "host_frozen": False, "host": gcr.HOST,
         "cap": {"default_s": G_CAP_S, "used_s": cap, "owner_may_change": True, "basis": "owner: homelab, no user load; one continuous window; absolute ceiling approved at re-freeze (" + window["cap_basis"] + ")"},
         "budgets": {"stop_s": b.stop_s, "gpu_free_s": b.gpu_free_s, "kill_grace_s": b.kill_grace_s, "restore_s": b.restore_s, "overhead_s": b.overhead_s, "freeze_s": gfc.FREEZE_S,
                     "plan_release_s": gfc.RELEASE_S, "max_window_s": part.MAX_WINDOW_S, "exec_allowance_s": cp.EXEC_ALLOWANCE_S, "admission_s": gf.ADMISSION_S, "reserve_s": preflight.RESERVE_S,
                     "estimate": "step timeout = the cell's worst_s; est_s = half of worst_s is an ASSUMPTION until a window measures it"},
         "identity": identity, "decisions": DECISIONS, "ledger_untouched": ledger_state(), "gpu_only_contracts": preflight.GPU_ONLY_CONTRACTS, "campaign_h_gates": list(__import__("runtime_gates").CAMPAIGN_H_GATES),
         "dflash2_performance_window": "HELD (Campaign F window 2: F-03, F-04); not planned here", "host_python": gcs.HOST_PYTHON, "host_vars": dict(sorted(HOST_VARS_H.items())),
         "plans": records, "windows": [window]}
    cells = [CELLS[c] for r in records for c in r["steps"] if c in CELLS]
    m["preflight"] = cc.gate({p["spec"]["id"]: p["spec"] for p in plans}, {v: k for k, v in gfc.SUFFIX.items()}, gfc.IDENT, preflight_cells=cells, manifest=m)      # raises: no freeze on a defect
    return m
def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
def identities(m: dict, manifest_sha: str) -> dict:
    return {"schema": "foxfire-frozen-identities-v1", "campaign_id": m["campaign_id"], "manifest": "results/wildfire/gridlock-h/frozen-plans.json", "manifest_sha256": manifest_sha,
            "plans": {p["experiment_id"]: {"gate": p["gate"], "window": p["window"], "spec_path": p["spec_path"], "spec_sha256": p["spec_sha256"], "plan_sha256_precomputed": p["plan_sha256_precomputed"],
                                           "admission_total_s": p["admission_total_s"], "authorization_step": p["authorization_step"]} for p in m["plans"]},
            "note": "plan_sha256_precomputed is the plan hash computed from the recipe without reading the host inputs; the host-frozen plan_sha256 is bound at staging. The ledger is append-only."}
def sha_files(m: dict, manifest_sha: str, ident_sha: str) -> dict[str, str]:
    out = {"frozen-plans.json.sha256": f"{manifest_sha}  results/wildfire/gridlock-h/frozen-plans.json\n", "frozen-identities.json.sha256": f"{ident_sha}  results/wildfire/gridlock-h/frozen-identities.json\n"}
    out["plans.sha256"] = "".join(f"{p['spec_sha256']}  {p['spec_path']}\n" for p in m["plans"])
    return out
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="exit 1 when any committed output differs from what the generator produces")
    a = ap.parse_args(argv)
    m = make(write=not a.check)
    text = json.dumps(m, indent=1, sort_keys=True) + "\n"
    msha = sha(text)
    ident_text = json.dumps(identities(m, msha), indent=1, sort_keys=True) + "\n"
    outs = {MANIFEST: text, IDENTITIES: ident_text}
    outs.update({SHA_DIR / k: v for k, v in sha_files(m, msha, sha(ident_text)).items()})
    cells_doc = ghc.OUT
    outs[cells_doc] = json.dumps(ghc.document(), indent=1) + "\n"
    if a.check:
        bad = [str(p.relative_to(ROOT)) for p, t in outs.items() if not p.exists() or p.read_text() != t]
        bad += [f"{OUT_DIR.relative_to(ROOT)}/{n}" for n in sorted(set(f.name for f in OUT_DIR.glob('*.yaml')) ^ {f"{p['experiment_id']}.yaml" for p in m['plans']})]
        print("differs:", bad) if bad else print("campaign H outputs are current")
        return 1 if bad else 0
    for p, t in outs.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    print(f"wrote {MANIFEST.relative_to(ROOT)}: {len(m['plans'])} plans in {len(m['windows'])} window; manifest sha256 {msha}")
    for w in m["windows"]:
        print(f"  window {w['index']}: {w['gates']} worst-case admission {w['core_worst_case_admission_s']} s of cap {w['cap_s']} s (slack {w['core_slack_s']} s)")
    return 0
if __name__ == "__main__":
    sys.exit(main())

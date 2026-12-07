#!/usr/bin/env python3
"""WILDFIRE II section 11: freeze the independently authorizable plans A, B, C, D (BF16 and NVFP4) and E as campaign.py manifests. Deterministic; CPU only; records no authorization, runs nothing.
  gen_wildfire2_campaign.py [--check]
Writes, per plan group G in {a, b, c, d1, d2, e}: recipes/foxfire/wildfire/wildfire2/<plan id>.yaml, results/wildfire/wildfire2/frozen/<G>-frozen-plans.json (CPU manifest, host_frozen false) and
results/wildfire/wildfire2/frozen/identities.json. The host-frozen manifests (plan_sha256 filled by `campaign.py freeze` on esnixi) are recorded separately by the staging step.
The cells come unchanged from plan-{a,b,c,d1,d2,e}-cells.json (the earlier loops); this module only partitions them into plans and windows. Rules:
  - one plan = one experiment id = one single-use authorization = one window (so each stage can be authorized, run and refused on its own; the owner may batch consecutive authorizations);
  - the plans of a group share the group's run root, so a later plan (D3) can read an earlier plan's outputs under the same root;
  - every window's cap is explicit: cap_s = the plan's worst-case admission + the 210 s restoration reserve and the 30 s start margin, rounded up to 100 s, validated 300 <= cap_s <= 7,200
    (MAX_WINDOW); the v2 launcher takes it as `--max-window cap_s`, never from the environment;
  - the engines are the frozen identities (A 2a4a5a79, UP 91d60ed1, UP135 e631ccfc, UPGL 19c488ac) and the new identity UPW2 910e21da; packs R0 6dd4272a and R0D 7782d445 are unchanged;
  - `wf2e-select` (the chunk selector, CPU only, joins the 32K and 128K summaries of two windows) is not a frozen step: it runs offline on the pulled evidence."""
from __future__ import annotations
import argparse
import ast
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
import gen_wildfire2_a as ga  # noqa: E402
import gen_wildfire2_b as gb  # noqa: E402
import gen_wildfire2_c as gcc  # noqa: E402
import gen_wildfire2_d as gd  # noqa: E402
import gen_wildfire2_e as ge  # noqa: E402
import gen_gridlock_cells_h as ghc  # noqa: E402
import gen_campaign_f as gfc  # noqa: E402
import gen_campaign_r as gcr  # noqa: E402
import gen_campaign_specs as gcs  # noqa: E402
import campaign as cp  # noqa: E402
import cli_conformance as cc  # noqa: E402
import partition as part  # noqa: E402
import preflight  # noqa: E402
import wildfire2_engine as w2e  # noqa: E402
import o2_cells  # noqa: E402
# ---------------------------------------------------------------- UP135 (an existing build, Campaign O): registered additively for plan E2
UP135 = {"key": "UP135", "suffix": "_UP135", "store_path": "/nix/store/75np072xir82yxc096nkr86yiqi6wpa4-basalt-qwen4-upstream-assimilation-cuda135-0.6.2",
         "bin_sha256": "e631ccfc2bc4c582756eba25134b059956dcdbfc5cf1c6838f3dd4159c470e79", "closure_manifest": "results/wildfire/closure/upstream-cuda135-closure-manifest.txt"}
gfc.SUFFIX.setdefault("UP135", UP135["suffix"])
gfc.CLOSURE.setdefault("UP135", UP135["closure_manifest"])
gfc.LABEL.setdefault("UP135", "UP source and series built with CUDA 13.5 (Campaign O candidate; existing build, no rebuild)")
assert gfc.IDENT["engines"]["UP135"]["bin_sha256"] == UP135["bin_sha256"] and gfc.IDENT["engines"]["UP135"]["store_path"] == UP135["store_path"]
OUT_RECIPES = ROOT / "recipes" / "foxfire" / "wildfire" / "wildfire2"
OUT_RES = ROOT / "results" / "wildfire" / "wildfire2" / "frozen"
IDENTITIES = OUT_RES / "identities.json"
MAX_WINDOW_S = part.MAX_WINDOW_S
FLOOR_S = 300
HOST_LEDGER_SHA = "75eaf7e04919bb4bcdb0c9430265486f465b0dcce5b200f7fed75b34785c5282"
BASE_COMMIT = "ba19013"
# Campaign H measured durations (docs/CAMPAIGN_H_RESULTS.md section 4), the analogs of the estimates
H_MEASURED = {"H-01": 78.4, "H-02": 85.6, "H-03": 80.5, "H-04": 227.9, "H-05": 221.8, "H-06": 124.3, "H-07": 158.6, "H-08": 88.1}
H_TOTAL_USED_S, H_TOTAL_ADMITTED_S = 1065, 10814
H_ADMITTED = {"H-01": 1118.0, "H-02": 668.0, "H-03": 638.0, "H-04": 2808.0, "H-05": 2978.0, "H-06": 968.0, "H-07": 798.0, "H-08": 838.0}     # host manifest 1d31542c admission_total_s
assert round(sum(H_ADMITTED.values())) == H_TOTAL_ADMITTED_S and round(sum(H_MEASURED.values())) == H_TOTAL_USED_S
def h_ratio(gate: str) -> float:
    """Measured duration over admitted budget of one Campaign H plan (the calibration of this plan's estimate)."""
    return H_MEASURED[gate] / H_ADMITTED[gate]
def load(name: str) -> dict:
    return json.loads((ROOT / "results" / "wildfire" / "wildfire2" / name).read_text())
SRC = {"a": load("plan-a-cells.json"), "b": load("plan-b-cells.json"), "c": load("plan-c-cells.json"), "d1": load("plan-d1-cells.json"), "d2": load("plan-d2-cells.json"), "e": load("plan-e-cells.json")}
def by_ids(group: str, ids) -> list[dict]:
    allc = {c["id"]: c for c in SRC[group]["cells"]}
    return [allc[i] for i in ids]
def stage_cells(group: str, stage: str) -> list[dict]:
    return by_ids(group, SRC[group]["stages"][stage]["cells"])
# ---------------------------------------------------------------- plan definitions
STOP_COMMON = ["controller: a plan whose full admission budget plus the 210 s reserve no longer fits before the window deadline is not started (authorization unconsumed)",
               "any step exits non-zero: the harness records it and the plan ends (the executor does not continue past a failed step)",
               "production restoration is the watcher/deadman/verifier path of the window script; any restoration failure is RESTORE_FAILED and stops everything after it"]
def plans_a() -> list[dict]:
    a = SRC["a"]
    return [
        dict(gate="A1", id="wf2-a1-repro-c1-c2-v1", cells=a["stages"]["A1"]["cells"], mandatory=True, depends_on=[], h_gate="H-04", analog="H-04 concurrency bursts (227.9 s of 2,808 s admitted)",
             desc="Controlled Campaign G versus H concurrency reproduction, concurrency 1 and 2 first: M3 G workload x UP, M2 H workload x UP, M4 G workload x UPGL (instrumentation unset), fp16 KV, context 8192, speculation off, 3 repeats.",
             control="M0 (H x UPGL-off, H-04 off arm) and the G x UP anchor (nvfp4, 16384) are existing evidence and are not rerun.",
             stop=["a cell failing the done-line gate, the 0.80 overlap gate or clean shutdown is diagnostic_only; the plan continues with the next cell (independent servers)"] + STOP_COMMON,
             acceptance=["rule R21 = output tok/s at 2 over 1: scales >= 1.30, collapses < 0.60, between = unresolved (pre-registered in plan-a-cells.json)", "mean active decodes >= 0.95 x level at every level >= 2 burst"]),
        dict(gate="A2", id="wf2-a2-repro-c4-c6-v1", cells=a["stages"]["A2"]["cells"], mandatory=False, depends_on=["wf2-a1-repro-c1-c2-v1 verdict (rule R3)"], h_gate="H-04", analog="H-04 concurrency bursts at 1, 2, 4 (227.9 s of 2,808 s)",
             desc="Concurrency 4 and 6 of the three crossed cells (level 1 is the in-cell warm anchor). Conditional.", control="the level-1 and level-2 cells of A1", stop=STOP_COMMON,
             acceptance=["R(6/4) per cell against H's 1.29"]),
        dict(gate="A3", id="wf2-a3-repro-config-v1", cells=a["stages"]["A3"]["cells"], mandatory=False, depends_on=["wf2-a1-repro-c1-c2-v1 verdict (rule R1: M3 scales)"], h_gate="H-04", analog="H-04 concurrency bursts (227.9 s of 2,808 s)",
             desc="Splits the configuration step: G x UP at nvfp4/8192 and at fp16/16384, levels 1 and 2. Conditional.", control="M3 (fp16/8192) and the anchor (nvfp4/16384)", stop=STOP_COMMON,
             acceptance=["rule R4"])]
def plans_b() -> list[dict]:
    b = SRC["b"]
    pre = ["B0 (CPU, passed in this repository): tests/wildfire/test_profiler_lifecycle.py", "B0b (CPU only, on esnixi, run read-only before the window and recorded in the request): `nsys profile --duration=3 --kill=none -- sleep 20` leaves the process running and exports"]
    stop = ["a profiled cell whose profiler_lifecycle label is not qualified_eligible (server killed by the profiler, truncated cohort, missing clean shutdown or export) is diagnostic_only and yields no rate"] + STOP_COMMON
    return [
        dict(gate="B1", id="wf2-b1-gridlock-traces-h-config-v1", cells=b["stages"]["B1"]["cells"], mandatory=True, depends_on=pre, h_gate="H-04", est_basis="cells", analog="cell estimates from measured burst times (Campaign G/H) + server ready time + 90 s export per trace: the capture window forces >= 62 s of decode per cell, so the H-04 ratio (its traces ended early) would understate it",
             desc="One-to-two-session GPU timeline and node-level dispatch evidence at Campaign H's configuration (fp16, 8192): speculation off and MTP2, levels 1 and 2, each with an unprofiled control, a graph-level trace and a node-level trace.",
             control="the unprofiled control cell of each trace pair", stop=stop, acceptance=["lifecycle states startup_warmup, capture_start, active_decode, capture_stop, requests_complete, clean_shutdown, export", "profiled/unprofiled ratio >= 0.80 for a quantitative label"]),
        dict(gate="B2", id="wf2-b2-gridlock-traces-g-config-v1", cells=b["stages"]["B2"]["cells"], mandatory=False, depends_on=pre + ["wf2-a1-repro-c1-c2-v1 verdict (rule R1)"], h_gate="H-04", est_basis="cells", analog="cell estimates from measured burst times (Campaign G/H) + server ready time + 90 s export per trace",
             desc="The same traces at Campaign G's configuration (nvfp4, 16384), the plateau side, on UPGL. Run after A1 says whether the configuration step matters.", control="its unprofiled controls", stop=stop, acceptance=["as B1"]),
        dict(gate="B3", id="wf2-b3-gridlock-traces-level4-v1", cells=b["stages"]["B3"]["cells"], mandatory=False, depends_on=pre + ["wf2-b1-gridlock-traces-h-config-v1 completed"], h_gate="H-04", est_basis="cells", analog="cell estimates from measured burst times (Campaign G/H) + server ready time + 90 s export per trace",
             desc="Level 4 confirmation of the traces (never a reason to delay B1).", control="its unprofiled controls", stop=stop, acceptance=["as B1"])]
def plans_c() -> list[dict]:
    c = SRC["c"]
    return [dict(gate="C", id="wf2-c-proposal-reconcile-v1", cells=[x["id"] for x in c["cells"]], mandatory=True, depends_on=[], h_gate="H-02", analog="H-02 DFlash2 natural-proposal task run (85.6 s of 668 s)",
                 desc="DFlash2 proposal reconciliation: the smallest natural-proposal rerun (co-fizz, co-merge, co-wordfreq; BF16, R0D, UPW2) with the proposal identities on and off; per-request reconciliation and drafter equality.",
                 control="the identities-off arm (same binary, flags and tasks)", stop=["PROCEED only if wf2c-ids-on/off-upw2-repr, wf2c-requests and wf2c-compare all exit 0; otherwise D1 and D2 stay unexecuted (a finding, not a reason to rebuild R0D)"] + STOP_COMMON,
                 acceptance=c["gate"]["proceed_iff"])]
def plans_d(g: str) -> list[dict]:
    d = SRC[g]
    pid = d["plan_id"]
    allc = d["cells"]
    d3_ids = set(d["stages"]["D3"]["cells"])
    da_ids = [c["id"] for c in allc if c["id"] not in d3_ids]
    d3_ids_ordered = [c["id"] for c in allc if c["id"] in d3_ids]
    w = "BF16" if g == "d1" else "NVFP4"
    pre = [f"Plan C verdict PROCEED at /var/lib/foxfire/stage/wf2c-verdict.json", f"numerical qualification of the {w} weight representation = proceed ({d['preconditions']['numerical_qualification']}; exists now: {d['preconditions']['numerical_exists_now']})"]
    return [
        dict(gate=f"{g.upper()}-A", id=pid, cells=da_ids, mandatory=True, depends_on=pre, h_gate="H-06", analog="H-06 8K bench servers (124.3 s of 968 s)",
             desc=f"DFlash2 {w} performance qualification at 8K and 32K against direct decode and MTP2 on the seven workload classes (copy-heavy reported separately), plus graded task quality, end-to-end equivalence against the same target configuration and VRAM. Successor of the held F-03/F-04, new ids, no old authorization consumed.",
             control="direct decode and its reproducibility control arm; MTP2", stop=["the first step refuses the plan (exit 5) unless its preconditions hold; nothing else runs, the authorization is consumed only by a started plan"] + STOP_COMMON,
             acceptance=["spec_equivalence.py: speculative outputs equal direct decoding of the same target configuration (end to end), direct-control reproduces direct", "natural acceptance, committed tokens per round, throughput (canonical accounting), latency, task quality, VRAM"]),
        dict(gate=f"{g.upper()}-D3", id=pid.replace("-v1", "-128k-v1"), cells=d3_ids_ordered, mandatory=False, depends_on=[f"{pid} completed with the 8K and 32K equivalence and bench gates passing (the d3-gate step reads them under the shared run root)"], h_gate="H-07", analog="H-07 128K bench server (158.6 s of 798 s)",
             desc=f"128K stage of the {w} DFlash2 qualification, only after 8K and 32K correctness and performance are established.", control="direct decode and MTP2 at 128K", stop=["wf2*-d3-gate refuses (exit 5) unless the 8K and 32K gates passed"] + STOP_COMMON, acceptance=["as the 8K and 32K stage"])]
def plans_e(revision: str = "v1") -> list[dict]:
    """The four plans of E. `v1` is the frozen WILDFIRE II data (plan-e-cells.json); `v2` is the FLIGHTCHECK generator output (gen_wildfire2_e.doc("v2"): evidence paths from the runtime context)."""
    import runtime_context as rctx
    e = SRC["e"] if revision == "v1" else ge.doc(revision)
    pid = lambda stage: rctx.stage_plan_id(stage, revision)    # noqa: E731 - the one table of executed plan ids
    allc = e["cells"]
    cid = lambda c: c["id"]
    e_a = [c["id"] for c in allc if c.get("stage") == "E-A" or (c.get("stage") == "E-S" and "-32k-" in c["id"] and c["id"] != "wf2e-select")]
    e_b = [c["id"] for c in allc if c.get("stage") == "E-B" or (c.get("stage") == "E-S" and "-128k-" in c["id"])]
    e_c = [c["id"] for c in allc if c.get("stage") == "E-C"]
    e_2 = [c["id"] for c in allc if c.get("stage") == "E2"]
    stop = ["a cell with less than 1,024 MiB free VRAM or an allocation failure drops the larger chunks of its context (dropped, never shrunk)"] + STOP_COMMON
    return [
        dict(gate="E-A", id=pid("E-A"), cells=e_a, mandatory=True, depends_on=[], h_gate="H-07", analog="H-07 long-prompt bench server (158.6 s of 798 s)",
             desc="Native FP4 prefill chunk sweep at 32K (chunk only: 256 control, 1024, 2048, 4096, 8192) on UPGL, R0, nvfp4 KV, speculation off: prefill tok/s, TTFT, scratch and peak VRAM, expert displacement and restoration, decode interference, task quality.",
             control="chunk 256 (the Campaign H setting), same engine and prompts", stop=stop, acceptance=["see prefill_select.py gates: reserve, quality, P99 ratio 2.0"]),
        dict(gate="E-B", id=pid("E-B"), cells=e_b, mandatory=False, depends_on=[], h_gate="H-07", analog="H-07 128K bench server (158.6 s of 798 s; 128K prefill 38.1 s at chunk 256)",
             desc="The same chunk sweep at 128K (nvfp4 KV, --max-context 131072), chunks ascending.", control="chunk 256", stop=stop, acceptance=["as E-A"]),
        dict(gate="E-C", id=pid("E-C"), cells=e_c, mandatory=False, depends_on=[], h_gate="H-07", analog="H-07 (158.6 s of 798 s): the slowest measured ratio, for generate-mode prefill cells Campaign H did not run",
             desc="Nsight node-level dispatch traces at 16K for the five chunks (native FP4 versus MMQ) and token-agreement/task-quality cells at 32K and 128K.", control="chunk 256", stop=stop, acceptance=["native FP4 dispatch evidence per chunk; token agreement is diagnostic"]),
        dict(gate="E2", id=pid("E2"), cells=e_2, mandatory=False, depends_on=["offline chunk selection (prefill_select.py select over the E-A and E-B summaries) names 4096 or 8192"], h_gate="H-07", analog="H-07 (158.6 s of 798 s); Campaign O ran the same ABBA",
             desc="Toolchain only, at the one chunk E1 selects: UP (CUDA 13.3) against UP135 (CUDA 13.5, existing build), ABBA, never combined with a chunk change.", control="UP at the same chunk", stop=stop, acceptance=["ABBA prefill ms"])]
GROUPS = {
    "a": dict(campaign="foxfire-wildfire2-a-v1", title="Plan A: throughput-accounting and concurrency reproduction", plans=plans_a, engines=["UP", "UPGL"], packs=["R0"]),
    "b": dict(campaign="foxfire-wildfire2-b-v1", title="Plan B: missing GRIDLOCK trace coverage", plans=plans_b, engines=["UPGL"], packs=["R0"]),
    "c": dict(campaign="foxfire-wildfire2-c-v1", title="Plan C: DFlash2 proposal reconciliation", plans=plans_c, engines=["UPW2"], packs=["R0D"]),
    "d1": dict(campaign="foxfire-wildfire2-d1-v1", title="Plan D1: conditional DFlash2 performance qualification, BF16", plans=lambda: plans_d("d1"), engines=["UPW2"], packs=["R0D"]),
    "d2": dict(campaign="foxfire-wildfire2-d2-v1", title="Plan D2: conditional DFlash2 performance qualification, NVFP4", plans=lambda: plans_d("d2"), engines=["UPW2"], packs=["R0D"]),
    "e": dict(campaign="foxfire-wildfire2-e-v1", title="Plan E: long-context native FP4 prefill qualification", plans=plans_e, engines=["UPGL", "UP", "UP135"], packs=["R0"]),
}
def host_vars() -> dict[str, str]:
    v = dict(ghc.host_vars_h())
    v.update(w2e.host_vars())
    s, o = UP135["suffix"], UP135["store_path"]
    v.update({f"FOXFIRE_ENGINE_BIN{s}": o + "/bin/basalt", f"FOXFIRE_ENGINE_ROOT{s}": o, f"FOXFIRE_CLOSURE_MANIFEST{s}": f"{gcs.HOST_REPO}/{UP135['closure_manifest']}"})
    return v
HOST_VARS = host_vars()
# ---------------------------------------------------------------- code closure: every local module a hashed script imports is itself a hashed input
def local_closure(rel: str, seen: set[str] | None = None) -> set[str]:
    seen = set() if seen is None else seen
    p = ROOT / rel
    if rel in seen or not p.is_file() or p.suffix != ".py":
        return seen
    seen.add(rel)
    try:
        tree = ast.parse(p.read_text())
    except SyntaxError:
        return seen
    for n in ast.walk(tree):
        names = [a.name.split(".")[0] for a in n.names] if isinstance(n, ast.Import) else ([n.module.split(".")[0]] if isinstance(n, ast.ImportFrom) and n.module and n.level == 0 else [])
        for nm in names:
            q = f"tools/wildfire/{nm}.py"
            if (ROOT / q).is_file():
                local_closure(q, seen)
    return seen
SHARED_CODE = [gfc.HARNESS, "tools/wildfire/preflight.py", "tools/wildfire/throughput_accounting.py"]
def build_spec(defn: dict, cells: dict[str, dict]) -> dict:
    pid = defn["id"]
    cs = [cells[i] for i in defn["cells"]]
    engines: list[str] = []
    for c in cs:
        if c["engine_key"] not in engines:
            engines.append(c["engine_key"])
    steps = [gfc.version_step(k) for k in engines] + [gfc.cell_step(pid, c) for c in cs]
    used = set(gfc.re.findall(r"\$\{(FOXFIRE_[A-Z0-9_]+)\}", json.dumps([[s["argv"], s["env"]] for s in steps])))
    extra_vars: list[str] = []
    for k in engines:
        extra_vars += gfc.engine_vars(k)
    for v in sorted(used):
        if v not in gfc.gs.VARIABLES and v not in extra_vars:
            extra_vars.append(v)
    paths: list[str] = []
    for c in cs:
        for p in c["inputs"]:
            p = p if "/" in p else f"{gfc.OVERDRIVE2}/{p}"
            if p not in paths:
                paths.append(p)
    code = list(SHARED_CODE)
    for p in list(paths):
        if p.endswith(".py"):
            code += sorted(local_closure(p))
    for c in cs:
        for a in c["argv"]:
            if isinstance(a, str) and a.startswith("tools/wildfire/") and a.endswith(".py"):
                code += sorted(local_closure(a))
                if a not in paths:
                    paths.append(a)
    code = [x for x in dict.fromkeys(code) if x not in paths]
    ins = [{"kind": "file", "path": p} for p in paths + code]
    for c in cs:
        if "--tokens-file" in c["argv"]:
            p = c["argv"][c["argv"].index("--tokens-file") + 1]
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
def strip_private(s: dict, cells: dict[str, dict]):
    exp, meta = [], []
    for c in s["commands"]:
        exp.append(c.pop("_expected_s"))
        cid, eng = c.pop("_cell", None), c.pop("_engine", None)
        meta.append({"step": c["id"], "cell": cid, "engine": eng or (cells[cid]["engine_key"] if cid else None)})
    return s, exp, meta
def run_root(g: str) -> str:
    return f"{gcs.HOST_RUNS}/wf2{g}-r1"
def precompute(spec_: dict, rr: str) -> str:
    saved = dict(gcs.HOST_VARS)
    gcs.HOST_VARS.update(HOST_VARS)
    try:
        return gcs.precompute(spec_, "control", rr)
    finally:
        gcs.HOST_VARS.clear()
        gcs.HOST_VARS.update(saved)
def cap_for(adm_s: float) -> int:
    need = adm_s + gfc.reserve_s()
    cap = int(math.ceil(need / 100.0) * 100)
    if cap > MAX_WINDOW_S:
        raise ValueError(f"window needs {need} s, over MAX_WINDOW {MAX_WINDOW_S}")
    return max(cap, FLOOR_S)
def ledger_state() -> dict:
    b = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_COMMIT}:docs/QUANTIZATION_EXECUTION_LEDGER.md"], check=True, capture_output=True).stdout
    return {"base_commit": BASE_COMMIT, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(), "host_ledger_sha256_at_staging": HOST_LEDGER_SHA,
            "note": "append-only and never written by this workflow: the generator and the host staging read it and write nothing; the host ledger is carried by copy into a new tree, the original stays in repo.prev-*"}
def make_group(g: str, write: bool) -> dict:
    spec = GROUPS[g]
    defs = spec["plans"]()
    src_cells = {c["id"]: c for c in SRC[g]["cells"]}
    errs = [e for c in src_cells.values() for e in o2_cells.validate_cell(c, set(gfc.IDENT["engines"])) if "mode 'cpu'" not in e]
    assert not errs, errs[:3]
    rr = run_root(g)
    plans = []
    for defn in defs:
        s, exp, meta = strip_private(build_spec(defn, src_cells), src_cells)
        est, adm, ports = gfc.admission_of(s)
        plans.append({"defn": defn, "spec": s, "expected": exp, "meta": meta, "estimate_s": est, "admission_total_s": adm, "ports": ports})
    if write:
        OUT_RECIPES.mkdir(parents=True, exist_ok=True)
    records, windows = [], []
    for idx, p in enumerate(plans, 1):
        defn, s = p["defn"], p["spec"]
        path = OUT_RECIPES / f"{s['id']}.yaml"
        text = (f"# FOXFIRE WILDFIRE II plan {s['id']} ({defn['gate']}, window {idx} of group {g}). Prepared only: needs its own scoped authorization for its exact host plan hash.\n"
                "# Generated by tools/wildfire/gen_wildfire2_campaign.py. Do not edit.\n" + yaml.safe_dump(s, sort_keys=False, width=200))
        if write:
            path.write_text(text)
        reloaded = yaml.safe_load(text)
        engines = sorted({m["engine"] for m in p["meta"] if m["engine"]})
        cap = cap_for(p["admission_total_s"])
        exp_s = round(sum(p["expected"]) + gcr.MEASURED["freeze_s_approx"] + 5, 1)
        cell_est = round(sum(float(src_cells[i]["est_s"]) for i in defn["cells"]), 1)
        records.append({
            "order": idx, "gate": defn["gate"], "group": g, "depends_on": defn["depends_on"], "independent": not defn["depends_on"], "mandatory": defn["mandatory"], "requested": True,
            "experiment_id": s["id"], "feat": "FOXFIRE-WILDFIRE2-" + defn["gate"], "authorization_step": s["authorization_step"], "single_use": True, "engine_role": "control",
            "spec_path": f"recipes/foxfire/wildfire/wildfire2/{s['id']}.yaml", "spec_sha256": cp.spec_canonical_sha256(reloaded), "plan_sha256_precomputed": precompute(reloaded, rr), "plan_sha256": None,
            "window": idx, "run_root": rr, "run_dir": f"{rr}/executor-{s['id']}", "estimate_s": p["estimate_s"], "admission_total_s": p["admission_total_s"], "expected_s": exp_s,
            "time_estimate": {"cell_est_sum_s": cell_est, "expected_s_manifest_rule": exp_s, "campaign_h_analog": defn["analog"], "campaign_h_gate": defn["h_gate"],
                              "campaign_h_used_over_admitted": round(h_ratio(defn["h_gate"]), 4),
                              "h_calibrated_estimate_s": int(math.ceil(p["admission_total_s"] * h_ratio(defn["h_gate"]))),
                              "estimate_basis": defn.get("est_basis", "campaign_h_ratio"),
                              "estimate_s": int(math.ceil(cell_est if defn.get("est_basis") == "cells" else p["admission_total_s"] * h_ratio(defn["h_gate"]))),
                              "worst_case_admission_s": p["admission_total_s"], "stage_budget_rule_s": ga.budget_s(cell_est),
                              "rule": "estimate_s = worst-case admission x (measured / admitted) of the analogous Campaign H plan (estimate_basis campaign_h_ratio), or the sum of the cells' measured-time estimates (basis cells, plan B); expected_s_manifest_rule is the half-timeout sum, kept for comparison"},
            "steps": [c["id"] for c in s["commands"]], "step_timeouts_s": {c["id"]: c["timeout_s"] for c in s["commands"]},
            "cells": [gfc.cell_record(c, src_cells.get(m["cell"]) if m["cell"] else None, m) for c, m in zip(s["commands"], p["meta"])], "control": defn["control"], "acceptance": defn["acceptance"],
            "stop_conditions": defn["stop"], "memory": dict(gcs.MEMORY), "ports": p["ports"], "required_evidence": cp.required_evidence(reloaded),
            "pack_variables": sorted({v for v in ("FOXFIRE_PACK", "FOXFIRE_PACK_DFLASH2") if v in s["variables"]}), "split_from": None,
            "engine": {"role": "control", **{k: gcs.ENGINES["control"][k] for k in ("flake_output", "out", "built")}}, "also_uses_engines": engines})
        b = part.Budgets()
        windows.append({"index": idx, "group": g, "plans": [s["id"]], "gates": [defn["gate"]], "plan_s": p["estimate_s"], "overhead_s": b.overhead_s, "total_s": cap, "cap_s": cap, "max_window_s": cap,
                        "max_window_validation": f"{FLOOR_S} <= cap_s <= {MAX_WINDOW_S} (partition.MAX_WINDOW_S); passed to qwen4-campaign-v2.sh as --max-window {cap}", "exceeds_cap": False,
                        "max_outage_s": cap, "run_root": rr, "semantics": "cap_s is the absolute outage cap of this window; the plan is admitted only if its full admission budget plus the reserve fits",
                        "core_plans": [s["id"]], "core_worst_case_admission_s": round(p["admission_total_s"] + gfc.reserve_s(), 1), "core_slack_s": round(cap - p["admission_total_s"] - gfc.reserve_s(), 1),
                        "restoration_reserve_s": b.restore_s + b.kill_grace_s, "start_margin_s": gfc.go.START_MARGIN_S, "expected_s": round(exp_s + 210 + 30, 1),
                        "cap_basis": "worst-case admission of the one plan + 210 s restoration reserve + 30 s start margin, rounded up to 100 s"})
    used = sorted(set(spec["engines"]) | {e for r in records for e in r["also_uses_engines"]})
    ident = gfc.IDENT
    identity = {"pack_sha256": ident["pack"]["r0"]["sha256"], "pack_bytes": ident["pack"]["r0"]["bytes"], "pack_dflash2_sha256": ident["pack"]["r0_dflash2"]["sha256"],
                "pack_dflash2_bytes": ident["pack"]["r0_dflash2"]["bytes"], "pack_dflash2_host_path": gfc.PACK_R0D, "new_pack": None, "production_execstart_identity": preflight.PROD_IDENTITY,
                "engines": {k: {"variable_suffix": gfc.SUFFIX[k], "out": gfc.engine_out(k), "bin_sha256": ident["engines"][k]["bin_sha256"], "what": gfc.LABEL[k], "closure_manifest": gfc.CLOSURE[k],
                                "requested": k in used, "new_identity": k == "UPW2"} for k in sorted(gfc.SUFFIX) if k in used}}
    b = part.Budgets()
    m = {"schema": 1, "campaign_id": spec["campaign"], "title": spec["title"], "base_campaign": "foxfire-gridlock-h-v1", "precomputed": True, "host_frozen": False, "host": gcr.HOST,
         "cap": {"default_s": MAX_WINDOW_S, "used_s": max(w["cap_s"] for w in windows), "owner_may_change": False, "basis": "one plan per window; each cap_s is explicit and validated against MAX_WINDOW 7,200 s"},
         "budgets": {"stop_s": b.stop_s, "gpu_free_s": b.gpu_free_s, "kill_grace_s": b.kill_grace_s, "restore_s": b.restore_s, "overhead_s": b.overhead_s, "freeze_s": gfc.FREEZE_S, "plan_release_s": gfc.RELEASE_S,
                     "max_window_s": MAX_WINDOW_S, "exec_allowance_s": cp.EXEC_ALLOWANCE_S, "admission_s": gfc.gf.ADMISSION_S, "reserve_s": preflight.RESERVE_S,
                     "estimate": "step timeout = the cell's worst_s (admission); expected_s = sum of the cells' est_s (Campaign H-calibrated) + freeze; neither is a measurement of this plan"},
         "campaign_h_measured": {"durations_s": H_MEASURED, "total_used_s": H_TOTAL_USED_S, "total_admitted_s": H_TOTAL_ADMITTED_S, "used_over_admitted": round(H_TOTAL_USED_S / H_TOTAL_ADMITTED_S, 4)},
         "identity": identity, "decisions": DECISIONS, "ledger_untouched": ledger_state(), "gpu_only_contracts": preflight.GPU_ONLY_CONTRACTS,
         "dflash2_performance_window": "plans D1 and D2 only; the held Campaign F plans F-03/F-04 are neither referenced nor consumed", "host_python": gcs.HOST_PYTHON, "host_vars": dict(sorted(HOST_VARS.items())),
         "plans": records, "windows": windows}
    cells_all = [src_cells[c] for r in records for c in r["steps"] if c in src_cells]
    m["preflight"] = cc.gate({p["spec"]["id"]: p["spec"] for p in plans}, {v: k for k, v in gfc.SUFFIX.items()}, gfc.IDENT, preflight_cells=cells_all, manifest=m)
    return m
DECISIONS = [
    {"id": "one-plan-one-window", "decision": "every plan has its own window and its own single-use authorization", "evidence": "plan.md Decision 4: each is short; a combined window gains nothing but a larger blast radius; the owner may batch consecutive authorizations"},
    {"id": "explicit-max-window", "decision": "cap_s is explicit per window, validated 300 <= cap_s <= 7,200 and equal to the launcher's --max-window", "evidence": "Campaign H needed an undocumented MAX_WINDOW=11200 override; qwen4-campaign-v2.sh refuses a mismatch before anything is stopped"},
    {"id": "shared-run-root-per-group", "decision": "the plans of one group share the group run root", "evidence": "D3 reads the D-A equivalence and bench outputs; plan ids and cell ids are unique, so no output collides"},
    {"id": "select-offline", "decision": "wf2e-select (chunk selection across the 32K and 128K windows) is not a frozen step", "evidence": "it is a CPU join of summaries from two windows; running it offline on pulled evidence needs no outage"},
    {"id": "no-held-plan-touched", "decision": "F-03, F-04, Q and every old authorization are neither referenced nor consumed", "evidence": "new plan ids, new campaign ids, new run roots; the host ledger is not written"},
]
def sha(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()
def render(write: bool) -> dict[pathlib.Path, str]:
    outs: dict[pathlib.Path, str] = {}
    ident = {"schema": "wildfire2-frozen-identities-v1", "groups": {}}
    for g in GROUPS:
        m = make_group(g, write)
        text = json.dumps(m, indent=1, sort_keys=True) + "\n"
        outs[OUT_RES / f"{g}-frozen-plans.json"] = text
        ident["groups"][g] = {"manifest": f"results/wildfire/wildfire2/frozen/{g}-frozen-plans.json", "manifest_sha256": sha(text), "campaign_id": m["campaign_id"],
                              "plans": {p["experiment_id"]: {"gate": p["gate"], "window": p["window"], "cap_s": m["windows"][p["window"] - 1]["cap_s"], "spec_path": p["spec_path"], "spec_sha256": p["spec_sha256"],
                                                             "plan_sha256_precomputed": p["plan_sha256_precomputed"], "admission_total_s": p["admission_total_s"], "authorization_step": p["authorization_step"]}
                                        for p in m["plans"]}}
    ident["note"] = "plan_sha256_precomputed is computed without reading the host inputs and is not an authorizable identity; the host-frozen plan_sha256 is bound at staging"
    outs[IDENTITIES] = json.dumps(ident, indent=1, sort_keys=True) + "\n"
    return outs
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    outs = render(write=not a.check)
    if a.check:
        bad = [str(p.relative_to(ROOT)) for p, t in outs.items() if not p.exists() or p.read_text() != t]
        print("differs:", bad) if bad else print("wildfire2 frozen outputs are current")
        return 1 if bad else 0
    OUT_RES.mkdir(parents=True, exist_ok=True)
    for p, t in outs.items():
        p.write_text(t)
    for g in GROUPS:
        m = json.loads(outs[OUT_RES / f"{g}-frozen-plans.json"])
        for r in m["plans"]:
            t = r["time_estimate"]
            print(f"{g}: {r['experiment_id']} window {r['window']} cap {m['windows'][r['window'] - 1]['cap_s']} s admission {r['admission_total_s']} s half-timeout {t['expected_s_manifest_rule']} s estimate {t['estimate_s']} s ({t['estimate_basis']})")
    return 0
if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""FIREBREAK Campaign F: the next GPU campaign as progressive, separately identified gates F-01..F-07. Deterministic; CPU only; records no authorization and runs nothing.
Writes recipes/foxfire/wildfire/campaign-f/<id>.yaml, results/wildfire/campaign-f/frozen-plans.json, the stage scripts results/wildfire/campaign-f/stage/cf-authorize.sh
and cf-window.sh, and docs/FIREBREAK_CAMPAIGN_F_OWNER_REQUEST.md. The plan schema, the controller and the helpers are Campaign O/Q's (imported unchanged); campaign.py,
qwen4-campaign.sh, qwen4-window.sh, the ledger and everything of Campaign Q are not touched. This module has its own globals (UPDF engine, closure, labels) and its own outputs.
Gates, one plan (one experiment id, one authorization, one run root) per row; diagnosis is separable from performance:
  F-01 loader verification (UPDF, R0D): --dflash2-weights bf16 and nvfp4 each with an explicit flag and a repr-check step; UP versus UPDF output equality on the original pack (variables unset).
  F-02 first-draft numerical diagnostic and feature capture: patch 0014 feature dump + patch 0013 proposal log, --no-capture, DFlash2 BF16, short prompt, one 8K prompt, and the
       same 8K prompt at --prefill 1024 (the tap noise floor). The CPU oracle cannot compute the target's auxiliary features (a 36-layer hyper-connected GDN/MoE forward from the
       11-shard checkpoint has no reference implementation here, and would not reproduce R0's quantization), so the dump cell exists; decision recorded in the manifest.
  F-03 corrected BF16 DFlash2 acceptance and throughput; F-04 corrected NVFP4 DFlash2: both start with `f_gates.py precondition` (the F-02 verdict file) and are authorized only
       after the F-02 evidence is read.
  F-05a/b/c non-copy-heavy MTP speculation benchmark; F-06 six-agent sustained MTP throughput; F-07a decode-path k_mid and verify-width fidelity; F-07b task-quality subset
       (cells: gen_f_cells.py, selected here to the high-information arms and items).
Windows: groups never share a window. `diagnosis` (F-01, F-02), `dflash2-performance` (F-03, F-04, after the F-02 verdict) and `mtp` (F-05..F-07, independent of DFlash2). Inside a
group plans are placed first-fit in gate order by the controller's own full-budget admission (steps + freeze + release + allowance + kill grace + GPU release + monitoring, with the
240 s restoration reserve and 30 s start margin) under the 2,700 s cap of the unchanged controller. A plan that does not fit a window is split, never squeezed.
Time model: server start 65 s, 5 s + prompt/1000 tok/s + new/50 tok/s per request, shutdown 15 s; est is half of worst (assumption until measured)."""
from __future__ import annotations
import hashlib
import json
import pathlib
import re
import sys
import yaml
ROOT = pathlib.Path(__file__).resolve().parents[2]
import gen_campaign_o as go  # noqa: E402  (puts tools, tools/firstlight, tools/wildfire and tools/wildfire/nsight on sys.path)
import campaign as cp  # noqa: E402
import cli_conformance as cc  # noqa: E402
import dflash2_repr_check as rc  # noqa: E402
import gen_campaign_r as gcr  # noqa: E402
import gen_campaign_specs as gcs  # noqa: E402
import gen_f_cells as gf  # noqa: E402
import gen_server_cells as gsc  # noqa: E402
import gen_specs as gs  # noqa: E402
import gen_spec_workloads as gw  # noqa: E402
import o2_cells  # noqa: E402
import partition as part  # noqa: E402
import f_gates  # noqa: E402
CAMPAIGN_ID = "foxfire-firebreak-f-v1"
OUT_DIR = ROOT / "recipes" / "foxfire" / "wildfire" / "campaign-f"
RES_DIR = ROOT / "results" / "wildfire" / "campaign-f"
MANIFEST = RES_DIR / "frozen-plans.json"
STAGE_DIR = RES_DIR / "stage"
REQUEST_DOC = ROOT / "docs" / "FIREBREAK_CAMPAIGN_F_OWNER_REQUEST.md"
STAGED = RES_DIR / "staged-identities-v1.json"          # written at staging (host freeze); absent before it
LEDGER = ROOT / "docs" / "QUANTIZATION_EXECUTION_LEDGER.md"
CAP_S, START_MARGIN_S = go.CAP_S, go.START_MARGIN_S
FREEZE_S, RELEASE_S, HARNESS = gcr.FREEZE_S, gcr.RELEASE_S, gcr.HARNESS
OVERDRIVE2 = "results/wildfire/overdrive2"
_OD2 = json.loads((ROOT / OVERDRIVE2 / "identities.json").read_text())
_FB = json.loads((ROOT / "results/wildfire/firebreak/identities.json").read_text())
IDENT = {**_OD2, "engines": {**_OD2["engines"], "UPDF": _FB["engines"]["UPDF"]}}
SUFFIX = {"A": "", "UP": "_UP", "UPDIAG": "_UPDIAG", "UPDF": "_UPDF"}
CLOSURE = {"A": "results/firstlight/closure-manifest.txt", "UP": "results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
           "UPDIAG": "results/wildfire/closure/upstream-diag-closure-manifest.txt", "UPDF": "results/wildfire/closure/upstream-dflash2-closure-manifest.txt"}
LABEL = {"A": "control, CUDA 13.3", "UP": "upstream assimilation (bd262913 + 0004), CUDA 13.3", "UPDIAG": "UP + patch 0011 (opt-in fused-hc / mid-chain disable switch)",
         "UPDF": "UP + patches 0012-0014 (DFlash2 loaded-representation line and self-check, proposal log, feature dump; log-only or env-gated)"}
PACK_R0D = "/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt"
PACK_R0D_VAR = "${FOXFIRE_PACK_DFLASH2}"
VERDICT_HOST = f_gates.VERDICT_PATH
PORT, RUNROOT = gsc.PORT, gsc.RUNROOT
GROUPS = ["diagnosis", "dflash2-performance", "mtp"]
LOAD_S, STOP_S = gf.LOAD_S, gf.STOP_S
PID = {"F-01": "f-01-loader-verification-v1", "F-02": "f-02-first-draft-capture-v1", "F-03": "f-03-dflash2-bf16-v1", "F-04": "f-04-dflash2-nvfp4-v1",
       "F-05a": "f-05a-mtp-novel-8k-v1", "F-05b": "f-05b-mtp-novel-32k-v1", "F-05c": "f-05c-mtp-novel-128k-v1", "F-06": "f-06-six-agent-sustained-v1",
       "F-07a": "f-07a-fidelity-v1", "F-07b": "f-07b-task-quality-v1"}
def engine_out(key: str) -> str:
    return IDENT["engines"][key]["store_path"]
def binvar(key: str) -> str:
    return "${FOXFIRE_ENGINE_BIN" + SUFFIX[key] + "}"
def engine_vars(key: str) -> list[str]:
    s = SUFFIX[key]
    return [f"FOXFIRE_ENGINE_BIN{s}", f"FOXFIRE_ENGINE_ROOT{s}", f"FOXFIRE_CLOSURE_MANIFEST{s}"]
def _host_vars() -> dict[str, str]:
    v = dict(go.EXTRA_HOST_VARS)
    for k in ("UP", "UPDIAG", "UPDF"):
        s, out = SUFFIX[k], engine_out(k)
        v.update({f"FOXFIRE_ENGINE_BIN{s}": out + "/bin/basalt", f"FOXFIRE_ENGINE_ROOT{s}": out, f"FOXFIRE_CLOSURE_MANIFEST{s}": f"{gcs.HOST_REPO}/{CLOSURE[k]}"})
    v["FOXFIRE_PACK_DFLASH2"] = PACK_R0D
    return v
EXTRA_HOST_VARS_F = _host_vars()
HOST_VARS_F = {**gcs.HOST_VARS, **EXTRA_HOST_VARS_F}
# ---------------------------------------------------------------- cells
def index() -> dict:
    return gf.index()
def server_cmd(key: str, pack: str, spec: int, extra: list[str], draft_log: str | None, ctx: int, batch: int = 1, prefill: int = 256) -> list[str]:
    c = [binvar(key), "serve", pack, "--python", "${FOXFIRE_SERVE_PY}/bin/python3", "--port", str(PORT), "--max-context", str(ctx), "--spec", str(spec), "--prefill", str(prefill),
         "--max-running", str(batch), "--gpu", "0", "--vram-reserve-mib", "1024", "--expert-profile", gsc.PROFILE] + list(extra)
    return c + (["--draft-log", draft_log] if draft_log else [])
def dflash2_extra(weights: str, lookup: bool = True, no_capture: bool = False, kv: str = "fp16") -> list[str]:
    """Serve flags of a DFlash2 arm; the precision is always an explicit flag (rc.with_precision removes any other)."""
    a = ["--kv", kv, "--drafter", "dflash2"] + (["--suffix-draft", "0"] if not lookup else []) + (["--no-capture"] if no_capture else [])
    return rc.with_precision(a, weights)
def controls(note: str) -> dict:
    c = dict(gf.controls("fp16"))
    c["cache_residency"] = "the same pack file on every arm, page cache warm after the first server start (a cold first cell is a known bias)"
    c["conversation_restore"] = "requests are independent; cached_tokens is recorded and a cached prompt invalidates that request's TTFT"
    c["comparison_note"] = note
    return c
def cpu_cell(cid: str, feat: str, plan: str, argv: list[str], assertions: list[str], inputs: list[str], outputs: list[str] | None = None, worst: int = 30) -> dict:
    return {"id": cid, "feat": feat, "kind": "cpu-check", "engine_key": "UPDF", "mode": "cpu", "plan": plan, "argv": argv, "inputs": inputs, "est_s": max(1, worst // 3), "worst_s": worst,
            "evidence_class": "engine-log claim", "assertions": assertions, "acceptance": ["exit 0; a nonzero exit invalidates the cell it checks"], "outputs": outputs or [], "workload": {}}
def repr_check_cell(of: dict, plan_id: str, want: str) -> dict:
    cid = of["id"] + "-repr"
    log = of["server_log"].replace("${RUN}", f"{gs.RUN}/{of['id']}")      # the client starts the server as a child and writes its stdout and stderr next to its own output
    argv = ["${FOXFIRE_PY}", "tools/wildfire/dflash2_repr_check.py", "check", "--stderr", log + ".stderr", "--also", log + ".stdout",
            "--want", want, "--engine", "updf", "--json", f"{gs.RUN}/{cid}/repr.json"]
    return cpu_cell(cid, of["feat"], of["plan"], argv, rc.cell_assertions(want), ["tools/wildfire/dflash2_repr_check.py"], [f"{gs.RUN}/{cid}/repr.json"])
def task_driver_cell(cid: str, feat: str, plan: str, key: str, pack: str, extra: list[str], spec: int, task: str, env: dict, assertions: list[str], acceptance: list[str],
                     workload: dict, ctx: int = 8192, draft_log: bool = True, kind: str = "loader-verification", prefill: int = 256, evidence: str = "runtime dispatch") -> dict:
    tasks = {t["id"]: t for t in gf.te.all_tasks()}
    t = tasks[task]
    est, worst = gf.bounds(LOAD_S + STOP_S + gf.request_seconds(t.get("approx_prompt_tokens", 400), gf.te.MAX_NEW[t["kind"]]))
    dl = f"{RUNROOT}/{cid}/{cid}.draft.log" if (spec >= 2 and draft_log) else None
    argv = ["${FOXFIRE_PY}", "tools/wildfire/task_eval.py", "run", "--base-url", f"http://127.0.0.1:{PORT}", "--out", f"{RUNROOT}/{cid}", "--tasks", task, "--"] \
        + server_cmd(key, pack, spec, extra, dl, ctx, 1, prefill)
    return {"id": cid, "feat": feat, "kind": kind, "comparison": True, "engine_key": key, "mode": "serve", "plan": plan, "argv": argv, "env": env, "server_log": "${RUN}/server", "mkdirs": [f"{RUNROOT}/{cid}/dump"] if "BASALT_QWEN4_DFLASH2_DUMP" in env else [],
            "inputs": ["tools/wildfire/task_eval.py", gsc.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")] + (["tools/wildfire/dflash2_repr_check.py"] if "--dflash2-weights" in extra else []),
            "est_s": est, "worst_s": worst, "evidence_class": evidence, "controls": controls("same server flags except the stated variable"), "assertions": assertions, "acceptance": acceptance, "workload": workload}
def f01_cells() -> list[dict]:
    p = PID["F-01"]
    out = []
    for w in ("bf16", "nvfp4"):
        cid = f"f01-{w}-updf"
        c = task_driver_cell(cid, "FIREBREAK-F-01", "F-01", "UPDF", PACK_R0D_VAR, dflash2_extra(w), 8, "co-fizz", {},
                             ["server healthy, SIGINT exit 0", "task_eval report.json written (one request, status 200)",
                              f"argv names `--dflash2-weights {w}` explicitly; the loaded representation is asserted by the following repr-check step, never assumed"] + rc.cell_assertions(w)[:1],
                             ["the engine logs `dflash2: weights requested=... loaded=... big=... small=...` and, at the first draft, `dflash2: dispatch big=...`; both equal the request "
                              "(`dflash2_repr_check.py check --engine updf`); BF16 has never executed on this binary, so a load failure is itself the finding",
                              "device_weight_bytes of the BF16 and NVFP4 cells give the real load saving (claimed 306 MiB net, 351.6 MiB weights-only derived)"],
                             {"spec": 8, "drafter": "dflash2", "dflash2_weights": w, "prompt_lookup": True, "kv": "fp16", "max_context": 8192, "task": "co-fizz", "max_running": 1}, kind="loader-verification")
        out += [c, repr_check_cell(c, p, w)]
    for key, tag in (("UP", "up"), ("UPDF", "updf")):
        cid = f"f01-eq-{tag}"
        out.append(task_driver_cell(cid, "FIREBREAK-F-01", "F-01", key, "${FOXFIRE_PACK}", ["--kv", "fp16", "--drafter", "mtp"], 2, "co-fizz", {},
                                    ["server healthy, SIGINT exit 0", "task_eval outputs.json written"],
                                    ["UP and UPDF with MTP on the original R0 pack and no variable set give equal text (the device code is byte-identical, updf-cubin-sha256.txt): "
                                     "`f_gates.py same-outputs` exits 0. A difference means the patches changed dispatch and every UPDF result is void"],
                                    {"spec": 2, "drafter": "mtp", "prompt_lookup": True, "kv": "fp16", "max_context": 8192, "task": "co-fizz", "max_running": 1}, kind="engine-equality"))
    out.append(cpu_cell("f01-eq-compare", "FIREBREAK-F-01", "F-01", ["${FOXFIRE_PY}", "tools/wildfire/f_gates.py", "same-outputs", "--a", f"{gs.RUN}/f01-eq-up/outputs.json",
                                                                       "--b", f"{gs.RUN}/f01-eq-updf/outputs.json"],
                        ["exit 0: equal, non-empty text for the task"], ["tools/wildfire/f_gates.py"]))
    return out
def dump_env(cid: str, drafts: int = 4) -> dict:
    return {"BASALT_QWEN4_PROPOSAL_LOG": f"{RUNROOT}/{cid}/proposals.jsonl", "BASALT_QWEN4_DFLASH2_DUMP": f"{RUNROOT}/{cid}/dump", "BASALT_QWEN4_DFLASH2_DUMP_DRAFTS": str(drafts)}
def f02_cells() -> list[dict]:
    p, idx = PID["F-02"], index()
    out = []
    short = "f02-dump-short-updf"
    out.append(task_driver_cell(short, "FIREBREAK-F-02", "F-02", "UPDF", PACK_R0D_VAR, dflash2_extra("bf16", lookup=False, no_capture=True), 8, "co-fizz", dump_env(short),
                                ["server healthy, SIGINT exit 0", "dump directory holds call-0..call-3 each with meta.json, taps_engine.npy and stages_engine/*.npy (patch 0014)",
                                 "proposals.jsonl has one JSON line per verified window with source dflash2 (prompt lookup is off: every proposal is the drafter's)"],
                                ["dump and proposal log are the offline replay input (`dflash2_oracle.py attach-target`, `compare`, `replay-defs`, `shift-scan`; `proposal_analysis.py`); "
                                 "the earliest divergent stage and the proposal-versus-verification class are decided on the CPU, not here"],
                                {"spec": 8, "drafter": "dflash2", "dflash2_weights": "bf16", "prompt_lookup": False, "kv": "fp16", "max_context": 8192, "task": "co-fizz", "no_capture": True,
                                 "dump_drafts": 4}, kind="feature-capture", evidence="measured numerical correctness"))
    out.append(repr_check_cell(out[-1], p, "bf16"))
    for tag, chunk in (("", 256), ("-chunk1024", 1024)):
        cid = f"f02-dump-8k{tag}-updf"
        e = idx["novel_code-8K-0"]
        items = ["novel_code-8K-0"]
        est, worst = gf.bounds(LOAD_S + STOP_S + gf.request_seconds(e["n_prompt_tokens"], e["max_new"]))
        dl = f"{RUNROOT}/{cid}/{cid}.draft.log"
        argv = ["${FOXFIRE_PY}", "tools/wildfire/spec_bench_client.py", "--base-url", f"http://127.0.0.1:{PORT}", "--workloads", gf.WL, "--arm", "dflash2-bf16-diag", "--label", "8K",
                "--items", ",".join(items), "--out", f"{RUNROOT}/{cid}/bench.json", "--draft-log", dl, "--"] \
            + server_cmd("UPDF", PACK_R0D_VAR, 8, dflash2_extra("bf16", lookup=False, no_capture=True), dl, 8192, 1, chunk)
        c = {"id": cid, "feat": "FIREBREAK-F-02", "kind": "feature-capture", "comparison": True, "engine_key": "UPDF", "mode": "serve", "plan": "F-02", "argv": argv, "env": dump_env(cid), "server_log": "${RUN}/bench.server",
             "mkdirs": [f"{RUNROOT}/{cid}/dump"], "inputs": ["tools/wildfire/spec_bench_client.py", "tools/wildfire/gen_spec_workloads.py", f"{gf.WL}/workloads.json", gsc.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", ""),
                                                          f"{gf.WL}/novel_code-8K-0.json"],
             "est_s": est, "worst_s": worst, "evidence_class": "measured numerical correctness",
             "controls": controls("the 256 and 1024 chunk cells differ only in --prefill: their tap dumps bound the target-side numerical noise the drafter sees"),
             "assertions": ["server healthy, SIGINT exit 0", "request counts_valid (usage present, status 200); done_matched true", "dump directory holds the first 4 draft calls",
                            "no prompt lookup window (`--suffix-draft 0`): every proposal in proposals.jsonl has source dflash2"],
             "acceptance": ["the first draft after an 8K prefill: proposals against the target's argmax rows, the shift scan at -3..+3, and the oracle replay on each candidate feature definition "
                            "decide the class (proposal_analysis.py: sound, proposal_defect, alignment_defect, implementation_defect, verification_defect)",
                            "chunk 256 versus 1024 taps: the relative distance between the two dumps is the noise floor against which the oracle-versus-engine stage distances are read"],
             "workload": gf.declared_workload([e], "mtp2", "fp16", 8192) | {"spec": 8, "drafter": "dflash2", "dflash2_weights": "bf16", "prompt_lookup": False, "prefill": chunk,
                                                                          "no_capture": True, "dump_drafts": 4}}
        out += [c, repr_check_cell(c, p, "bf16")]
    return out
NOVEL = list(gf.NOVEL)
def items_k0(labels_classes: dict[str, list[str]]) -> dict:
    idx = index()
    return {i: e for i, e in idx.items() if e["k"] == 0 and e["scheduled"] and e["label"] in labels_classes and e["cls"] in labels_classes[e["label"]]}
def f034_bench(plan: str, cid: str, arm: str, spec: int, drafter: str, weights: str | None, ids: list[str], lookup: bool = True) -> dict:
    idx = index()
    items = [idx[i] for i in ids]
    dl = f"{RUNROOT}/{cid}/{cid}.draft.log"
    extra = dflash2_extra(weights, lookup) if drafter == "dflash2" else ["--kv", "fp16", "--drafter", "mtp"] if spec else ["--kv", "fp16"]
    argv = ["${FOXFIRE_PY}", "tools/wildfire/spec_bench_client.py", "--base-url", f"http://127.0.0.1:{PORT}", "--workloads", gf.WL, "--arm", arm, "--label", "8K", "--items", ",".join(ids),
            "--out", f"{RUNROOT}/{cid}/bench.json", "--draft-log", dl, "--"] + server_cmd("UPDF", PACK_R0D_VAR, spec, extra, dl if spec >= 2 else None, 8192, 1)
    est, worst = gf.bounds(LOAD_S + STOP_S + sum(gf.request_seconds(e["n_prompt_tokens"], e["max_new"]) for e in items))
    w = {"spec": spec, "drafter": drafter if spec else None, "prompt_lookup": lookup, "kv": "fp16", "max_context": 8192, "max_running": 1, "requests": ids,
         "prompt_ids_sha256": {e["id"]: e["ids_sha256"] for e in items}, "prompt_tokens": {e["id"]: e["n_prompt_tokens"] for e in items}, "max_tokens": {e["id"]: e["max_new"] for e in items}}
    if weights:
        w["dflash2_weights"] = weights
    assertions = ["server healthy, SIGINT exit 0", "every request counts_valid; actual prompt tokens within 3 % of n_prompt_tokens (else excluded)",
                  "workload identity valid for every request; done_matched true for every request"]
    if weights:
        assertions += rc.cell_assertions(weights)[:1]
    env = {"BASALT_QWEN4_PROPOSAL_LOG": f"{RUNROOT}/{cid}/proposals.jsonl"} if spec >= 2 else {}
    return {"id": cid, "feat": "FIREBREAK-" + plan, "kind": "spec-benchmark", "comparison": True, "engine_key": "UPDF", "mode": "serve", "plan": plan, "argv": argv, "env": env, "arm": arm, "server_log": "${RUN}/bench.server",
            "inputs": ["tools/wildfire/spec_bench_client.py", "tools/wildfire/gen_spec_workloads.py", "tools/wildfire/dflash2_repr_check.py", "tools/wildfire/spec_counters.py", f"{gf.WL}/workloads.json",
                       gsc.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")] + [f"{gf.WL}/{i}.json" for i in ids],
            "est_s": est, "worst_s": worst, "evidence_class": "qualified performance",
            "controls": controls("s0 and mtp8 on the same R0D pack and the same UPDF engine are the controls of the DFlash2 arms; the proposal log (small JSON lines, host only) is on in every speculative arm of the plan"),
            "assertions": assertions,
            "acceptance": ["per request: decode tok/s, TTFT, committed tokens per round, accepted tokens by source from the proposal log (proposal_analysis.py) and the draft log; the general score is the mean of per-class "
                           "medians over the novel classes (spec_report.py); repo_copy is not in this plan", "no counter mixes sources: DFlash2, MTP, lookup and forced proposals are separate"],
            "workload": w}
def f03_cells() -> list[dict]:
    p = PID["F-03"]
    ids = [f"{c}-8K-0" for c in NOVEL]
    out = [cpu_cell("f03-precondition", "FIREBREAK-F-03", "F-03", ["${FOXFIRE_PY}", "tools/wildfire/f_gates.py", "precondition", "--verdict", VERDICT_HOST],
                    [f"exit 0 only when {VERDICT_HOST} is an F-02 verdict `proceed` (loader checks passed, proposal analysis `sound`): otherwise the DFlash2 performance cells must not run"],
                    ["tools/wildfire/f_gates.py"])]
    d8 = f034_bench("F-03", "f03-d8-bf16-updf", "dflash2-bf16", 8, "dflash2", "bf16", ids)
    out += [d8, repr_check_cell(d8, p, "bf16"),
            f034_bench("F-03", "f03-mtp8-r0d-updf", "mtp8", 8, "mtp", None, ids), f034_bench("F-03", "f03-s0-r0d-updf", "s0", 0, "mtp", None, ids)]
    return out
def f04_cells() -> list[dict]:
    p = PID["F-04"]
    ids = [f"{c}-8K-0" for c in NOVEL]
    out = [cpu_cell("f04-precondition", "FIREBREAK-F-04", "F-04", ["${FOXFIRE_PY}", "tools/wildfire/f_gates.py", "precondition", "--verdict", VERDICT_HOST],
                    [f"exit 0 only when {VERDICT_HOST} is an F-02 verdict `proceed`"], ["tools/wildfire/f_gates.py"])]
    d8 = f034_bench("F-04", "f04-d8-nvfp4-updf", "dflash2-nvfp4", 8, "dflash2", "nvfp4", ids)
    return out + [d8, repr_check_cell(d8, p, "nvfp4")]
def mtp_cells() -> dict[str, list[dict]]:
    """F-05..F-07 from gen_f_cells' builders, selected to the high-information arms and items (one request per class and context)."""
    idx = index()
    by: dict[str, list[dict]] = {}
    sel = {"8K": (list(gw.CLASSES), ["s0", "mtp2", "mtp4", "mtp8", "mtp8nl"], "F-05a"), "32K": (list(gw.CLASSES), ["s0", "mtp2", "mtp8"], "F-05b"),
           "128K": (["novel_code", "debugging", "repo_copy"], ["s0", "mtp8"], "F-05c")}
    for label, (classes, arms, plan) in sel.items():
        picked = {i: e for i, e in idx.items() if e["label"] == label and e["k"] == 0 and e["scheduled"] and e["cls"] in classes}
        ids = [i for i in sorted(picked)]
        for arm in arms:
            c = gf.bench_cell(label, arm, picked)
            a = c["argv"]
            a[a.index("--"):a.index("--")] = ["--items", ",".join(ids)]
            by.setdefault(plan, []).append(c)
    by["F-06"] = [gf.agent_cell(a) for a in ("s0", "mtp2", "mtp4")]
    by["F-07a"] = [gf.kmid_cell(False), gf.kmid_cell(True)] + [gf.tf_cell(w) for w in (1, 4, 8)]
    by["F-07b"] = [gf.task_cell("s0"), gf.task_cell("mtp2"), gf.task_cell("mtp2", "nvfp4")]
    return by
def all_cells() -> dict[str, list[dict]]:
    by = {"F-01": f01_cells(), "F-02": f02_cells(), "F-03": f03_cells(), "F-04": f04_cells()}
    by.update(mtp_cells())
    return by
CELLS_BY_GATE = all_cells()
CELLS = {c["id"]: c for cs in CELLS_BY_GATE.values() for c in cs}
_errs = [e for c in CELLS.values() for e in o2_cells.validate_cell(c, set(IDENT["engines"])) if "mode 'cpu'" not in e]
assert len(CELLS) == sum(len(v) for v in CELLS_BY_GATE.values()) and not _errs, _errs
# ---------------------------------------------------------------- plans (data)
GATE_DOC = {
    "F-01": ("diagnosis", None, "Explicit BF16 and NVFP4 loader verification on UPDF with the R0D pack: each arm names `--dflash2-weights` and a repr-check step rejects the cell when the loaded representation or the kernel "
             "dispatch differs from the request; and UP versus UPDF with the variables unset on the original pack (the patches must not change dispatch).",
             "the repr-check step of each arm is the control of its server cell; f01-eq-up is the control of f01-eq-updf.",
             ["every server step exits 0; every repr-check step exits 0 (a nonzero exit invalidates its cell); f01-eq-compare exits 0", "BF16 loads and drafts without a refusal, or the refusal text is the finding",
              "device weight bytes of the BF16 and NVFP4 loads are recorded"]),
    "F-02": ("diagnosis", None, "Minimal first-draft numerical diagnostic and feature capture: DFlash2 BF16 in --serve --no-capture with prompt lookup off, a short prompt, one 8K novel prompt and the same 8K prompt at --prefill 1024, "
             "each dumping the first four draft calls' taps and stage tensors (patch 0014) and every window's proposals against the verifier's rows (patch 0013). No performance is measured.",
             "the 256 and 1024 chunk dumps are the noise-floor pair; the short-prompt dump is the control of the 8K position and tap-window handling.",
             ["every step exits 0 (the repr-check steps included)", "the dump holds four draft calls per cell and proposals.jsonl has dflash2-source windows",
              "offline, on the CPU: oracle compare gives the earliest divergent stage, proposal_analysis.py the proposal-versus-verification class; `f_gates.py write-verdict` records the F-02 verdict"]),
    "F-03": ("dflash2-performance", "F-02 verdict", "Corrected BF16 DFlash2 acceptance and throughput: depth 8 with explicit BF16 projections, the six novel 8K classes (never the copy-heavy prompt), with MTP depth 8 and no speculation on the same R0D pack and engine as controls. "
             "The first step refuses to run unless the F-02 verdict file says proceed.",
             "s0 and mtp8 on the same pack, engine and prompts are the controls of the DFlash2 arm.",
             ["every step exits 0; the precondition step exits 0", "committed tokens per round and accepted tokens by source come from the proposal log, not from acceptance alone",
              "a DFlash2 request whose completion differs from s0 is reported with its first differing index (near-tie versus corruption is read against F-07a)"]),
    "F-04": ("dflash2-performance", "F-02 verdict", "Corrected NVFP4 DFlash2 comparison: the F-03 workload with explicit `--dflash2-weights nvfp4`; read against the BF16 arm of F-03 in the same window. "
             "The first step refuses to run unless the F-02 verdict file says proceed.",
             "the BF16 arm of F-03 (same window, same pack, same prompts) is the control.",
             ["every step exits 0; the repr-check step proves the NVFP4 representation", "acceptance, throughput and load VRAM against BF16 give the real saving and cost of the rounding"]),
    "F-05a": ("mtp", None, "Non-copy-heavy MTP speculation benchmark at 8K: s0, MTP 2, 4, 8 and MTP 8 with prompt lookup disabled; one request per class (six novel classes and repo_copy reported apart).",
              "s0 on the same server flags is the control; arms differ only in --spec, --drafter and --suffix-draft.",
              ["every step exits 0; every request counts_valid and workload-valid", "spec_report.py builds the general coding score from the novel classes only"]),
    "F-05b": ("mtp", None, "The same at 32K with arms s0, MTP 2 and MTP 8.", "s0 is the control.", ["every step exits 0; requests valid", "novel and copy-heavy results are separate tables"]),
    "F-05c": ("mtp", None, "The same at 128K with native NVFP4 KV and arms s0 and MTP 8 on novel_code, debugging and repo_copy; 256K stays unscheduled (the allocation precheck needs the 128K peak first).",
              "s0 is the control.", ["every step exits 0; the 128K peak and prompt tokens are recorded (the allocation precheck input for 256K)"]),
    "F-06": ("mtp", None, "Six-agent sustained MTP throughput: six seeded overlapping clients on --max-running 6 with NVFP4 KV, s0, MTP 2 and MTP 4, 30 s warmup, 240 s measured, 30 s drain.",
             "s0 under the same six clients is the control.", ["every step exits 0; every agent has measured requests", "the cell is `speculative_concurrency` only when at least 25 % of verify windows are wider than 1, else it is reported as batching only"]),
    "F-07a": ("mtp", None, "Decode-path and verify-width fidelity: k_mid on versus off under nsys (UPDIAG, launch count proves the path ran) and the teacher-forced trio at verify width 1, 4 and 8 on novel text.",
              "k_mid off and window 1 are the controls.", ["every step exits 0", "k_mid launches > 0 only in the on cell, else the comparison is inconclusive", "noise 0.05 nats, corruption 1.0 nat"]),
    "F-07b": ("mtp", None, "Task-quality qualification subset: 14 graded tasks (structured, tool call, coding, retrieval) under s0, MTP 2 and MTP 2 with native NVFP4 KV.",
              "s0 is the control; one run per arm, a one-task difference is not a finding.", ["every step exits 0; every task graded (a missing output is a failed task)"]),
}
PLAN_DEFS = [{"gate": g, "id": PID[g], "group": GATE_DOC[g][0], "depends_on": GATE_DOC[g][1], "desc": GATE_DOC[g][2], "control": GATE_DOC[g][3], "acceptance": GATE_DOC[g][4],
              "cells": [c["id"] for c in CELLS_BY_GATE[g]], "feat": "FIREBREAK-" + g} for g in PID]
# ---------------------------------------------------------------- steps
def sub(a: str, cid: str) -> str:
    return a.replace("${RUN}", f"{gs.RUN}/{cid}").replace("${CELL}", cid)
def cell_command(cell: dict, run: str) -> tuple[list[str], dict]:
    cid, key = cell["id"], cell["engine_key"]
    argv = [sub(a, cid) for a in cell["argv"]]
    env = dict(gs.SERVE_ENV if cell["mode"] in ("serve", "cpu") else gs.ENV)
    env.update({k: sub(v, cid) for k, v in (cell.get("env") or {}).items()})
    if cell["mode"] == "serve" and argv[0] == "--serve":
        m = re.match(r"^(GEN 1 [^<]*?)\s*<", cell["stdin"])
        feed = {"gen": m.group(1), "ids_file": cell["teacher_forced_input"]["file"]}
        guard = ["--require-done"]
        if "--ppl-out" in argv:
            guard += ["--require-file", argv[argv.index("--ppl-out") + 1]]
        return ["${FOXFIRE_PY}", "tools/wildfire/serve_stdin.py", "--gen", feed["gen"], "--ids-file", feed["ids_file"], "--out-dir", run, "--timeout", str(max(30, cell["worst_s"] - 10)),
                *guard, "--", binvar(key)] + argv, env
    if argv[0].startswith("--"):
        return list(cell.get("wrapper") or []) + [binvar(key)] + argv, env
    return argv, env
def cell_step(plan_id: str, cell: dict) -> dict:
    cid = cell["id"]
    plan_run, run = f"{gs.RUN}/{plan_id}", f"{gs.RUN}/{cid}"
    cmd, env = cell_command(cell, run)
    declared = [sub(o, cid) for o in cell.get("expected_outputs", []) + cell.get("outputs", [])]
    dirs = [f"{gs.RUN}/home", f"{gs.RUN}/tmp", run, plan_run]
    for d in [o.rsplit("/", 1)[0] for o in declared] + [sub(m, cid) for m in cell.get("mkdirs", [])]:
        if d not in dirs:
            dirs.append(d)
    h = ["${FOXFIRE_PY}", HARNESS, "run", "--step", cid, "--smi-interval", "0.5"]
    for d in dirs:
        h += ["--mkdir", d]
    h += ["--stdout-file", f"{plan_run}/{cid}.stdout", "--stderr-file", f"{plan_run}/{cid}.stderr"]
    if cell["mode"] == "generate" and "--tokens-file" in cell["argv"] and "--no-pool" not in cmd:
        for e in gcr.EXPECT:
            h += ["--expect", e]
    outs = [f"{plan_run}/{cid}.stdout", f"{plan_run}/{cid}.stderr", f"{plan_run}/{cid}.stdout.gpu.jsonl"] + declared
    return {"id": cid, "argv": h + ["--"] + cmd, "cwd": ".", "env": env, "hermetic_env": True, "timeout_s": int(cell["worst_s"]), "outputs": sorted(set(outs), key=outs.index),
            "_expected_s": float(cell["est_s"]), "_cell": cid}
def version_step(key: str) -> dict:
    return {"id": f"version_{key}", "argv": [binvar(key), "--version"], "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True, "timeout_s": go.VERSION_S, "_expected_s": 1.0, "_cell": None, "_engine": key}
def plan_engines(defn: dict) -> list[str]:
    keys = []
    for cid in defn["cells"]:
        k = CELLS[cid]["engine_key"]
        if k not in keys:
            keys.append(k)
    return keys
def build_spec(defn: dict) -> dict:
    pid, cells, engines = defn["id"], [CELLS[c] for c in defn["cells"]], plan_engines(defn)
    steps = [version_step(k) for k in engines] + [cell_step(pid, c) for c in cells]
    used = set(re.findall(r"\$\{(FOXFIRE_[A-Z0-9_]+)\}", json.dumps([[s["argv"], s["env"]] for s in steps])))
    extra_vars: list[str] = []
    for k in engines:
        extra_vars += engine_vars(k)
    for v in sorted(used):
        if v not in gs.VARIABLES and v not in extra_vars:
            extra_vars.append(v)
    paths = []
    for c in cells:
        for p in c["inputs"]:
            p = p if "/" in p else f"{OVERDRIVE2}/{p}"
            if p not in paths:
                paths.append(p)
    code = [HARNESS, "tools/wildfire/spec_counters.py", "tools/wildfire/serve_stdin.py", "tools/wildfire/agreement_parse.py", "tools/wildfire/divergence.py", "tools/wildfire/f_gates.py"]
    ins = [{"kind": "file", "path": p} for p in paths + [x for x in code if x not in paths]]
    for c in cells:
        if "--tokens-file" in c["argv"]:
            p = c["argv"][c["argv"].index("--tokens-file") + 1]
            if {"kind": "file", "path": p} not in ins:
                ins.append({"kind": "file", "path": p})
    for k in engines:
        ins += [{"kind": "tree", "path": "${FOXFIRE_ENGINE_ROOT" + SUFFIX[k] + "}"}, {"kind": "file", "path": "${FOXFIRE_CLOSURE_MANIFEST" + SUFFIX[k] + "}"}]
    if "FOXFIRE_PACK_DFLASH2" in used:
        ins.append({"kind": "file", "path": "${FOXFIRE_PACK_DFLASH2}"})
    for v, tree in (("FOXFIRE_NSYS_BIN", "${FOXFIRE_NSYS_ROOT}"),):
        if v in used:
            ins.append({"kind": "tree", "path": tree})
            extra_vars += [x for x in (v, tree[2:-1]) if x not in extra_vars]
    if {"FOXFIRE_SERVE_PY", "FOXFIRE_REPO_ROOT"} & used:
        ins.append({"kind": "tree", "path": "${FOXFIRE_SERVE_PY}"})
    s = gs.base(pid, defn["desc"], round(sum(x["timeout_s"] for x in steps) / 3600, 2), steps, ins, defn["acceptance"], serve=False)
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
def cell_record(step: dict, cell: dict | None, meta: dict) -> dict:
    if cell is None:
        return {"step": step["id"], "kind": "version", "engine": meta["engine"], "workload": {}, "assertions": ["exit 0, prints the engine version line"], "timeout_s": step["timeout_s"]}
    r = {"step": step["id"], "cell": cell["id"], "feat": cell["feat"], "kind": cell.get("kind", cell["mode"]), "engine": cell["engine_key"], "mode": cell["mode"],
         "evidence_class": cell["evidence_class"], "workload": cell.get("workload") or {}, "assertions": cell["assertions"], "acceptance": cell.get("acceptance", []),
         "est_s": cell["est_s"], "worst_s": cell["worst_s"], "timeout_s": step["timeout_s"], "comparison": bool(cell.get("comparison"))}
    if cell.get("controls"):
        r["controls"] = cell["controls"]
    return r
# ---------------------------------------------------------------- windows and manifest
def run_root(window: int) -> str:
    return f"{gcs.HOST_RUNS}/cf-w{window}-r1"
def precompute(spec_: dict, rr: str) -> str:
    saved = dict(gcs.HOST_VARS)
    gcs.HOST_VARS.update(EXTRA_HOST_VARS_F)
    try:
        return gcs.precompute(spec_, "control", rr)
    finally:
        gcs.HOST_VARS.clear()
        gcs.HOST_VARS.update(saved)
def admission_of(spec_: dict) -> tuple[int, float, list[int]]:
    ports = gcs.ports_of(spec_)
    est = part.plan_estimate_s([c["timeout_s"] for c in spec_["commands"]], FREEZE_S, RELEASE_S)
    return est, go.admission_total_s(est, ports), ports
def reserve_s() -> float:
    b = part.Budgets()
    return b.restore_s + b.kill_grace_s + START_MARGIN_S
def assign_windows(plans: list[dict]) -> int:
    """Windows are numbered in group order; a window holds plans of one group only; inside a group first-fit in gate order by the controller's full-budget admission."""
    used: dict[int, float] = {}
    owner: dict[int, str] = {}
    nxt = 1
    for g in GROUPS:
        for p in [x for x in plans if x["defn"]["group"] == g]:
            est, adm, ports = admission_of(p["spec"])
            p.update(estimate_s=est, admission_total_s=adm, ports=ports)
            if adm + reserve_s() > CAP_S:
                raise ValueError(f"{p['spec']['id']}: admission {adm} s does not fit one window of {CAP_S} s")
            w = next((w for w in used if owner[w] == g and used[w] + adm + reserve_s() <= CAP_S), None)
            if w is None:
                w, nxt = nxt, nxt + 1
                used[w], owner[w] = 0.0, g
            used[w] += adm
            p["window"] = w
    return nxt - 1
def built_plans() -> list[dict]:
    out = []
    for defn in PLAN_DEFS:
        s, exp, meta = strip_private(build_spec(defn))
        out.append({"defn": defn, "spec": s, "expected": exp, "meta": meta})
    return out
def ledger_state() -> dict:
    b = LEDGER.read_bytes()
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(), "note": "the generator never opens the ledger for writing; a test asserts it is a prefix-preserving superset of its 25d361b bytes"}
DECISIONS = [
    {"id": "feature-dump-cell", "decision": "F-02 contains a GPU feature-dump cell",
     "evidence": "the CPU oracle (tools/wildfire/dflash2_oracle.py) reproduces the drafter's arithmetic from the real checkpoint but needs the target's auxiliary taps; computing them needs a forward of 36 hyper-connected "
                 "GDN/MoE layers from the 11-shard NVFP4 checkpoint, for which the repository has no reference implementation, no torch, and which would not reproduce R0's non-expert quantization (docs/FIREBREAK_DFLASH2_RECOVERY.md section 5)"},
    {"id": "window-count", "decision": "computed by assign_windows (see `windows`)", "evidence": "per-plan admission = steps + freeze + release + allowance + kill grace + GPU release + monitoring; usable per window = 2,700 - 240 - 30 s; groups never share a window"},
    {"id": "f03-f04-guard", "decision": "F-03 and F-04 are separately authorized windows and open with a precondition step", "evidence": "directive section 7: no DFlash2 performance cell runs after a fundamental first-draft defect; "
                                                                                                                                      "the verdict file lives outside every plan hash and is written offline by f_gates.py write-verdict"},
    {"id": "matrix-trim", "decision": "one request per class and context, MTP arms limited to the high-information set", "evidence": "the full gen_f_cells matrix needs 10 plans (about 8 windows); depth sweeps at 8K, 3 arms at 32K, 2 at 128K keep the "
                                                                                                                                 "depth, lookup and context axes (directive section 4) at the cost of per-class replicates"},
]
def make(out_dir: pathlib.Path = OUT_DIR) -> dict:
    plans = built_plans()
    conformance = cc.gate({p["spec"]["id"]: p["spec"] for p in plans}, {v: k for k, v in SUFFIX.items()}, IDENT)      # raises before anything is written: no freeze on an unknown flag
    n_windows = assign_windows(plans)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.yaml"):
        old.unlink()
    records = []
    for order, p in enumerate(plans, 1):
        defn, s, w = p["defn"], p["spec"], p["window"]
        rr = run_root(w)
        path = out_dir / f"{s['id']}.yaml"
        path.write_text(f"# FIREBREAK Campaign F plan {s['id']} (gate {defn['gate']}, window {w}). Prepared only: needs its own scoped authorization for its exact host plan hash.\n"
                        "# Generated by tools/wildfire/gen_campaign_f.py. Do not edit.\n" + yaml.safe_dump(s, sort_keys=False, width=200))
        reloaded = yaml.safe_load(path.read_text())
        engines = sorted({m["engine"] for m in p["meta"] if m["engine"]})
        records.append({"order": order, "gate": defn["gate"], "group": defn["group"], "depends_on": defn["depends_on"], "independent": True, "requested": True, "experiment_id": s["id"],
                        "feat": defn["feat"], "authorization_step": s["authorization_step"], "engine_role": "control", "spec_path": f"recipes/foxfire/wildfire/campaign-f/{s['id']}.yaml",
                        "spec_sha256": cp.spec_canonical_sha256(reloaded), "plan_sha256_precomputed": precompute(reloaded, rr), "plan_sha256": None, "window": w, "run_root": rr,
                        "run_dir": f"{rr}/executor-{s['id']}", "estimate_s": p["estimate_s"], "admission_total_s": p["admission_total_s"],
                        "expected_s": round(sum(p["expected"]) + gcr.MEASURED["freeze_s_approx"] + 5, 1), "steps": [c["id"] for c in s["commands"]],
                        "step_timeouts_s": {c["id"]: c["timeout_s"] for c in s["commands"]},
                        "cells": [cell_record(c, CELLS.get(m["cell"]) if m["cell"] else None, m) for c, m in zip(s["commands"], p["meta"])], "control": defn["control"], "acceptance": defn["acceptance"],
                        "memory": dict(gcs.MEMORY), "ports": p["ports"], "required_evidence": cp.required_evidence(reloaded),
                        "pack_variables": sorted({v for v in ("FOXFIRE_PACK", "FOXFIRE_PACK_DFLASH2") if v in s["variables"]}),
                        "staging_prerequisites": [f"stage the {LABEL[k]} engine ({k}): nix copy to esnixi, compare NAR hashes with {CLOSURE[k]}, write FOXFIRE_*{SUFFIX[k]} into campaign.env" for k in engines],
                        "split_from": None, "engine": {"role": "control", **{k: gcs.ENGINES["control"][k] for k in ("flake_output", "out", "built")}}, "also_uses_engines": engines})
    b = part.Budgets()
    windows = []
    for wi in range(1, n_windows + 1):
        ps = [r for r in records if r["window"] == wi]
        adm = sum(r["admission_total_s"] for r in ps) + reserve_s()
        windows.append({"index": wi, "group": ps[0]["group"], "plans": [r["experiment_id"] for r in ps], "gates": [r["gate"] for r in ps], "plan_s": sum(r["estimate_s"] for r in ps),
                        "overhead_s": b.overhead_s, "total_s": CAP_S, "cap_s": CAP_S, "exceeds_cap": False, "required_cap_s": None, "exceeds_max_window": False, "max_outage_s": CAP_S,
                        "run_root": run_root(wi), "semantics": "total_s is the absolute outage cap; plans whose full admission budget no longer fit are not started (deferred, authorization unconsumed)",
                        "core_plans": [r["experiment_id"] for r in ps], "core_worst_case_admission_s": round(adm, 1), "core_slack_s": round(CAP_S - adm, 1),
                        "expected_s": round(sum(r["expected_s"] for r in ps) + 15, 1)})
    used = sorted({e for r in records for e in r["also_uses_engines"]} | {"A"})      # A: every plan's base variables bind the control engine tree
    identity = {"pack_sha256": IDENT["pack"]["r0"]["sha256"], "pack_bytes": IDENT["pack"]["r0"]["bytes"], "pack_dflash2_sha256": IDENT["pack"]["r0_dflash2"]["sha256"],
                "pack_dflash2_bytes": IDENT["pack"]["r0_dflash2"]["bytes"], "pack_dflash2_host_path": PACK_R0D, "new_pack": None,
                "engines": {k: {"variable_suffix": SUFFIX[k], "out": engine_out(k), "bin_sha256": IDENT["engines"][k]["bin_sha256"], "what": LABEL[k], "closure_manifest": CLOSURE[k],
                                "requested": k in used, "nar_hash": IDENT["engines"][k].get("nar_hash") or "filled at staging (nix path-info on esnixi vs the closure manifest)"}
                            for k in sorted(SUFFIX) if k in used}}
    return {"schema": 1, "campaign_id": CAMPAIGN_ID, "base_commit": "25d361b", "precomputed": True, "host_frozen": False, "host": gcr.HOST, "measured_basis": gcr.MEASURED,
            "cli_conformance": {"gate": "tools/wildfire/cli_conformance.py: every engine and server argv of every plan validated against the option tables of results/wildfire/cli-options; the freeze "
                                        "fails on any unknown or invalid flag (CPU only, no binary executed)", **conformance},
            "cap": {"default_s": CAP_S, "used_s": CAP_S, "owner_may_change": True, "basis": "the unchanged controller's 2,700 s maximum outage per window"},
            "budgets": {"stop_s": b.stop_s, "gpu_free_s": b.gpu_free_s, "kill_grace_s": b.kill_grace_s, "restore_s": b.restore_s, "overhead_s": b.overhead_s, "freeze_s": FREEZE_S, "plan_release_s": RELEASE_S,
                        "max_window_s": part.MAX_WINDOW_S, "exec_allowance_s": cp.EXEC_ALLOWANCE_S,
                        "estimate": "step timeout = the cell's worst_s (server start 65 s, 5 s + prompt/1000 + new/50 per request, shutdown 15 s, nsys 3x + 30 s); plan = steps + freeze + release; est_s = half of worst_s is an ASSUMPTION until a window measures it"},
            "identity": identity, "decisions": DECISIONS, "ledger_untouched": ledger_state(),
            "superseded_v1_authorizations": {"ids": ["aa1a64b5", "d70391e4"], "rule": "they bind Campaign Q v1 hashes that no plan of any later campaign reproduces; no F plan reuses an experiment id, authorization step or hash of any ledger entry (tested)"},
            "precomputed_assumptions": gcs.PRECOMPUTED_ASSUMPTIONS[:1] + [f"{PACK_R0D} is where Campaign Q v2 staged the R0D pack (hash-verified on esnixi); no new pack is built",
                                                                          f"{VERDICT_HOST} is written by the owner after the F-02 evidence is read; F-03 and F-04 open with a step that refuses without it"],
            "host_python": gcs.HOST_PYTHON, "host_vars": {k: v for k, v in sorted(HOST_VARS_F.items())}, "plans": records, "reserve_plans": [], "windows": windows, "templates": [],
            "omitted": OMITTED, "window_order_rule": "windows are numbered by group (diagnosis, dflash2-performance, mtp); the first-fit of the controller's full-budget admission fills each group's windows in gate order"}
OMITTED = [
    {"id": "dflash2/depth-sweep", "reason": "the directive forbids repairing acceptance by changing depth, temperature or scheduler parameters; one depth (8, the pack default) is measured until the first draft is understood"},
    {"id": "dflash2/32K-128K", "reason": "context scaling of DFlash2 waits for an acceptance above noise at 8K"},
    {"id": "f-cells/per-class-replicates", "reason": "one request per class and context (k=0); the k=1 items are preserved in workloads.json for a later campaign"},
    {"id": "f-cells/mtp2nl-mtp4-32K-128K", "reason": "arms beyond s0, mtp2 (32K), mtp8 and the prompt-lookup pair at 8K are not scheduled: the window count is the cost"},
    {"id": "f-cells/256K", "reason": "generated, unscheduled: baseline_harness.precheck needs the 128K peak from F-05c first"},
    {"id": "f6-gpu", "reason": "Four Over Six stays the reserve plan q-07 of Campaign Q (no new GPU plan)"},
    {"id": "forced-oracle-dflash2", "reason": "a teacher-forced DFlash2 verification cell (--spec-oracle) is not scheduled: the proposal log separates sources and the F-02 shift scan decides alignment first"},
]
# ---------------------------------------------------------------- stage scripts
SMI, SMI_SHA = go.SMI, go.SMI_SHA
def stage_scripts(m: dict) -> dict[str, str]:
    keys = list(m["identity"]["engines"])
    short = "/".join(IDENT["engines"][k]["bin_sha256"][:8] for k in keys)
    eng = "\n".join(f"ENG_{k}={IDENT['engines'][k]['store_path']}; ENG_{k}_SHA={IDENT['engines'][k]['bin_sha256']}        # {LABEL[k]}" for k in keys)
    common = f"""MANIFEST_SHA=@HOST_MANIFEST_SHA@
ARCHIVE_SHA=@ARCHIVE_SHA@
TREE_SHA=@TREE_SHA@
CONTROLLER_SHA={go.sha("tools/wildfire/campaign.py")}
WRAPPER_SHA={go.sha("tools/deploy/qwen4-campaign.sh")}
SMI={SMI}
SMI_SHA={SMI_SHA}
PACK_R0=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt; PACK_R0_SHA_PREFIX={IDENT['pack']['r0']['sha256'][:8]}; PACK_R0_BYTES={IDENT['pack']['r0']['bytes']}
PACK_R0D={PACK_R0D}; PACK_R0D_SHA_PREFIX={IDENT['pack']['r0_dflash2']['sha256'][:8]}; PACK_R0D_BYTES={IDENT['pack']['r0_dflash2']['bytes']}
{eng}
fail() {{ echo "cf: $*; $ON_FAIL"; exit 1; }}
h() {{ sha256sum "$1" | cut -c1-64; }}
case "$MANIFEST_SHA$ARCHIVE_SHA$TREE_SHA" in *@*) fail "stage script identities are not bound (replace the three @...@ placeholders after the host freeze; docs/FIREBREAK_CAMPAIGN_F_OWNER_REQUEST.md)";; esac
[ "$(h $M)" = $MANIFEST_SHA ] || fail "host manifest changed"
[ "$(cat $R/.foxfire-archive-sha256)" = $ARCHIVE_SHA ] || fail "repository is not archive $ARCHIVE_SHA"
[ "$(cd $R && find . -type f ! -path ./docs/QUANTIZATION_EXECUTION_LEDGER.md ! -name .foxfire-archive-sha256 -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)" = $TREE_SHA ] || fail "repository tree differs from archive $ARCHIVE_SHA"
[ "$(h $R/tools/wildfire/campaign.py)" = $CONTROLLER_SHA ] || fail "controller changed"
[ "$(h $R/tools/deploy/qwen4-campaign.sh)" = $WRAPPER_SHA ] || fail "campaign wrapper changed"
for e in {' '.join(keys)}; do eval "p=\\$ENG_$e; s=\\$ENG_${{e}}_SHA"; [ "$(h $p/bin/basalt)" = "$s" ] || fail "engine $e binary is not $s"; done
[ "$(stat -c %s $PACK_R0)" = $PACK_R0_BYTES ] || fail "R0 pack size changed"
[ "$(stat -c %s $PACK_R0D)" = $PACK_R0D_BYTES ] || fail "R0D pack size changed (copy it to the host and hash-verify it first: sha256sum must start with $PACK_R0D_SHA_PREFIX)"
for g in current booted; do [ "$(readlink -f /run/$g-system/sw/bin/nvidia-smi)" = $SMI ] || fail "$g-system nvidia-smi is not $SMI"; done
[ "$(h $SMI)" = $SMI_SHA ] || fail "nvidia-smi binary changed"
grep -q " 620.85.02 " /proc/driver/nvidia/version || fail "loaded driver is not 620.85.02"
ID="manifest=$MANIFEST_SHA archive=$ARCHIVE_SHA controller=$CONTROLLER_SHA packs=$PACK_R0_SHA_PREFIX/$PACK_R0D_SHA_PREFIX engines={short}"
"""
    need = " ".join(sorted(f"FOXFIRE_ENGINE_BIN{SUFFIX[k]}" for k in keys if k != "A")) + " FOXFIRE_PACK_DFLASH2"
    nwin = len(m["windows"])
    auth = ("#!/usr/bin/env bash\n# FIREBREAK Campaign F: records one single-use authorization per frozen plan of ONE window (`cf-authorize.sh <window> \"<owner name>\" \"<note>\"`), each scoped to\n"
            "# (gpu:<id>, <id>, host plan_sha256) from the host manifest. Windows are independently authorizable: a window's plans only. Refuses unless the manifest, repository archive and tree,\n"
            "# controller, wrapper, the engine binaries, both packs' sizes and nvidia-smi are the identities below (the three @...@ values are bound after the host freeze). Touches nothing but the ledger.\n"
            f"set -euo pipefail\nW=${{1:?usage: cf-authorize.sh <window 1..{nwin}> \"<owner name>\" \"<note>\"}}; name=${{2:?owner name}}; note=${{3:?note}}\n"
            f"case \"$W\" in {'|'.join(str(i) for i in range(1, nwin + 1))}) ;; *) echo \"cf: window must be 1..{nwin}\"; exit 1;; esac\nON_FAIL=\"nothing recorded\"\n"
            "M=/var/lib/foxfire/stage/cf-host-frozen-plans.json\nR=/var/lib/foxfire/repo\n" + common +
            "cd $R\nexec runuser -u vllm -- env -i PATH=/run/current-system/sw/bin PYTHONDONTWRITEBYTECODE=1 " + gcs.HOST_VARS["FOXFIRE_PY"] + " -c '\n"
            "import json, sys; sys.path.insert(0, \"tools\"); import foxfire_env; from foxfire_quantize import ledger\nm = json.load(open(sys.argv[4]))\n"
            "for p in [p for p in m[\"plans\"] if p[\"window\"] == int(sys.argv[3])]:\n    e = ledger.record_authorization(p[\"authorization_step\"], sys.argv[1], note=sys.argv[2], experiment_id=p[\"experiment_id\"], plan_sha256=p[\"plan_sha256\"])\n"
            "    print(\"recorded\", e[\"auth_id\"], p[\"experiment_id\"], e[\"plan_sha256\"])' \"$name\" \"$note; window $W; $ID\" \"$W\" \"$M\"\n")
    win = ("#!/usr/bin/env bash\n# FIREBREAK Campaign F: ONE maintenance window per run, `cf-window.sh <N>`, each with the absolute deadline T0 + 2,700 s. Stops inkling2-rtx once, runs that window's frozen plans\n"
           "# in manifest order through the controller (full-budget admission, 210 s restoration reserve), restores and verifies production on any end. Refuses before anything is stopped unless\n"
           "# every identity below matches. No plan profiles with Nsight Compute, so the unit keeps its normal user. tools/deploy/qwen4-window.sh is not edited.\n"
           f"set -euo pipefail\nON_FAIL=\"nothing was changed\"\nW=${{1:?usage: cf-window.sh <window 1..{nwin}>}}\ncase \"$W\" in {'|'.join(str(i) for i in range(1, nwin + 1))}) ;; *) echo \"cf: window must be 1..{nwin}\"; exit 1;; esac\n"
           "M=/var/lib/foxfire/stage/cf-host-frozen-plans.json\nR=/var/lib/foxfire/repo\n" + common +
           f"for v in {need}; do grep -q \"^$v=\" /var/lib/foxfire/stage/campaign.env || fail \"campaign.env lacks $v\"; done\n"
           "export WINDOW_SH=/nix/store/wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window/bin/qwen4-window\n"
           "export CAMPAIGN_ENV_FILE=/var/lib/foxfire/stage/campaign.env REPO_ROOT=$R\n"
           "export FOXFIRE_PY=" + gcs.HOST_VARS["FOXFIRE_PY"] + " PYTHONDONTWRITEBYTECODE=1\n"
           "export FL_SANDBOX=1\ncd $R\nexec bash tools/deploy/qwen4-campaign.sh run \"$M\" \"$W\" " + str(CAP_S) + "\n")
    return {"cf-authorize.sh": auth, "cf-window.sh": win}
# ---------------------------------------------------------------- owner request
def load_staged() -> dict | None:
    return json.loads(STAGED.read_text()) if STAGED.exists() else None
BASE_SERVER = {"--draft-log": None, "--python": "${FOXFIRE_SERVE_PY}/bin/python3", "--port": str(PORT), "--prefill": "256", "--gpu": "0", "--vram-reserve-mib": "1024", "--expert-profile": gsc.PROFILE}
DROP_CLIENT = ("--base-url", "--out", "--draft-log", "--workloads")
def drop_pairs(a: list[str], names: dict | tuple, values: bool) -> list[str]:
    out, i = [], 0
    while i < len(a):
        if a[i] in names and i + 1 < len(a) and (not values or names[a[i]] is None or names[a[i]] == a[i + 1]):
            i += 2
        else:
            out.append(a[i])
            i += 1
    return out
def command_of(step_argv: list[str]) -> str:
    """The step's command after the harness `--`, with the arguments every cell shares left out (they are listed once in the request): per-cell paths under the run root, the base URL, the common server flags."""
    if "--" not in step_argv:                             # a version step has no harness
        return " ".join(step_argv)
    a = step_argv[step_argv.index("--") + 1:]
    if "--" in a:                                         # a client with the server as its child
        client, server = a[:a.index("--")], a[a.index("--") + 1:]
        client = drop_pairs(client, DROP_CLIENT, False)
    else:
        client, server = None, a
    if len(server) > 2 and server[1] == "serve":
        server = server[:3] + drop_pairs(server[3:], BASE_SERVER, True)
    return (" ".join(client) + " -- " if client else "") + " ".join(server)
def render_request(m: dict, manifest_sha: str, staged: dict | None = None) -> str:
    st = staged or {}
    plans, wins, ids = m["plans"], m["windows"], m["identity"]
    o = [f"# FIREBREAK Campaign F: owner authorization request (NOT AUTHORIZED, NOT RECORDED, {'HOST-FROZEN' if st else 'NOT HOST-FROZEN'})", "",
         f"Generated by `tools/wildfire/gen_campaign_f.py` from `results/wildfire/campaign-f/frozen-plans.json` (SHA-256 `{manifest_sha}`); a test fails if they disagree. Nothing here is a GPU authorization. "
         + ("Staged and host-frozen on esnixi (`results/wildfire/campaign-f/staged-identities-v1.json`, `docs/FIREBREAK_CAMPAIGN_F_STAGED_IDENTITIES.md`)." if st else "Host hashes read **filled at staging** until the host freeze."), "",
         "## What is asked", "",
         f"{len(wins)} independent maintenance windows on esnixi, each with an **absolute maximum outage of {CAP_S:,} s** and one single-use authorization per plan. Each window stops `inkling2-rtx.service` once, runs its plans under the "
         "unchanged controller and restores and verifies production on any end. They are authorized separately, in this order of information value:", "",
         "| Window | Group | Gates (plan ids) | Admission needs | Slack | Run root |", "|---|---|---|---:|---:|---|"]
    for w in wins:
        o.append(f"| {w['index']} | {w['group']} | {', '.join(f'{g} (`{p}`)' for g, p in zip(w['gates'], w['plans']))} | {w['core_worst_case_admission_s']:,} s | {w['core_slack_s']:,} s | `{w['run_root']}` |")
    o += ["", "Rules of independence:", "",
          "1. **Window 1 (F-01, F-02) is diagnosis only.** It measures no performance. Run it first; read the F-02 evidence offline (CPU): `dflash2_oracle.py` compare and replay, `proposal_analysis.py`, then "
          f"`tools/wildfire/f_gates.py write-verdict --analysis PA.json --repr R.json ... --out {VERDICT_HOST}`.",
          f"2. **Window 2 (F-03, F-04) is authorized only after that verdict is `proceed`.** Both plans open with `f_gates.py precondition`, which refuses when the file is absent or says `stop`. A fundamental correctness defect found by F-02 means window 2 is not requested.",
          "3. **Windows 3 onward (F-05..F-07) are MTP only** (engines UP and UPDIAG) and do not wait for windows 1 and 2.", "",
          "## Frozen gates and exact commands", "",
          "Every plan passed `tools/wildfire/cli_conformance.py` (CPU, `check` reports 0 errors) before it was written. Each cell is a controller step wrapped by `tools/wildfire/baseline_harness.py`. Shared arguments are left out of the lines below and are the same in every cell: "
          "the client's `--base-url http://127.0.0.1:18190`, `--out` and `--draft-log` under `${FOXFIRE_RUN_ROOT}/<cell>/`, `--workloads results/wildfire/firebreak/workloads`, and the server flags "
          f"`--python ${{FOXFIRE_SERVE_PY}}/bin/python3 --port {PORT} --prefill 256 --gpu 0 --vram-reserve-mib 1024 --expert-profile ${{FOXFIRE_REPO_ROOT}}/results/firstlight/expert-profile-qwen4exp-40x256.prof` (a different `--prefill` is shown). "
          "The full argv of every step is in `recipes/foxfire/wildfire/campaign-f/<plan>.yaml`.", ""]
    for p in plans:
        o += [f"### {p['gate']} `{p['experiment_id']}` (window {p['window']}, worst-case plan {p['estimate_s']:,} s, admission {round(p['admission_total_s']):,} s)", ""]
        if p["depends_on"]:
            o += [f"Depends on: **{p['depends_on']}** (not authorized by default).", ""]
        o += [PLAN_DEFS[[d['gate'] for d in PLAN_DEFS].index(p['gate'])]["desc"], ""]
        spec = yaml.safe_load((ROOT / p["spec_path"]).read_text())
        for c, rec in zip(spec["commands"], p["cells"]):
            o.append(f"- `{c['id']}` ({rec['timeout_s']} s): `{command_of(c['argv'])}`" + (f" env `{json.dumps({k: v for k, v in c['env'].items() if k.startswith('BASALT_')}, sort_keys=True)}`" if any(k.startswith("BASALT_") for k in c["env"]) else ""))
        o += ["", f"Control: {p['control']}", ""]
    o += ["## Identities", "", "| | |", "|---|---|"]
    for k, v in ids["engines"].items():
        o.append(f"| Engine {k}: {v['what']} | `{v['out']}`, `bin/basalt` SHA-256 `{v['bin_sha256'][:8]}...`, NAR `{st.get('engine_nar', {}).get(k, v['nar_hash'])}`, closure `{v['closure_manifest']}` |")
    o += [f"| Pack R0 | `/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt`, SHA-256 `{ids['pack_sha256'][:8]}...`, {ids['pack_bytes']:,} B (unchanged) |",
          f"| Pack R0D | `{ids['pack_dflash2_host_path']}`, SHA-256 `{ids['pack_dflash2_sha256'][:8]}...`, {ids['pack_dflash2_bytes']:,} B (unchanged; no new pack is needed: the drafter section equals the checkpoint) |",
          "| Controller | `tools/wildfire/campaign.py` (`d37f3add`), `qwen4-campaign.sh` and `qwen4-window.sh` are unchanged; a test asserts it |",
          f"| Manifest | `{m['campaign_id']}`; precomputed manifest SHA-256 `{manifest_sha[:16]}...`; host manifest `/var/lib/foxfire/stage/cf-host-frozen-plans.json` SHA-256 " + (f"`{st['host_manifest_sha256']}`" if st else "**filled at staging**") + " |",
          ("| Repository archive and tree digest | `git archive` of `" + st["archive_commit"] + "`, SHA-256 `" + st["archive_sha256"] + "`; tree digest `" + st["tree_digest"] + "` |" if st else "| Repository archive and tree digest | **filled at staging** |"),
          ("| Host plan_sha256 | " + "; ".join(f"`{k}` `{v}`" for k, v in st["host_plan_sha256"].items()) + " |" if st else "| Host plan_sha256 | **filled at staging** |"),
          "| Ledger | append-only; Campaign Q v1 authorizations `aa1a64b5` and `d70391e4` bind no F plan and stay unusable; this request records nothing |", "",
          "Authorize one window at a time: `/var/lib/foxfire/stage/cf-authorize.sh <window> \"<owner>\" \"<note>\"`, then `/var/lib/foxfire/stage/cf-window.sh <window>`. The GPU must have no foreign compute process (close Discord or any desktop application using it).", "",
          "## Not authorized", "",
          "Any GPU use outside these plans; a second run of any plan; production promotion of any candidate (UP, UPDF, MTP, DFlash2, NVFP4 KV); changes to Inkling, its unit, files or routing, the driver, NixOS, OmniRoute, "
          "profiling permissions or page-cache state; publishing. Results are classified by evidence only; acceptance is evaluated by a person.", ""]
    return "\n".join(o)
def main() -> int:
    m = make()
    RES_DIR.mkdir(parents=True, exist_ok=True)
    text = json.dumps(m, indent=1, sort_keys=True) + "\n"
    MANIFEST.write_text(text)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    for name, t in stage_scripts(m).items():
        (STAGE_DIR / name).write_text(t)
    REQUEST_DOC.write_text(render_request(m, hashlib.sha256(text.encode()).hexdigest(), load_staged()))
    print(f"wrote {MANIFEST.relative_to(ROOT)}: {len(m['plans'])} plans in {len(m['windows'])} windows")
    for w in m["windows"]:
        print(f"  window {w['index']} ({w['group']}): {w['gates']} worst-case admission {w['core_worst_case_admission_s']} s of {CAP_S} s (slack {w['core_slack_s']} s), expected {w['expected_s']} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())

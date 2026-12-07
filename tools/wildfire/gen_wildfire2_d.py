#!/usr/bin/env python3
"""Plans D1 (BF16) and D2 (NVFP4) (WILDFIRE II section 6): DFlash2 performance qualification, corrected successors to the held F-03/F-04. Data only: nothing here starts an engine or a server.
  gen_wildfire2_d.py [--check]      writes results/wildfire/wildfire2/plan-d1-cells.json and plan-d2-cells.json; --check exits 1 on a difference
Successors, not continuations: new plan ids (`wf2-d1-dflash2-bf16-v1`, `wf2-d2-dflash2-nvfp4-v1`), new cell ids, a new engine identity (UPW2) and a new precondition. The held F-03/F-04 plans, their
hashes and their authorizations are neither read nor referenced by a cell; the F-02 verdict file is not consulted. D1 and D2 are independently authorizable: each carries its own direct, direct-control
and MTP2 arms in its own window, so neither needs the other's evidence.
Preconditions (the first step of each plan, `wildfire2_gates.py precondition`, exit 5 when unmet): the Plan C verdict is `proceed` (proposal reconciliation per request and the drafter unchanged by the
identities) and the numerical qualification file names THIS weight representation and is `proceed`. D1 has its (H-03, arithmetic replay, BF16). D2 has none yet: results/wildfire/wildfire2/numerical-nvfp4.json
does not exist, so D2's first step refuses until an NVFP4 first-draft capture and independent replay produce it.
Arms (same pack R0D, same engine UPW2 with every instrumentation variable unset except where stated, same KV precision and context per label, temperature 0, prompt lookup as each arm's own default except
DFlash2, which runs with `--suffix-draft 0` so every proposal is the drafter's): direct (`--spec 0`), direct-control (the same again: the reproducibility control of the equivalence check), MTP2, DFlash2 depth 8.
Workloads: the spec workload classes novel_code, multi_file_edit, debugging, tool_selection, structured_json, reasoning (the six novel classes) and repo_copy (copy-heavy: its own table, never in an aggregate with the
others) at 8K and 32K; graded task_eval tasks (structured, tool call, coding, retrieval needles at 8K and 32K) for task quality; 128K (stage D3) only after the 8K and 32K equivalence and bench gates pass.
Correctness is end to end, not arithmetic: `spec_equivalence.py` compares the speculative outputs with direct decoding of the same target configuration, with the direct-control run and the verification
invariants of every window of the instrumented DFlash2 task cell. A divergence is a finding, not noise."""
from __future__ import annotations
import argparse
import json
import math
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_campaign_f as gcf  # noqa: E402
import gen_f_cells as gf  # noqa: E402
import gen_gridlock_cells_h as ggh  # noqa: E402,F401  (registers UPGL, the base engine of UPW2)
import gen_server_cells as gsc  # noqa: E402
import gen_dflash2_cells_g as gdg  # noqa: E402
import gen_gridlock_cells as ggc  # noqa: E402
import o2_cells  # noqa: E402
import runtime_context as rctx  # noqa: E402
import wildfire2_engine as w2e  # noqa: E402
OUTDIR = ROOT / "results" / "wildfire" / "wildfire2"
RUNROOT, PORT = gcf.RUNROOT, gcf.PORT
STAGE = "/var/lib/foxfire/stage"
C_VERDICT = f"{STAGE}/wf2c-verdict.json"
REVISIONS = ("v1", "v2")
# FLIGHTCHECK revision v2: new plan ids, the Plan C v2 verdict (a different file name, so no earlier verdict can satisfy the precondition) bound by plan id, evidence paths from the runtime context.
# v1 reproduces the frozen WILDFIRE II data byte for byte. The revision is module state because every builder below derives ids from it; `set_revision` is the only writer.
REV = "v1"
C_PLAN_V2 = "wf2-c-proposal-reconcile-v2"
C_VERDICT_V2 = f"{STAGE}/wf2c-v2-verdict.json"
def set_revision(rev: str) -> None:
    global REV
    assert rev in REVISIONS, rev
    REV = rev
def pid(p: str) -> str:
    return PLANS[p]["pid"] if REV == "v1" else PLANS[p]["pid"][:-2] + REV
def c_verdict() -> str:
    return C_VERDICT if REV == "v1" else C_VERDICT_V2
def stage_pid(p: str, stage: str) -> str:
    """The id of the spec that executes `stage`: D-A is the plan, D3 its own `-128k-` plan (the harness writes <run root>/<executed plan id>/<step>.stdout)."""
    return pid(p) if stage != "D3" else pid(p)[:-3] + "-128k" + pid(p)[-3:]
PLANS = {"D1": {"weights": "bf16", "pid": "wf2-d1-dflash2-bf16-v1", "numerical": "results/wildfire/wildfire2/numerical-bf16.json"},
         "D2": {"weights": "nvfp4", "pid": "wf2-d2-dflash2-nvfp4-v1", "numerical": "results/wildfire/wildfire2/numerical-nvfp4.json"}}
LABELS = ("8K", "32K")
D3_CLASSES = ("novel_code", "debugging", "repo_copy")
ARMS = {"direct": {"spec": 0, "drafter": None}, "direct-ctl": {"spec": 0, "drafter": None}, "mtp2": {"spec": 2, "drafter": "mtp"}, "dflash2": {"spec": 8, "drafter": "dflash2"}}
QUALITY_CTX = 32768                                  # the 32K retrieval needles fit; the 8K tasks run at the same context
GRADED_IDS = [t["id"] for t in gf.te.STRUCTURED + gf.te.TOOL_CALLS + gf.te.CODING] + [t["id"] for t in gf.te.retrieval_tasks_v2()]
WL = ggc.WL2                                         # the corrected workloads (Campaign H H-06/H-07): every item fits its context with CTX_SLACK
HOST_FILES = ["tools/wildfire/spec_bench_client.py", "tools/wildfire/gen_spec_workloads.py", "tools/wildfire/spec_counters.py", "tools/wildfire/throughput_accounting.py"]
def budget_s(est_s: float, fixed: int = 600) -> int:
    return int(math.ceil((est_s * 1.5 + fixed) / 300.0) * 300)
def extra_flags(arm: str, w: str, kv: str) -> list[str]:
    if arm in ("direct", "direct-ctl"):
        return ["--kv", kv]
    if arm == "mtp2":
        return ["--kv", kv, "--drafter", "mtp"]
    return gcf.dflash2_extra(w, lookup=False, kv=kv)
def server(arm: str, w: str, ctx: int, kv: str, draft_log: str | None) -> list[str]:
    return gcf.server_cmd(w2e.KEY, gcf.PACK_R0D_VAR, ARMS[arm]["spec"], extra_flags(arm, w, kv), draft_log if ARMS[arm]["spec"] >= 2 else None, ctx, 1)
def controls(note: str) -> dict:
    c = gcf.controls(note)
    c["engine_identity"] = "UPW2 (UPGL + patch 0019); every instrumentation variable unset in the throughput cells, so the dispatch is UPGL's, which is UPDF's (H-01 off/host 1.0004)"
    c["matched_arms"] = "the four arms of a context run on the same pack, engine, KV precision, context, prefill chunk (256), expert profile and prompts; only --spec, --drafter and the DFlash2 weight flag differ"
    return c
def bench_cell(p: str, label: str, arm: str, items: list[dict], stage: str) -> dict:
    w, pid_ = PLANS[p]["weights"], pid(p)
    b = gf.BENCH[label]
    cid = f"wf2{p.lower()}-{label.lower()}-{arm}"
    dl = f"{RUNROOT}/{cid}/{cid}.draft.log"
    ids = [e["id"] for e in items]
    argv = ["${FOXFIRE_PY}", "tools/wildfire/spec_bench_client.py", "--base-url", f"http://127.0.0.1:{PORT}", "--workloads", WL, "--arm", f"{arm}" + (f"-{w}" if arm == "dflash2" else ""),
            "--label", label, "--items", ",".join(ids), "--out", f"{RUNROOT}/{cid}/bench.json", "--draft-log", dl, "--done-log", f"{RUNROOT}/{cid}/bench.server.stdout", "--"] + server(arm, w, b["ctx"], b["kv"], dl)
    env: dict = {}
    if arm == "dflash2":            # isolated HOME (the engine log the loader check reads) and the log-only proposal log the serve-check needs; no scheduler-event or reasons variable
        env = {"HOME": "${RUN}/home", "XDG_CACHE_HOME": "${RUN}/home/.cache", "BASALT_QWEN4_PROPOSAL_LOG": f"{RUNROOT}/{cid}/proposals.jsonl"}
    est, worst = gf.bounds(gf.LOAD_S + gf.STOP_S + sum(gf.request_seconds(e["n_prompt_tokens"], e["max_new"]) for e in items))
    spec = ARMS[arm]["spec"]
    asr = ["server healthy, SIGINT exit 0 (server_stop in bench.json)", "every request counts_valid (usage present, status 200); actual prompt tokens within 3 % of n_prompt_tokens (else excluded)",
           "workload identity valid for every request; done_matched true for every request",
           "no scheduler-event, reasons or expert-counter variable in the environment; the DFlash2 arm sets only its isolated HOME and the log-only proposal log (one JSON line per window, the record kind "
           "--draft-log already writes in every speculative arm)"]
    if arm == "dflash2":
        asr += ["no prompt-lookup window (`--suffix-draft 0`): the third column of every draft-log window is 0", f"largest W in the draft log <= {spec}",
                f"the engine log names `requested={w} loaded={w}` (the step {cid}-repr)"]
    elif spec:
        asr.append(f"largest W in the draft log <= {min(spec + 2, 8)}")
    else:
        asr.append("no drafter is loaded (--spec 0); every DONE line has 0 drafts offered")
    c = {"id": cid, "feat": "FOXFIRE-WILDFIRE2-" + p, "kind": "spec-benchmark", "comparison": True, "engine_key": w2e.KEY, "mode": "serve", "plan": p, "plan_id": pid_, "stage": stage, "argv": argv,
            "env": env, "arm": arm, "context": label, "kv": b["kv"], "server_log": "${RUN}/bench.server", "inputs": HOST_FILES + [f"{WL}/workloads.json", gsc.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")] + [f"{WL}/{i}.json" for i in ids],
            "est_s": est, "worst_s": worst, "evidence_class": "qualified performance", "controls": controls(b["kv"]), "assertions": asr,
            "acceptance": ["per request, from the server's done line (throughput_accounting.account_bench_request; the client's event-span rate is reported beside it, uncorrected): committed-token decode tok/s, TTFT, end-to-end latency, "
                           "finish reason; from the draft log (spec_counters.parse_draft_log): natural acceptance, committed tokens per round (accepted + 1), and the full round cost = pre + window + post ms of every round",
                           "the six novel classes and repo_copy are separate tables; a novel request measured copy-like (4-gram recoverability >= 0.5) is reclassified, not averaged"],
            "workload": {"spec": spec, "drafter": ARMS[arm]["drafter"], "dflash2_weights": w if arm == "dflash2" else None, "prompt_lookup": arm != "dflash2" and spec > 0, "kv": b["kv"], "max_context": b["ctx"], "max_running": 1,
                         "requests": ids, "prompt_ids_sha256": {e["id"]: e["ids_sha256"] for e in items}, "prompt_tokens": {e["id"]: e["n_prompt_tokens"] for e in items}, "max_tokens": {e["id"]: e["max_new"] for e in items},
                         "workloads": WL, "natural_windows_required": 3 if arm == "dflash2" else None, "forced_proposals": False},
            "preflight": dict(ggc.DECLARE, evidence=[f"{RUNROOT}/{cid}/bench.json", f"{RUNROOT}/{cid}/bench.server.stdout"] + ([env["BASALT_QWEN4_PROPOSAL_LOG"]] if env else []))}
    if env:
        c["isolated_home"] = f"{gcf.gs.RUN}/{cid}/home"
        c["mkdirs"] = [f"{RUNROOT}/{cid}/home/.cache"]
        c["first_prompt_tokens"] = items[0]["n_prompt_tokens"]
    return c
def loader_cells(server: dict, p: str, prompt_tokens: int) -> tuple[dict, dict]:
    """(provenance stamp, serve-check) around a DFlash2 server cell: the engine log under the cell's isolated HOME names the requested weights, and >= 3 natural windows were consumed by the verifier."""
    pre, post = gdg.prov_cell(server, prompt_tokens), gdg.check_cell(server, PLANS[p]["weights"])
    for x in (pre, post):
        x.update(engine_key=w2e.KEY, plan_id=pid(p))
        if server.get("stage"):
            x["stage"] = server["stage"]
    return pre, post
def quality_cell(p: str, arm: str) -> dict:
    w, pid_ = PLANS[p]["weights"], pid(p)
    cid = f"wf2{p.lower()}-q-{arm}"
    dl = f"{RUNROOT}/{cid}/{cid}.draft.log"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/task_eval.py", "run", "--base-url", f"http://127.0.0.1:{PORT}", "--out", f"{RUNROOT}/{cid}", "--tasks", ",".join(GRADED_IDS), "--"] + server(arm, w, QUALITY_CTX, "fp16", dl)
    env: dict = {}
    if arm == "dflash2":
        env = {"HOME": "${RUN}/home", "XDG_CACHE_HOME": "${RUN}/home/.cache", "BASALT_QWEN4_PROPOSAL_LOG": f"{RUNROOT}/{cid}/proposals.jsonl", "BASALT_QWEN4_PROPOSAL_IDS": "1",
               "BASALT_QWEN4_DFLASH2_REASONS": f"{RUNROOT}/{cid}/reasons.jsonl"}
    est, worst = gf.bounds(gf.LOAD_S + gf.STOP_S + 120 + len(GRADED_IDS) * 12 + 2 * gf.request_seconds(32768, 64))
    asr = ["server healthy, SIGINT exit 0", f"{len(GRADED_IDS)} graded tasks (structured, tool call, coding, retrieval needles at 8K and 32K), greedy, sequential; a missing output is a failed task, never skipped"]
    if arm == "dflash2":
        asr += ["the proposal log holds v2 window lines and pass lines (the identities are what lets `requests` close every request); no forced or corrupted proposal; prompt lookup off",
                f"the engine log names `requested={w} loaded={w}`"]
    c = {"id": cid, "feat": "FOXFIRE-WILDFIRE2-" + p, "kind": "task-quality", "comparison": True, "engine_key": w2e.KEY, "mode": "serve", "plan": p, "plan_id": pid_, "stage": "D-A", "argv": argv, "env": env, "arm": arm,
         "server_log": "${RUN}/server", "inputs": ["tools/wildfire/task_eval.py", gsc.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")], "est_s": est, "worst_s": worst, "evidence_class": "measured numerical correctness",
         "controls": controls("fp16 KV, context 32768 for every arm"), "assertions": asr,
         "acceptance": ["task_eval grades every task by its kind: the pass rate per kind and per arm is the task-quality measure",
                        "outputs.json is the input of spec_equivalence.py: direct is the reference, direct-ctl its reproducibility control, dflash2 the candidate"],
         "workload": {"spec": ARMS[arm]["spec"], "drafter": ARMS[arm]["drafter"], "dflash2_weights": w if arm == "dflash2" else None, "kv": "fp16", "max_context": QUALITY_CTX, "max_running": 1, "tasks": GRADED_IDS,
                      "natural_windows_required": 3 if arm == "dflash2" else None, "forced_proposals": False},
         "preflight": {"output_tokens": "usage.completion_tokens", "eos": "stop_or_length", "evidence": [f"{RUNROOT}/{cid}/report.json", f"{RUNROOT}/{cid}/outputs.json"] + ([env["BASALT_QWEN4_PROPOSAL_LOG"]] if env else [])}}
    if env:
        c["isolated_home"] = f"{gcf.gs.RUN}/{cid}/home"
        c["mkdirs"] = [f"{RUNROOT}/{cid}/home/.cache"]
    return c
def cpu(cid: str, p: str, argv: list[str], assertions: list[str], inputs: list[str], outputs: list[str] | None = None, worst: int = 30) -> dict:
    c = gcf.cpu_cell(cid, "FOXFIRE-WILDFIRE2-" + p, p, argv, assertions, inputs, outputs, worst)
    c["engine_key"], c["plan_id"] = w2e.KEY, pid(p)
    return c
def precondition_cell(p: str) -> dict:
    w = PLANS[p]["weights"]
    argv = ["${FOXFIRE_PY}", "tools/wildfire/wildfire2_gates.py", "precondition", "--c-verdict", c_verdict(), "--numerical", PLANS[p]["numerical"], "--weights", w, "--plan", pid(p)]
    if REV != "v1":
        argv += ["--c-plan", C_PLAN_V2]
    c = cpu(f"wf2{p.lower()}-precondition", p, argv,
            [f"exit 0 only when {c_verdict()} (Plan C: per-request proposal reconciliation closed and the drafter unchanged by the identities) is `proceed` AND {PLANS[p]['numerical']} names weights {w!r} and is `proceed`",
             "exit 5 refuses the whole plan before any server starts; the held F-03/F-04 authorizations and the F-02 verdict file are neither read nor consumed"],
            ["tools/wildfire/wildfire2_gates.py", PLANS[p]["numerical"]])
    c["precondition"] = {"plan_c_verdict": c_verdict(), **({"plan_c_plan_id": C_PLAN_V2} if REV != "v1" else {}), "numerical": PLANS[p]["numerical"], "numerical_exists_now": (ROOT / PLANS[p]["numerical"]).is_file()}
    return c
def vram_cell(srv: dict) -> dict:
    cid = srv["id"]
    if REV == "v1":
        argv = ["${FOXFIRE_PY}", "tools/wildfire/vram_measure.py", "check", "--gpu-jsonl", f"{RUNROOT}/{srv['plan_id']}/{cid}.stdout.gpu.jsonl", "--home", f"{RUNROOT}/{cid}/home", "--json", f"{RUNROOT}/{cid}-vram/vram.json"]
    else:      # the GPU samples path is the runtime context's (executed plan id of the stage); no HOME is guessed: a HOME that no step used was the E-A defect
        ctx = rctx.RuntimeContext(rctx.RUNROOT_VAR, stage_pid(srv["plan"], srv.get("stage", "D-A")), cid)
        argv = ["${FOXFIRE_PY}", "tools/wildfire/vram_measure.py", "check", "--gpu-jsonl", ctx.gpu_jsonl, "--json", ctx.vram_json]
    return cpu(f"{cid}-vram", srv["plan"], argv, ["exit 0 only when the step was sampled (>= 20 samples) and the minimum free VRAM is at least the 1,024 MiB safety reserve; vram.json holds peak and minimum free per arm"],
               ["tools/wildfire/vram_measure.py"], [f"{RUNROOT}/{cid}-vram/vram.json"])
def equiv_cell(p: str, name: str, ref: str, cand: str, ctl: str, proposals: str, out: str) -> dict:
    argv = ["${FOXFIRE_PY}", "tools/wildfire/spec_equivalence.py", "check", "--reference", ref, "--candidate", cand, "--control", ctl, "--proposals", proposals, "--json", out]
    return cpu(f"wf2{p.lower()}-equiv-{name}", p, argv,
               ["exit 0 only for verdict `equivalent`: every DFlash2 output equals direct decoding of the same target configuration, the direct-control run reproduces the reference, and every window of the "
                "instrumented DFlash2 task run obeys the verification invariants (committed = the verifier's picks; accepted = the longest agreeing prefix)",
                "a `divergent` or `inconclusive` verdict is reported with the first differing character; it is never averaged away and never closes the correctness gate"],
               ["tools/wildfire/spec_equivalence.py"], [out])
def requests_cell(p: str) -> dict:
    d = f"{RUNROOT}/wf2{p.lower()}-q-dflash2"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/dflash2_reconcile.py", "requests", "--proposals", f"{d}/proposals.jsonl", "--report", f"{d}/report.json", "--stdout", f"{d}/server.stdout",
            "--reasons", f"{d}/reasons.jsonl", "--json", f"{RUNROOT}/wf2{p.lower()}-requests/requests.json"]
    return cpu(f"wf2{p.lower()}-requests", p, argv, ["exit 0 only when every request of the instrumented DFlash2 task run closes exactly (v2 mode): delivered = picks sent + injected, every pass begun and ended, no skipped or overlapping record"],
               ["tools/wildfire/dflash2_reconcile.py"], [f"{RUNROOT}/wf2{p.lower()}-requests/requests.json"])
def items_for(idx: dict, label: str, classes=None) -> list[dict]:
    return sorted((e for e in idx.values() if e["label"] == label and e["k"] == 0 and e["scheduled"] and (classes is None or e["cls"] in classes)), key=lambda e: e["id"])
def plan_cells(p: str) -> dict[str, list[dict]]:
    w = PLANS[p]["weights"]
    idx = json.loads((ROOT / WL / "workloads.json").read_text())["items"]
    q = {a: quality_cell(p, a) for a in ARMS}
    stage_a = [precondition_cell(p)]
    qpre, qpost = loader_cells(q["dflash2"], p, gdg.CO_FIZZ_PROMPT_TOKENS)            # co-fizz is one of the graded tasks; its served prompt is 84 tokens (Campaign H H-02)
    stage_a += [q[a] for a in ("direct", "direct-ctl", "mtp2")] + [qpre, q["dflash2"], qpost]
    stage_a.append(requests_cell(p))
    outs = lambda a: f"{RUNROOT}/{q[a]['id']}/outputs.json"          # noqa: E731
    prop = f"{RUNROOT}/{q['dflash2']['id']}/proposals.jsonl"
    stage_a.append(equiv_cell(p, "tasks", outs("direct"), outs("dflash2"), outs("direct-ctl"), prop, f"{RUNROOT}/wf2{p.lower()}-equiv-tasks/equiv.json"))
    equiv_files, bench_files = [f"{RUNROOT}/wf2{p.lower()}-equiv-tasks/equiv.json"], []
    for label in LABELS:
        items = items_for(idx, label)
        cells = {a: bench_cell(p, label, a, items, "D-A") for a in ARMS}
        bpre, bpost = loader_cells(cells["dflash2"], p, cells["dflash2"]["first_prompt_tokens"])
        stage_a += [cells[a] for a in ("direct", "direct-ctl", "mtp2")] + [bpre, cells["dflash2"], bpost]
        b = lambda a: f"{RUNROOT}/{cells[a]['id']}/bench.json"      # noqa: E731
        eq = f"{RUNROOT}/wf2{p.lower()}-equiv-{label.lower()}/equiv.json"
        stage_a.append(equiv_cell(p, label.lower(), b("direct"), b("dflash2"), b("direct-ctl"), prop, eq))
        equiv_files.append(eq)
        bench_files += [b(a) for a in ARMS]
    servers = [c for c in stage_a if c["mode"] == "serve"]
    stage_a += [vram_cell(c) for c in servers]
    gate = cpu(f"wf2{p.lower()}-d3-gate", p, ["${FOXFIRE_PY}", "tools/wildfire/wildfire2_gates.py", "d3-gate", "--equivalence", *equiv_files, "--bench", *bench_files],
               ["exit 0 only when every 8K and 32K equivalence verdict is `equivalent` and every 8K and 32K bench has valid counts, matched done lines and a clean server stop; exit 5 skips stage D3"],
               ["tools/wildfire/wildfire2_gates.py"])
    d3_items = items_for(idx, "128K", D3_CLASSES)
    d3b = {a: bench_cell(p, "128K", a, d3_items, "D3") for a in ("direct", "mtp2", "dflash2")}
    dpre, dpost = loader_cells(d3b["dflash2"], p, d3b["dflash2"]["first_prompt_tokens"])
    d3 = [gate, d3b["direct"], d3b["mtp2"], dpre, d3b["dflash2"], dpost]
    d3 += [vram_cell(c) for c in d3 if c["mode"] == "serve"]
    return {"D-A": stage_a, "D3": d3}
def validate(cs: list[dict]) -> list[str]:
    errs = [e for c in cs for e in o2_cells.validate_cell(c, set(gcf.IDENT["engines"])) if "mode 'cpu'" not in e]
    ids = [c["id"] for c in cs]
    if len(ids) != len(set(ids)):
        errs.append("duplicate cell ids")
    text = json.dumps(cs)
    for bad in ("f-03-dflash2-bf16-v1", "f-04-dflash2-nvfp4-v1", "f02-verdict", "FIREBREAK-F-03", "FIREBREAK-F-04"):
        if bad in text:
            errs.append(f"a cell references the held plan or its verdict: {bad}")
    for c in cs:
        if c["mode"] == "serve" and c["engine_key"] != w2e.KEY:
            errs.append(f"{c['id']}: engine {c['engine_key']} is not UPW2")
        if "--suffix-draft" not in c["argv"] and "dflash2" in " ".join(c["argv"]) and c["mode"] == "serve" and "--drafter" in c["argv"]:
            errs.append(f"{c['id']}: a DFlash2 arm with prompt lookup on")
    return errs
def doc(p: str) -> dict:
    st = plan_cells(p)
    stages = {}
    for k, cs in st.items():
        est = sum(c["est_s"] for c in cs)
        stages[k] = {"cells": [c["id"] for c in cs], "est_s": est, "budget_s": budget_s(est), "optional": k == "D3"}
    cells = [c for cs in st.values() for c in cs]
    extra = {} if REV == "v1" else {"revision": REV, "runtime_context": "tools/wildfire/runtime_context.py", "launch": "held conditional: never launched automatically; needs its own authorization after a real Plan C v2 PROCEED"}
    return {**extra, "schema": 1, "plan": p, "plan_id": pid(p), "weights": PLANS[p]["weights"], "campaign": "FOXFIRE WILDFIRE II section 6",
            "run": "never run by this tool; frozen by campaign.py after preflight, authorized separately and independently of the other plan. No GPU use on this host.",
            "successor_of": {"held_plan": "F-03 (BF16)" if p == "D1" else "F-04 (NVFP4)", "authorization_consumed": False, "note": "the held authorization is neither read nor consumed; this plan has its own id, cells, engine and preconditions"},
            "engine": {"key": w2e.KEY, "store_path": w2e.IDENT["store_path"], "bin_sha256": w2e.IDENT["bin_sha256"]}, "pack": "R0D 7782d445",
            "preconditions": {"plan_c_verdict": c_verdict(), **({"plan_c_plan_id": C_PLAN_V2} if REV != "v1" else {}), "numerical_qualification": PLANS[p]["numerical"], "numerical_exists_now": (ROOT / PLANS[p]["numerical"]).is_file(),
                              "meaning": "execution is conditional: the first cell refuses the plan unless Plan C proved per-request proposal reconciliation and the numerical qualification of THIS weight representation is `proceed`"},
            "arms": {a: {"spec": v["spec"], "drafter": v["drafter"]} for a, v in ARMS.items()},
            "workloads": {"novel_classes": [c for c in gf.NOVEL], "copy_heavy_reported_separately": sorted(gf.gw.COPY_HEAVY), "contexts_first": list(LABELS), "context_after": "128K (stage D3, gated)",
                          "graded_tasks": GRADED_IDS, "d3_classes": list(D3_CLASSES)},
            "measures": {"natural_acceptance": "draft log: sum(accepted) / sum(T-1) over windows with from_lookup = 0 (spec_counters.parse_draft_log)",
                         "committed_tokens_per_round": "draft log: (sum(accepted) + windows) / windows, before any end-of-request cut",
                         "full_round_cost": "draft log: pre_ms + window_ms + post_ms of every round (draft launch, verify, commit and emit); the draft cost in the commit's shadow is inside post_ms and is not subtracted",
                         "throughput": "server done line committed tokens over the server decode interval (throughput_accounting.account_bench_request); never the client event-span rate",
                         "latency": "TTFT (server) and end-to-end request time per request", "task_quality": "task_eval pass rate per kind per arm; spec_equivalence for every other class",
                         "vram": "vram_measure.py: peak and minimum free VRAM per arm from the executor's GPU sampler", "speculative_correctness": "spec_equivalence.py against direct decoding of the same target configuration (not arithmetic replay)"},
            "stages": stages, "cells": cells, "validation_errors": validate(cells)}
def outfile(p: str) -> pathlib.Path:
    return OUTDIR / (f"plan-{p.lower()}-cells.json" if REV == "v1" else f"plan-{p.lower()}-cells-{REV}.json")
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--revision", choices=REVISIONS, default="v1", help="v1 (default) reproduces the frozen WILDFIRE II plan data; v2 is the FLIGHTCHECK revision")
    a = ap.parse_args(argv)
    set_revision(a.revision)
    rc = 0
    for p in PLANS:
        if REV != "v1" and p == "D2":
            continue                                   # D2-A stays blocked until an independent NVFP4 numerical qualification exists: no v2 data, not frozen
        d = doc(p)
        if d["validation_errors"]:
            for e in d["validation_errors"]:
                print(f"gen_wildfire2_d {p}:", e)
            rc = 1
            continue
        text = json.dumps(d, indent=1, sort_keys=True) + "\n"
        if a.check:
            rc |= 0 if outfile(p).exists() and outfile(p).read_text() == text else 1
            continue
        OUTDIR.mkdir(parents=True, exist_ok=True)
        outfile(p).write_text(text)
        print(p, {k: (len(v["cells"]), v["est_s"], v["budget_s"]) for k, v in d["stages"].items()})
    return rc
if __name__ == "__main__":
    sys.exit(main())

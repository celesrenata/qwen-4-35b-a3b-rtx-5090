#!/usr/bin/env python3
"""Writes results/wildfire/firebreak/f-cells.json: the cell definitions of the MTP qualification gates F-05, F-06 and F-07 of the next GPU campaign (data only; nothing here
starts an engine or a server). Directive sections 3, 4 and 5; plan item 2.6. Campaign F generation (Pass 3) consumes this file; F-01..F-04 (DFlash2 diagnosis) are defined there.
  gen_f_cells.py [--check]    write, or with --check exit 1 when the committed file differs
Gates (engine UP for every MTP cell, UPDIAG for the k_mid pair; nothing here depends on the DFlash2 outcome):
  F-05a/b/c  server-mode speculation benchmark over the held-out workloads (spec_bench_client.py): one fresh server per arm, all seven classes of one context, sequential
             requests (--max-running 1). Arms s0 (--spec 0), mtp2, mtp4, mtp8, and prompt lookup disabled (--suffix-draft 0) for mtp2 and mtp8. 8K (14 requests), 32K (7),
             128K with --kv nvfp4 (7) for arms s0, mtp2, mtp8 only. 256K is generated but not scheduled: the allocation guard (baseline_harness.precheck) refuses a size that was not
             demonstrated at a smaller one, and F-05c supplies the 128K calibration peak.
  F-06       six agents continuously batched (agent_load.py, --max-running 6, --kv nvfp4), arms s0, mtp2, mtp4; 30 s warmup, 240 s measured, 30 s drain.
  F-07a      the decode-only fused GDN mid-layer: UPDIAG generate with --diag-logits and BASALT_QWEN4_DIAG_DISABLE=mid versus unset, each under nsys so the trace proves whether
             mkmid_a3b::k_mid ran (the kernel is documented as bitwise equal to what it replaces: identical logits prove nothing without the launch count); and the teacher-forced
             speculation-fidelity trio (verify window 1, 4, 8 on the forced reference completion of novel_code-8K-0).
  F-07b      the graded task subset (f07-task-subset.json) through task_eval.py under --spec 0 and --spec 2 with fp16 KV, and --spec 2 with --kv nvfp4 (native NVFP4 KV task quality).
Window admission follows gen_campaign_q.assign_windows: a plan costs the sum of its steps' worst cases plus 167 s, and at most 2,430 s; a plan that does not fit is split by arm
group, never squeezed. Cell time model: server start 65 s, 5 s + prompt / 1000 tok/s + new / 50 tok/s per request, shutdown 15 s; est is half of worst (an assumption until measured)."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_correctness_cells as gcc  # noqa: E402  (CONTROLS, THRESHOLDS_TF of the committed correctness cells)
import gen_server_cells as gsc  # noqa: E402  (server_cmd, nsys_wrapper, RUNROOT, PORT)
import gen_spec_workloads as gw  # noqa: E402
import task_eval as te  # noqa: E402
OUT = ROOT / "results" / "wildfire" / "firebreak" / "f-cells.json"
WL = "results/wildfire/firebreak/workloads"
SUBSET = "results/wildfire/firebreak/f07-task-subset.json"
PROFILE = "results/firstlight/expert-profile-qwen4exp-40x256.prof"
RUNROOT, PORT = gsc.RUNROOT, gsc.PORT
ADMISSION_S, OVERHEAD_S = 2430, 167
LOAD_S, STOP_S = 65, 15
CAMPAIGN_NOTE = "F-05..F-07; Pass 3 assigns windows"
# arm -> (spec, drafter, prompt lookup)
ARMS = {"s0": (0, None, True), "mtp2": (2, "mtp", True), "mtp4": (4, "mtp", True), "mtp8": (8, "mtp", True), "mtp2nl": (2, "mtp", False), "mtp8nl": (8, "mtp", False)}
ARM_NAME = {"s0": "s0", "mtp2": "mtp2", "mtp4": "mtp4", "mtp8": "mtp8", "mtp2nl": "mtp2-nolookup", "mtp8nl": "mtp8-nolookup"}      # the --arm names spec_report understands
BENCH = {"8K": {"arms": ["s0", "mtp2", "mtp4", "mtp8", "mtp2nl", "mtp8nl"], "kv": "fp16", "ctx": 8192, "plan": "F-05a"},
         "32K": {"arms": ["s0", "mtp2", "mtp4", "mtp8", "mtp2nl", "mtp8nl"], "kv": "fp16", "ctx": 32768, "plan": "F-05b"},
         "128K": {"arms": ["s0", "mtp2", "mtp8"], "kv": "nvfp4", "ctx": 131072, "plan": "F-05c"}}
NOVEL = [c for c in gw.CLASSES if c not in gw.COPY_HEAVY]
def index() -> dict:
    return json.loads((ROOT / WL / "workloads.json").read_text())["items"]
def server_command(arm: str, ctx: int, kv: str, draft_log: str | None, max_running: int, label_extra=()) -> list[str]:
    spec, drafter, lookup = ARMS[arm]
    extra = ["--kv", kv]
    if drafter:
        extra += ["--drafter", drafter]
    if not lookup:
        extra += ["--suffix-draft", "0"]
    extra += list(label_extra)
    return gsc.server_cmd("UP", spec, extra, draft_log if spec >= 2 else None, max_context=ctx, batch=max_running)
def controls(kv: str) -> dict:
    c = dict(gcc.CONTROLS)
    c["prefill_chunking"] = "--prefill 256 on every arm of a comparison"
    c["cache_residency"] = f"a fresh server per arm, same pack file, page cache warm after the first start, KV {kv}"
    c["conversation_restore"] = "requests are independent; the harness records usage.prompt_tokens_details.cached_tokens and a cached prompt invalidates the TTFT of that request"
    return c
def request_seconds(prompt_tokens: int, new: int) -> float:
    return 5 + prompt_tokens / 1000 + new / 50
def bounds(worst: float) -> tuple[int, int]:
    w = int(round(worst + 9, -1))
    return w // 2, w
def declared_workload(items: list[dict], arm: str, kv: str, ctx: int) -> dict:
    spec, drafter, lookup = ARMS[arm]
    return {"spec": spec, "drafter": drafter, "prompt_lookup": lookup, "kv": kv, "max_context": ctx, "requests": [e["id"] for e in items],
            "prompt_ids_sha256": {e["id"]: e["ids_sha256"] for e in items}, "prompt_tokens": {e["id"]: e["n_prompt_tokens"] for e in items},
            "max_tokens": {e["id"]: e["max_new"] for e in items}, "max_running": 1}
def bench_cell(label: str, arm: str, idx: dict) -> dict:
    b = BENCH[label]
    items = [e for e in idx.values() if e["label"] == label and e["scheduled"]]
    cid = f"f05-{label.lower()}-{arm}-up"
    dl = f"{RUNROOT}/{cid}/{cid}.draft.log"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/spec_bench_client.py", "--base-url", f"http://127.0.0.1:{PORT}", "--workloads", WL, "--arm", ARM_NAME[arm], "--label", label,
            "--out", f"{RUNROOT}/{cid}/bench.json", "--draft-log", dl, "--"] + server_command(arm, b["ctx"], b["kv"], dl, 1)
    worst = LOAD_S + STOP_S + sum(request_seconds(e["n_prompt_tokens"], e["max_new"]) for e in items)
    est, worst = bounds(worst)
    spec, drafter, lookup = ARMS[arm]
    assertions = ["server healthy, SIGINT exit 0 (server_stop in bench.json)",
                  "every request counts_valid: usage prompt and completion tokens present, status 200 (a request without usage is excluded from every aggregate, never estimated)",
                  "actual prompt tokens within 3 % of the workload's n_prompt_tokens (else the context label is wrong and the request is excluded)",
                  "workload identity (prompt ids SHA-256, prompt tokens, max tokens, spec configuration, effective verify width) valid for every request: an invalid_workload cell is excluded from every performance number",
                  "DONE lines matched to the requests in order (done_matched true for every request)"]
    if spec >= 2:
        assertions.append(f"largest W in the draft log <= {min(spec + 2, 8) if lookup else spec} (verify width cap from the flags); with --suffix-draft 0 no lookup windows" if not lookup else
                          f"largest W in the draft log <= {min(spec + 2, 8)} (verify width cap from the flags)")
    else:
        assertions.append("no drafter is loaded (--spec 0); every DONE line has 0 drafts offered")
    return {"id": cid, "feat": "FIREBREAK-F-05", "kind": "spec-benchmark", "comparison": True, "engine_key": "UP", "mode": "serve", "plan": b["plan"], "argv": argv,
            "arm": ARM_NAME[arm], "context": label, "kv": b["kv"],
            "inputs": ["tools/wildfire/spec_bench_client.py", "tools/wildfire/gen_spec_workloads.py", f"{WL}/workloads.json", PROFILE] + [f"{WL}/{e['id']}.json" for e in items],
            "est_s": est, "worst_s": worst, "evidence_class": "qualified performance", "controls": controls(b["kv"]), "assertions": assertions,
            "acceptance": ["per-request decode tok/s, TTFT and committed tokens recorded for every request; spec_report.py builds the general coding score from the novel classes only "
                           "(mean of per-class medians) and reports repo_copy in its own table; a novel request measured copy-like (4-gram recoverability >= 0.5) is reclassified, not averaged",
                           "tokens identical to the s0 arm of the same context are NOT required (near-ties); task-level checks are F-07"],
            "workload": declared_workload(items, arm, b["kv"], b["ctx"]),
            "aggregate_groups": {"general_coding_score": list(NOVEL), "copy_heavy_table": sorted(gw.COPY_HEAVY),
                                 "rule": "the two groups are reported by separate tables and never share an aggregate (spec_report.build_report)"},
            "measure": {"ttft": "first content event minus submit", "decode": "completion tokens - 1 over the first-to-last content event span", "gpu_seconds": "server process wall, the denominator of validated tasks per GPU-hour"}}
def agent_cell(arm: str) -> dict:
    cid = f"f06-agents6-{arm}-up"
    spec, drafter, lookup = ARMS[arm]
    dl = f"{RUNROOT}/{cid}/{cid}.draft.log"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/agent_load.py", "--base-url", f"http://127.0.0.1:{PORT}", "--out", f"{RUNROOT}/{cid}", "--agents", "6", "--seed", "20260101",
            "--warmup", "30", "--measure", "240", "--drain", "30", "--draft-log", dl, "--workloads", WL]
    if spec >= 2:
        argv.append("--speculative")
    argv += ["--"] + server_command(arm, 16384, "nvfp4", dl, 6)
    worst = LOAD_S + STOP_S + 30 + 240 + 30 + 120            # the 120 s covers requests still in flight after the drain and the checkers
    spec_tail = ("no drafter is loaded" if spec == 0 else f"cell_status in report.json is speculative_concurrency: at least 25 % of the verify windows are wider than 1 "
                 "(the Q v2 six-session run had 185 of 190 at width 1); below that the cell is not_speculative_concurrency and is reported as batching only")
    return {"id": cid, "feat": "FIREBREAK-F-06", "kind": "agent-load", "comparison": True, "engine_key": "UP", "mode": "serve", "plan": "F-06", "argv": argv, "arm": ARM_NAME[arm],
            "kv": "nvfp4", "inputs": ["tools/wildfire/agent_load.py", "tools/wildfire/spec_bench_client.py", "tools/wildfire/task_eval.py", f"{WL}/workloads.json", PROFILE],
            "est_s": 65 + 300 + 15, "worst_s": worst, "evidence_class": "qualified performance", "controls": controls("nvfp4"),
            "assertions": ["server healthy, SIGINT exit 0", "every agent has at least one measured request (the tool exits 1 otherwise)", "report.json has per-agent tok/s, aggregate tok/s, Jain fairness, "
                           "TTFT P50/P95/P99, latency P95/P99, inter-token P95/P99 and validated_tasks_per_gpu_hour", spec_tail],
            "acceptance": ["six clients with seeded request sequences overlap for the whole measured window; fairness is the Jain index of per-agent tok/s; validated tasks are the task_eval checkers' passes; "
                           "validated tasks per GPU-hour use the harness wall time (warmup + measure + drain)"],
            "workload": {"spec": spec, "drafter": drafter, "prompt_lookup": lookup, "agents": 6, "seed": 20260101, "max_running": 6, "kv": "nvfp4", "max_context": 16384,
                         "phases_s": {"warmup": 30, "measure": 240, "drain": 30}, "task_set": "agent_load.graded_ids() + novel_code-8K-0/1"}}
def kmid_cell(disabled: bool) -> dict:
    cid = "f07a-kmid-" + ("off" if disabled else "on") + "-updiag"
    out = f"{RUNROOT}/{cid}"
    argv = ["--model", "${FOXFIRE_PACK}", "--tokens-file", f"{WL}/novel_code-8K-0.ids", "--max-context", "8192", "--kv", "fp16", "--spec", "2", "--drafter", "mtp", "--prefill", "256",
            "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--expert-profile", PROFILE, "--diag-logits", f"{out}/logits.f32", "--max-new", "64"]
    wrapper, outputs = gsc.nsys_wrapper(cid)
    n_prompt = idx_item("novel_code-8K-0")["n_prompt_tokens"]
    est, worst = 90, int(round((LOAD_S + n_prompt / 1000 + 64 / 50) * 3 + 30 + 9, -1))      # nsys cells: 3x the plain model + 30 s, as the committed nsys cells
    c = {"id": cid, "feat": "FIREBREAK-F-07a", "kind": "decode-path-comparison", "comparison": True, "engine_key": "UPDIAG", "mode": "generate", "plan": "F-07a", "argv": argv,
         "wrapper": wrapper, "outputs": outputs + [f"{out}/logits.f32"], "group": "f07a-kmid", "spec": "on",
         "inputs": [f"{WL}/novel_code-8K-0.ids", PROFILE, "tools/wildfire/logits_compare.py"], "est_s": est, "worst_s": worst, "evidence_class": "runtime dispatch",
         "controls": controls("fp16"),
         "assertions": ["exit 0", "stderr: '--diag-logits: no drafting, one row per window' (the generate adapter runs width-1 windows)", "64 rows of 248320 float32 in logits.f32 (63.5 MiB)",
                        ("logits_compare.py dispatch on the nsys sqlite: launches of mkmid_a3b::k_mid == 0 (the path is off)" if disabled else
                         "logits_compare.py dispatch on the nsys sqlite: launches of mkmid_a3b::k_mid > 0 (else the comparison is inconclusive: the kernel did not run, source eligibility notwithstanding)")],
         "acceptance": ["logits_compare.py compare of the on and off logits files: rows identical or max |dNLL| below 0.05 nats = the fused mid-layer is numerically equivalent on the decode path; "
                        "a first divergent row is reported with its top-2 margins (a near tie is not corruption); any row at or above 1.0 nat is corruption",
                        "the verdict is valid only when the on cell shows k_mid launches and the off cell shows none"],
         "workload": {"spec": 2, "drafter": "mtp", "prompt_lookup": True, "prompt_ids_sha256": idx_item("novel_code-8K-0")["ids_sha256"], "prompt_tokens": n_prompt, "max_tokens": 64,
                      "diag_logits": True, "k_mid": "disabled" if disabled else "enabled"},
         "source_derived_eligibility": "record_layer.cpp:165 mid_ok needs dec_hc, read_q8, not prof_on_, not batch_rec_, n <= mid_max_t_ (n = 1 here), dec_gdnf_mode() != 0, dense_tc_mask() & 4, native weights and mid_chain_supported_a3b; "
                                       "it is a capture-path kernel (docs/NCU_REDESIGN.md): whether the logits-only generate path reaches it at runtime is exactly what the nsys launch count establishes",
         "fallback_if_not_dispatched": "replace the pair by a --spec 2 free-running pair (BASALT_QWEN4_DIAG_DISABLE=mid versus unset) compared on committed ids with divergence.py"}
    if disabled:
        c["env"] = {"BASALT_QWEN4_DIAG_DISABLE": "mid"}
    return c
def idx_item(iid: str) -> dict:
    return index()[iid]
def tf_cell(width: int) -> dict:
    e = idx_item("novel_code-8K-0")
    f = e["forced"]
    cid = f"f07a-tf-up-w{width}"
    argv = ["--serve", "--model", "${FOXFIRE_PACK}", "--max-context", "8192", "--kv", "fp16", "--prefill", "256", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024",
            "--expert-profile", PROFILE, "--ppl-out", "${RUN}/${CELL}.ppl.tsv", "--drafter", "mtp"]
    c = {"id": cid, "feat": "FIREBREAK-F-07a", "kind": "correctness", "comparison": True, "engine_key": "UP", "mode": "serve", "plan": "F-07a", "argv": argv,
         "stdin": f"GEN 1 temperature=0 score={f['score_from']} score_top=256 ppl_t={width} <{f['file']} ids>", "group": "f07a-tf-up", "spec": "off" if width == 1 else "on",
         "teacher_forced_input": {"file": f"{WL}/{f['file']}", "sha256": f["sha256"], "score_from": f["score_from"], "rows": f["rows"], "source": f["source"],
                                  "regenerate": "tools/wildfire/gen_spec_workloads.py (the item's forced file)"},
         "metric": "max |dNLL| and top-1 flips per row against the same engine's window-1 forced-score TSV (f07a-tf-up-w1)", "thresholds": gcc.THRESHOLDS_TF,
         "inputs": [f"{WL}/{f['file']}", PROFILE, "tools/wildfire/serve_stdin.py", "tools/wildfire/agreement_parse.py"], "est_s": 40, "worst_s": 90, "evidence_class": "measured numerical correctness",
         "controls": controls("fp16"),
         "assertions": ["exit 0 after QUIT (serve_stdin.py with --require-done --require-file <ppl tsv>)", f"the TSV has {f['rows']} rows, each with 256 id:logprob pairs"],
         "acceptance": ["window 4 and 8 rows agree with the window-1 rows within 0.05 nats and with zero top-1 flips: the speculation verify width does not change the target distribution beyond noise; "
                        "a row at or above 1.0 nat, or error that grows with position, is state corruption",
                        "limited verification item (directive 3): the Q v2 maximum |dNLL| above the noise line is re-measured on novel (non-copy) text"],
         "workload": {"spec": 0 if width == 1 else width, "teacher_forced": True, "verify_window": width, "forced_ids_sha256": f["sha256"], "rows": f["rows"]}}
    return c
def task_cell(arm: str, kv: str = "fp16") -> dict:
    subset = json.loads((ROOT / SUBSET).read_text())
    name = ARM_NAME[arm] + ("" if kv == "fp16" else f"-kv{kv}")
    cid = f"f07b-tasks-{arm}-up" + ("" if kv == "fp16" else f"-kv{kv}")
    spec, drafter, lookup = ARMS[arm]
    ids = subset["task_ids"]
    tasks = {t["id"]: t for t in te.all_tasks()}
    secs = sum(5 + (tasks[i].get("approx_prompt_tokens", 400)) / 1000 + te.MAX_NEW[tasks[i]["kind"]] / 50 for i in ids)
    est, worst = bounds(LOAD_S + STOP_S + secs)
    dl = f"{RUNROOT}/{cid}/{cid}.draft.log"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/task_eval.py", "run", "--base-url", f"http://127.0.0.1:{PORT}", "--out", f"{RUNROOT}/{cid}", "--tasks", ",".join(ids), "--"] \
        + server_command(arm, 40960, kv, dl, 1)
    return {"id": cid, "feat": "FIREBREAK-F-07b", "kind": "task-quality", "comparison": True, "engine_key": "UP", "mode": "serve", "plan": "F-07b", "argv": argv, "arm": name, "kv": kv,
            "inputs": ["tools/wildfire/task_eval.py", SUBSET, PROFILE], "est_s": est, "worst_s": worst, "evidence_class": "measured numerical correctness", "controls": controls(kv),
            "assertions": ["server healthy, SIGINT exit 0", f"report.json grades all {len(ids)} tasks; a missing output is a failed task, never skipped"],
            "acceptance": ["pass rate by kind (structured, tool_call, coding, retrieval) for s0 and mtp2, and the ids that fail in each; token identity between the arms is diagnostic only. "
                           "The subset is 14 tasks (the whole of task_eval.py): a difference of one task is not a finding, and run-to-run variation is not estimated (one run per arm)"],
            "workload": {"spec": spec, "drafter": drafter, "prompt_lookup": lookup, "kv": kv, "tasks": ids, "max_running": 1, "max_context": 40960}}
def plan_split(plan: str, cells: list[dict]) -> list[dict]:
    """Greedy split of one gate's cells (in order) into plans of at most ADMISSION_S - OVERHEAD_S of worst-case steps."""
    cap = ADMISSION_S - OVERHEAD_S
    parts, cur, t = [], [], 0
    for c in cells:
        if c["worst_s"] > cap:
            raise ValueError(f"{c['id']}: one cell's worst case {c['worst_s']} s exceeds the plan cap {cap} s")
        if cur and t + c["worst_s"] > cap:
            parts.append(cur)
            cur, t = [], 0
        cur.append(c)
        t += c["worst_s"]
    parts.append(cur)
    return [{"plan": plan if len(parts) == 1 else f"{plan}.{i + 1}", "cells": [c["id"] for c in p], "steps_worst_s": sum(c["worst_s"] for c in p),
             "admission_s": sum(c["worst_s"] for c in p) + OVERHEAD_S} for i, p in enumerate(parts)]
def cells() -> list[dict]:
    idx = index()
    out = []
    for label, b in BENCH.items():
        out += [bench_cell(label, a, idx) for a in b["arms"]]
    out += [agent_cell(a) for a in ("s0", "mtp2", "mtp4")]
    out += [kmid_cell(False), kmid_cell(True)]
    out += [tf_cell(w) for w in (1, 4, 8)]
    out += [task_cell("s0"), task_cell("mtp2"), task_cell("mtp2", "nvfp4")]       # the third arm is the native NVFP4 KV task-quality check: fp16 KV arms alone would not test it
    return out
def document() -> dict:
    cs = cells()
    by_plan: dict[str, list[dict]] = {}
    for c in cs:
        by_plan.setdefault(c["plan"], []).append(c)
    plans = []
    for p in ("F-05a", "F-05b", "F-05c", "F-06", "F-07a", "F-07b"):
        plans += plan_split(p, by_plan[p])
    return {"schema": 1, "run": "never run by this tool; each plan is an independently authorized GPU experiment frozen by Pass 3. No GPU use on this host.", "gates": CAMPAIGN_NOTE,
            "admission": {"cap_s": ADMISSION_S, "overhead_s": OVERHEAD_S, "authority": "tools/wildfire/gen_campaign_q.py assign_windows (CAP_S 2700, 240 s restore + kill grace, 30 s start margin)"},
            "unscheduled": [{"id": e["id"], "reason": "256K is generated but not scheduled: baseline_harness.precheck refuses a context not demonstrated at a smaller one; the F-05c 128K peak is the calibration; "
                                                      "the KV allocation model (tools/quantize/kv_alloc.py) says 256K fits"} for e in index().values() if not e["scheduled"]],
            "limits": ["cell est_s are half the worst case, an assumption until measured", "prefill speed in the time model is 1000 tok/s and decode 50 tok/s (the plan's model, not a measurement)",
                       "F-05 requests are sequential on a --max-running 1 server: they measure single-stream speculation; concurrency is F-06",
                       "a server start per arm: arms see a warm page cache after the first, a cold first cell is a known bias (controls.cache_residency)",
                       "no new F6 GPU plan: Four Over Six stays the reserve plan q-07 of Campaign Q"],
            "plans": plans, "cells": cs}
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
    print(f"{len(d['cells'])} cells, {len(d['plans'])} plans -> {OUT}")
    for p in d["plans"]:
        print(f"  {p['plan']:8s} {len(p['cells']):2d} cells, admission {p['admission_s']} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())

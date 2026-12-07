#!/usr/bin/env python3
"""Plan E (WILDFIRE II section 7): isolated prefill candidates. Data only: nothing here starts an engine or a server.
  gen_wildfire2_e.py [--check]      writes results/wildfire/wildfire2/plan-e-cells.json; --check exits 1 on a difference
Audit result (docs/WILDFIRE2_PREFILL_AUDIT.md): Campaign H ran `--prefill 256`; the engine's native FP4 prompt-expert path needs a chunk of at least 1,024 tokens (`prefill/experts.hpp:100`), so every
chunk of H's prefills ran MMQ. No engine build is needed for the chunk sweep. Each candidate changes ONE thing against the matched control (the same engine at chunk 256):
  E1   chunk size only. Engine UPGL (the Campaign H engine, instrumentation unset), pack R0, nvfp4 KV, --spec 0, chunks 256 (control), 1024, 2048, 4096, 8192; 32K (stage E-A) and 128K (stage E-B).
  E2   toolchain only, at the chunk E1 selects: UP (CUDA 13.3, 91d60ed1) against UP135 (CUDA 13.5, e631ccfc, the existing build; Campaign O measured -9.8 % prefill ms at 32K c4096). Same source,
       series, pack and flags; never run at a chunk other than the selected one, never combined with a chunk change. Cells exist for 4096 and 8192, the two chunks the selector can pick that
       Campaign R/O already measured with this toolchain pair; the other is skipped by `only_if_selected_chunk`.
  No kernel change and no new engine build is planned. A new build would be a separate candidate with its own identity (compile-only on gremlin-1) and is not part of this plan.
Measures per chunk: prefill tok/s and TTFT (server done line), native FP4 dispatch (stage E-C nsys node traces at 16K, Campaign R's precedent: `basalt::prefill::fp4::gemm_kernel` versus
`mul_mat_q`), scratch allocation and peak VRAM (executor GPU sampler; vram_measure.py), expert displacement and restoration (engine log `prompt path borrows N cache slots (G GiB)` and the refill time),
decode interference (task_eval --concurrent-decode 2 while two 32K prompts prefill: inter-token gap P50/P95/P99), token agreement against c256 (diagnostic) and task quality (task_eval pass rate per kind).
Memory: 128K cells run at nvfp4 KV, --max-context 131072 (Campaign H H-07: minimum free VRAM 9,828 MiB at c256). The chunk workspace is lent from the expert cache (0.31 GiB at c256 to 2.12 GiB at c8192,
Campaign R), so the card peak is not expected to grow; every cell nevertheless asserts at least 1,024 MiB free (vram_cell) and the 128K stage runs its chunks in ascending order: an allocation failure
or a breached reserve at one chunk drops the larger chunks (they are dropped, never shrunk)."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_campaign_f as gcf  # noqa: E402
import gen_cuda135_cells as gcg  # noqa: E402
import gen_f_cells as gf  # noqa: E402
import gen_gridlock_cells_h as ggh  # noqa: E402,F401  (registers UPGL)
import gen_server_cells as gsc  # noqa: E402
import gen_wildfire2_d as gd  # noqa: E402
import gen_gridlock_cells as ggc  # noqa: E402
import o2_cells  # noqa: E402
import runtime_context as rctx  # noqa: E402
import task_eval as te  # noqa: E402
OUT = ROOT / "results" / "wildfire" / "wildfire2" / "plan-e-cells.json"
OUT_V2 = ROOT / "results" / "wildfire" / "wildfire2" / "plan-e-cells-v2.json"
OUT_V3 = ROOT / "results" / "wildfire" / "wildfire2" / "plan-e-cells-v3.json"
RUNROOT, PORT = gcf.RUNROOT, gcf.PORT
PLAN, PID = "WF2-E", "wf2-e-prefill-v1"
# REVISIONS. v1 is the WILDFIRE II generator exactly as it was frozen and executed (its recipes, manifests and identities are history and are never regenerated). v2 (FOXFIRE FLIGHTCHECK) derives
# every evidence path of a cell from ONE runtime context (runtime_context.RuntimeContext: run root, executed plan id, cell id) shared with the benchmark runner and the evidence validator:
# the VRAM step of v1 read `<run root>/wf2-e-prefill-v1/...gpu.jsonl` (PID above) although the harness wrote `<run root>/wf2-e1a-prefill-32k-v1/...`, and passed a --home that no step used.
# v3 (ASCENSION E2): FLIGHTCHECK E-A ran the five 32K bench cells validly, but its q and lat cells sent the v1 retrieval prompts (64.8K tokens, 12 tokens a sentence assumed) to a 40,960
# context and got HTTP 400. v3 E-A holds only the corrected q and lat cells (tasks fitted with the actual Qwen4 encoder, the same server argv as v2); the bench, VRAM and summary cells of 32K are
# INHERITED from the FLIGHTCHECK run (results/flightcheck-ea-r1) and not rerun. v3 E-B is the separate 128K arm: the five bench cells, their VRAM and summary steps, and a 128K retrieval quality
# cell per chunk (two v3 tasks fitted to 131,072 with the full generation headroom) on the bench server's own argv. Every v3 task cell declares preflight.context_headroom.
REVISIONS = ("v1", "v2", "v3")
V3_SHORT = ["st-person", "st-invoice", "st-ticket", "tc-weather", "tc-stock", "tc-event", "co-fizz", "co-merge", "co-roman", "co-wordfreq"]
V3_TASKS = {"32K": V3_SHORT + ["rt-8k-d25-v2", "rt-8k-d75-v2", "rt-32k-d25-v2", "rt-32k-d75-v2"], "128K": ["rt-128k-d25-v3", "rt-128k-d75-v3"]}
V3_LAT = ["rt-32k-d25-v2", "rt-32k-d75-v2"]
STAGE_OF = {"32K": "E-A", "128K": "E-B"}
def ctx_of(label: str, cell_id: str, rev: str = "v2") -> "rctx.RuntimeContext":
    """The context of a benchmark cell: the executed plan of its stage (E-A: 32K, E-B: 128K)."""
    return rctx.RuntimeContext(rctx.RUNROOT_VAR, rctx.stage_plan_id(STAGE_OF[label], rev), cell_id)
CHUNKS = (256, 1024, 2048, 4096, 8192)
LABELS = {"32K": 32768, "128K": 131072}
CLASSES = ("novel_code", "debugging", "reasoning")                 # three distinct prompts per context: no prefix reuse inside a cell
KV = "nvfp4"
E2_CHUNKS = (4096, 8192)
LAT_TASKS = ["rt-32k-d25", "rt-32k-d75"]
TOKEN_PROMPTS = ("coding_32K", "structured_32K", "reasoning_32K", "tool_call_32K")
WL = ggc.WL2                                     # the corrected workloads (Campaign H H-06/H-07): the 128K items fit 131,072 with CTX_SLACK
GEN_SPEC = 2                                     # generate mode needs --spec >= 2 (the engine refuses less); Campaign R and O prefill cells ran generate --spec 2, prefill is not speculative
HOST_FILES = ["tools/wildfire/spec_bench_client.py", "tools/wildfire/gen_spec_workloads.py", "tools/wildfire/spec_counters.py", "tools/wildfire/throughput_accounting.py"]
def key_bin(key: str) -> str:
    return gcf.binvar(key)
def controls(ctx: str, chunk: int) -> dict:
    c = dict(gcf.controls(f"the matched control of every cell is the same engine at chunk 256; this cell changes only --prefill ({chunk})"))
    c["prefill_chunking"] = f"--prefill {chunk}: the one variable of this cell against its c256 control"
    c["engine_identity"] = "UPGL 19c488ac, every instrumentation variable unset (H-01: instrumentation off is UPGL's own dispatch)"
    c["matched_arms"] = f"same pack R0, engine, nvfp4 KV, {ctx} context, --spec 0, --max-running 1, expert profile and prompts across the five chunks"
    return c
def bench_cell(label: str, chunk: int, items: list[dict], rev: str = "v1") -> dict:
    cid = f"wf2e-{label.lower()}-c{chunk}-upgl"
    rcx = ctx_of(label, cid, rev) if rev != "v1" else None
    ctx = LABELS[label]
    ids = [e["id"] for e in items]
    srv = gcf.server_cmd("UPGL", "${FOXFIRE_PACK}", 0, ["--kv", KV], None, ctx, 1, prefill=chunk)
    bench_out, done_log = (rcx.bench_json, rcx.server_stdout) if rcx else (f"{RUNROOT}/{cid}/bench.json", f"{RUNROOT}/{cid}/bench.server.stdout")
    argv = ["${FOXFIRE_PY}", "tools/wildfire/spec_bench_client.py", "--base-url", f"http://127.0.0.1:{PORT}", "--workloads", WL, "--arm", "s0", "--label", label, "--items", ",".join(ids),
            "--out", bench_out, "--done-log", done_log, "--"] + srv
    est, worst = gf.bounds(gf.LOAD_S + gf.STOP_S + 30 + sum(gf.request_seconds(e["n_prompt_tokens"], e["max_new"]) + e["n_prompt_tokens"] / 1000 for e in items))
    return {"id": cid, "feat": "FOXFIRE-WILDFIRE2-E", "kind": "prefill-benchmark", "comparison": True, "engine_key": "UPGL", "mode": "serve", "plan": PLAN, "plan_id": rcx.plan_id if rcx else PID,
            "stage": "E-A" if label == "32K" else "E-B", "argv": argv, "env": {}, "arm": "s0", "context": label, "kv": KV, "chunk": chunk, "server_log": "${RUN}/bench.server",
            "inputs": HOST_FILES + [f"{WL}/workloads.json", gsc.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")] + [f"{WL}/{i}.json" for i in ids], "est_s": est, "worst_s": worst,
            "preflight": dict(ggc.DECLARE, evidence=[bench_out, done_log]),
            "evidence_class": "qualified performance", "controls": controls(label, chunk),
            "assertions": ["server healthy, SIGINT exit 0 (server_stop in bench.json)", "every request counts_valid and done_matched; actual prompt tokens within 3 % of n_prompt_tokens (else excluded)",
                           "no instrumentation variable in the environment (`env` is empty)", "usage.prompt_tokens_details.cached_tokens is 0 for every request (a cached prompt invalidates its TTFT)",
                           f"engine log records `prompt path borrows N cache slots (G GiB)` (combustion_r_parse.LENT pattern) for chunk {chunk}"],
            "acceptance": ["per request, from the server done line (throughput_accounting.account_bench_request): TTFT, prefill tok/s = prompt tokens over the server prefill interval; median over the three prompts",
                           "expert displacement and restoration: borrowed slots and GiB from the engine log, and the post-prefill refill time when logged; decode tok/s of the 512-token continuation as the restoration check "
                           "(equal to the c256 control within 3 %)",
                           f"prefill_select.py summarize turns bench.json into the summary the selector reads; chunk {chunk} is compared with c256 of the same context only"],
            "workload": {"spec": 0, "drafter": None, "kv": KV, "max_context": ctx, "max_running": 1, "chunk": chunk, "requests": ids,
                         "prompt_ids_sha256": {e["id"]: e["ids_sha256"] for e in items}, "prompt_tokens": {e["id"]: e["n_prompt_tokens"] for e in items}, "max_tokens": {e["id"]: e["max_new"] for e in items}, "workloads": WL}}
def with_engine(c: dict, key: str, cid: str, **more) -> dict:
    """A pq cell built for engine UP, rewritten for `key` with a new id (the pq builders hardcode UP)."""
    text = json.dumps(c).replace("_UP}", gcf.SUFFIX[key] + "}").replace(c["id"], cid)
    out = json.loads(text)
    out["engine_key"] = key
    out.update(more)
    return out
def quality_cell(chunk: int) -> dict:
    c = gcg.pq_serve_cell(f"pq-q-c{chunk}-up", str(chunk), None, 0, "quality", "qualified performance",
                          ["server healthy, SIGINT exit 0 (server_stop in report.json)", "outputs.json and report.json written; every task has a recorded status 200 and usage"],
                          ["task_eval grade: pass rate per kind (structured, tool_call, coding, retrieval) at this chunk, temperature 0, the same tasks at every chunk",
                           "quality_ok for the selector: no kind below the c256 control; generated token ids are NOT the criterion (greedy ids change with the chunk at 8K and 16K, Campaign R and O)"])
    c = with_engine(c, "UPGL", f"wf2e-q-c{chunk}-upgl", plan=PLAN, plan_id=PID, stage="E-A", chunk=chunk, feat="FOXFIRE-WILDFIRE2-E")
    c["controls"] = controls("40960 (task context)", chunk)
    return c
def latency_cell(chunk: int) -> dict:
    c = gcg.pq_serve_cell(f"pq-lat-c{chunk}-up", str(chunk), LAT_TASKS, 2, "latency", "qualified performance",
                          ["server healthy, SIGINT exit 0", "2 background streams delivered content events before the first long prompt (settle 5 s)"],
                          ["decode interference: inter-token gap P50, P95, P99 and max (ms) of 2 concurrent streaming decodes while two ~32K prompts are prefilled at this chunk (task_eval latency_stats). "
                           "A chunk occupies the GPU for its own duration, so a larger chunk is expected to raise the tail; the P99 is the cost side of the prefill gain",
                           "selector gate: P99 at most 2.0 x the c256 control's (a plan choice stated before measurement)"])
    c = with_engine(c, "UPGL", f"wf2e-lat-c{chunk}-upgl", plan=PLAN, plan_id=PID, stage="E-A", chunk=chunk, feat="FOXFIRE-WILDFIRE2-E")
    c["controls"] = controls("40960 (task context), two concurrent decodes", chunk)
    return c
def task_cell_v3(kind: str, label: str, chunk: int) -> dict:
    """A corrected task_eval cell: quality (every task of the context) or latency (two 32K retrieval prompts with two concurrent decodes). 32K: the v2 server argv (40,960 context, the
    task context of FLIGHTCHECK); 128K: the 128K bench server argv of the same chunk (nvfp4 KV, 131,072, --spec 0, --max-running 1), so the quality cell and the bench cell differ only in requests."""
    import preflight as pf
    tasks = V3_LAT if kind == "latency" else V3_TASKS[label]
    concurrent = 2 if kind == "latency" else 0
    cid = f"wf2e-{'lat' if kind == 'latency' else 'q'}-{label.lower()}-c{chunk}-upgl"
    if label == "32K":
        srv = json.loads(json.dumps(gcg.server_cmd(str(chunk))).replace("_UP}", gcf.SUFFIX["UPGL"] + "}"))
        ctx_note = "40960 (task context)" + (", two concurrent decodes" if concurrent else "")
    else:
        srv = gcf.server_cmd("UPGL", "${FOXFIRE_PACK}", 0, ["--kv", KV], None, LABELS[label], 1, prefill=chunk)
        ctx_note = "131072 (the 128K bench server of this chunk)"
    out = f"{RUNROOT}/{cid}"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/task_eval.py", "run", "--base-url", f"http://127.0.0.1:{PORT}", "--out", out, "--tasks", ",".join(tasks)]
    argv += (["--concurrent-decode", str(concurrent)] if concurrent else []) + ["--"] + srv
    ts = [te.task_by_id(t) for t in tasks]
    prompt = sum(t.get("label_tokens") or t.get("approx_prompt_tokens") or 400 for t in ts)
    new = sum(te.MAX_NEW[t["kind"]] for t in ts)
    worst = int(round(gcg.gs.LOAD_WORST_S + gcg.gs.SHUTDOWN_S + 5 * len(ts) + prompt / 1000 + new / 50 + (60 if concurrent else 0), -1))
    acc = (["task_eval grade: pass rate per kind at this chunk, temperature 0, the same tasks at every chunk of this context; quality_ok for the selector: no kind below the c256 control",
            "generated token ids are NOT the criterion"] if kind == "quality" else
           ["decode interference: inter-token gap P50, P95, P99 and max (ms) of 2 concurrent streaming decodes while the two fitted 32K prompts are prefilled at this chunk (task_eval latency_stats)",
            "selector gate: P99 at most 2.0 x the c256 control's (a plan choice stated before measurement)"])
    c = {"id": cid, "feat": "FOXFIRE-ASCENSION-E2", "kind": kind, "comparison": True, "engine_key": "UPGL", "mode": "serve", "argv": argv, "plan": PLAN, "stage": STAGE_OF[label], "chunk": chunk,
         "inputs": ["tools/wildfire/task_eval.py", "tools/wildfire/server_regress/client.py", gcg.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")], "est_s": worst // 2, "worst_s": worst,
         "evidence_class": "qualified performance" if kind == "latency" else "measured numerical correctness", "controls": controls(ctx_note, chunk), "tasks": tasks, "group": f"pq-{kind}",
         "assertions": ["server healthy, SIGINT exit 0 (server_stop in report.json)", "every task has a recorded status 200 and usage (an HTTP 400 is a failed cell, never a skipped task)"]
                       + (["2 background streams delivered content events before the first long prompt (settle 5 s)"] if concurrent else []),
         "acceptance": acc,
         "preflight": {"context_headroom": dict(pf.CONTEXT_HEADROOM), "output_tokens": "usage.completion_tokens", "eos": "stop_or_length", "evidence": [f"{out}/report.json"],
                       "prompt_tokens_source": "actual Qwen4 encoder (preflight.Encoder: checkpoint encoding_qwen4.py over the R0 pack tokenizer, chat template with the generation prompt)"}}
    return c
def stages_v3() -> dict[str, list[dict]]:
    idx = json.loads((ROOT / WL / "workloads.json").read_text())["items"]
    a = [task_cell_v3(k, "32K", ch) for ch in CHUNKS for k in ("quality", "latency")]
    b = []
    items = items_for(idx, "128K")
    for ch in CHUNKS:
        cell = bench_cell("128K", ch, items, "v3")
        b += [cell, vram_cell(cell, "v3"), summarize_cell("128K", ch, "v3"), task_cell_v3("quality", "128K", ch)]
    return {k: _plan_ids(v, "v3") for k, v in {"E-A": a, "E-B": b}.items()}
INHERITED_32K = {"source": "results/flightcheck-ea-r1 (FLIGHTCHECK E-A, plan wf2-e1a-prefill-32k-v2, host plan sha256 c6f5cfafb10776185dc902bd56c494963db330d190e08b470efb5fe0cf6393f2)",
                 "cells": [f"wf2e-32k-c{c}-{s}" for c in CHUNKS for s in ("upgl", "upgl-vram", "sum")],
                 "why": "the 32K bench cells ran validly (TTFT, prefill tok/s, minimum free VRAM per chunk; results/flightcheck-ea-r1/analysis/prefill_32k_comparison.json); only q and lat failed (HTTP 400)"}
PHOENIX_ELIMINATION = [
    "E-A v3 reruns only the ten q/lat cells; the fifteen 32K bench/VRAM/summary cells are inherited (no GPU rerun).",
    "E-B v3 is held until PHOENIX Stage 1 W2/W3 report: if Stage 1 qualifies U7 and P-04 (actual prefill chunk), P-06 (warmed 32K prefill) and P-08 (upstream default chunk 16,384) make U7 the prefill path, "
    "the old-engine (UPGL) 128K chunk sweep (the five bench cells) is redundant and is dropped; the five 128K retrieval quality cells remain the only 128K retrieval grade unless S1-18 covers 128K.",
    "No E-C (dispatch traces) or E2 (toolchain ABBA) work is regenerated: both depend on a chunk selection that needs both contexts and are not part of this follow-up.",
    "Neither arm launches automatically; each needs its own host freeze and its own single-use authorization."]
def dispatch_cell(chunk: int) -> dict:
    w = gcg.ids_info("results/wildfire/ids/coding_16K.txt", 1)
    c = gcg.gen_cell(f"wf2e-nsys-16k-c{chunk}-upgl", "FOXFIRE-WILDFIRE2-E", "prefill-dispatch", "UPGL", w, chunk, GEN_SPEC, 1, "runtime dispatch",
                     ["nsys-rep and sqlite written (150 s duration cap; a generate run of one new token ends by itself, so the profiler never terminates a server)",
                      "kernel names and per-family GPU time extracted by tools/wildfire/nsys_breakdown.py"],
                     [f"native FP4 dispatch at chunk {chunk}: launches and GPU ms of `basalt::prefill::fp4::gemm_kernel` (SASS: OMMA E2M1) against `mul_mat_q` (SASS: IMMA S8); expected by the "
                      f"predicate T >= 1024: {'MMQ only, no fp4 gemm' if chunk < 1024 else 'fp4 gemm for every full chunk, MMQ only for a final partial chunk below 1,024'}",
                      "a divergence from the expectation is a finding about the dispatch predicate, reported before any chunk is promoted"],
                     controls(w["ids"], chunk), nsys=True, plan=PLAN, plan_id=PID, stage="E-C", prefill_chunk=chunk)
    return c
def token_cell(stem: str, chunk: int, new: int = 64) -> dict:
    w = gcg.ids_info(f"results/wildfire/ids/{stem}.txt", new)
    return gcg.gen_cell(f"wf2e-tok-{stem.lower().replace('_', '-')}-c{chunk}-upgl", "FOXFIRE-WILDFIRE2-E", "prefill-token-diagnostic", "UPGL", w, chunk, GEN_SPEC, new, "measured numerical correctness",
                        [f"{new} generated ids recorded"],
                        ["DIAGNOSTIC ONLY: first differing id against the c256 run of the same prompt (task_eval.token_identity, ab_compare.py on the stdout). A difference is not a quality verdict "
                         "and an identity is not either: the verdicts are the wf2e-q cells (pass rate per kind)"],
                        controls(stem, chunk), plan=PLAN, plan_id=PID, stage="E-C", prefill_chunk=chunk, diagnostic_only=True)
def token_cell_128k(chunk: int) -> dict:
    return token_cell("coding_128K", chunk, new=32)
def e2_cell(chunk: int, label: str, eng: str) -> dict:
    w = gcg.ids_info("results/wildfire/ids/coding_32K.txt", 64)
    cid = f"wf2e-e2-c{chunk}-{label.lower()}-{eng.lower()}"
    ctl = controls("32K", chunk)
    ctl["engine_identity"] = f"{gcg.TOOLCHAIN_NOTE}; the chunk ({chunk}) is held constant across the four arms, so the toolchain is the only variable"
    c = gcg.gen_cell(cid, "FOXFIRE-WILDFIRE2-E", "toolchain-abba", eng, w, chunk, GEN_SPEC, 64, "qualified performance",
                     ["stdout `time to first token` and prefill lines parse (ab_compare.parse)", "closure manifest of the engine under test records its bin/basalt SHA-256 (identities.json)"],
                     [f"ABBA order A1, B1, B2, A2 (A = UP 13.3, B = UP135 13.5), fresh process each: prefill ms and tok/s per arm at chunk {chunk}; a toolchain A/B, never a compiler-only claim",
                      "ab_compare.py on the four stdout files: identical generated ids are the correctness gate; throughput is never a pass criterion",
                      "Campaign O measured 32K c4096: B 2,209 to 2,213 ms against A2 2,449 ms (-9.8 %), identical ids; this cell repeats it only at the chunk E1 selects"],
                     ctl, plan=PLAN, plan_id=PID, stage="E2", prefill_chunk=chunk, abba_label=label, abba_order=[a for a, _ in gcg.ABBA], toolchain="13.3" if eng == "UP" else "13.5",
                     ab_compare_stdout=f"greedy_{label}.stdout", only_if_selected_chunk=chunk)
    return c
def select_cell(summaries: list[str], rev: str = "v1") -> dict:
    argv = ["${FOXFIRE_PY}", "tools/wildfire/prefill_select.py", "select", "--summaries", *summaries, "--json", f"{RUNROOT}/wf2e-select/select.json"]
    c = gcf.cpu_cell("wf2e-select", "FOXFIRE-WILDFIRE2-E", PLAN, argv,
                     ["exit 0 only when one chunk is selected: the smallest eligible chunk within 10 % of the best TTFT that lowers TTFT by at least 25 % against c256 in EVERY context, with at least "
                      "1,024 MiB free, no task kind below the c256 control and P99 inter-token gap at most 2.0 x the control's; exit 5 means no chunk qualifies and E2 is skipped"],
                     ["tools/wildfire/prefill_select.py"], [f"{RUNROOT}/wf2e-select/select.json"])
    c["engine_key"], c["plan_id"], c["stage"] = "UPGL", PID, "E-S"
    return c
def summarize_cell(label: str, chunk: int, rev: str = "v1") -> dict:
    cid = f"wf2e-{label.lower()}-c{chunk}-sum"
    bench_id = f"wf2e-{label.lower()}-c{chunk}-upgl"
    if rev != "v1":
        ctx = ctx_of(label, bench_id, rev)
        bench_json, summary_json = ctx.bench_json, ctx.cell_file(cid, "summary.json")
    else:
        bench_json, summary_json = f"{RUNROOT}/{bench_id}/bench.json", f"{RUNROOT}/{cid}/summary.json"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/prefill_select.py", "summarize", "--bench", bench_json, "--chunk", str(chunk), "--context", label,
            "--json", summary_json]
    c = gcf.cpu_cell(cid, "FOXFIRE-WILDFIRE2-E", PLAN, argv, ["exit 0; summary.json holds the median server TTFT and prefill tok/s of the cell's requests and its clean-stop flag"],
                     ["tools/wildfire/prefill_select.py"], [summary_json])
    c["engine_key"], c["plan_id"], c["stage"] = "UPGL", (rctx.stage_plan_id(STAGE_OF[label], rev) if rev != "v1" else PID), "E-S"
    c["note"] = "min free VRAM, quality_ok and the P99 gap are joined from vram.json, the wf2e-q report and the wf2e-lat report by the operator's analysis step; an unjoined gate is `unmeasured` and never passes"
    return c
def vram_cell(srv: dict, rev: str = "v1") -> dict:
    cid = srv["id"]
    if rev != "v1":
        ctx = ctx_of(srv["context"], cid, rev)
        # no hand-built path: the validator receives (run root, executed plan id, cell id) and derives the GPU samples, the engine log named by the cell's server and the HOME itself
        argv = ["${FOXFIRE_PY}", "tools/wildfire/vram_measure.py", "check", "--run-root", ctx.runroot, "--plan-id", ctx.plan_id, "--cell-id", ctx.cell_id, "--json", ctx.vram_json]
        out = ctx.vram_json
    else:
        argv = ["${FOXFIRE_PY}", "tools/wildfire/vram_measure.py", "check", "--gpu-jsonl", f"{RUNROOT}/{PID}/{cid}.stdout.gpu.jsonl", "--home", f"{RUNROOT}/{cid}/home", "--json", f"{RUNROOT}/{cid}-vram/vram.json"]
        out = f"{RUNROOT}/{cid}-vram/vram.json"
    c = gcf.cpu_cell(f"{cid}-vram", "FOXFIRE-WILDFIRE2-E", PLAN, argv, ["exit 0 only when the step was sampled (>= 20 samples) and the minimum free VRAM is at least the 1,024 MiB safety reserve; "
                                                                      "vram.json holds peak and minimum free: scratch allocation and peak VRAM of this chunk"],
                     ["tools/wildfire/vram_measure.py"] + (["tools/wildfire/runtime_context.py"] if rev != "v1" else []), [out])
    c["engine_key"], c["plan_id"], c["stage"] = "UPGL", (ctx.plan_id if rev != "v1" else PID), srv["stage"]
    return c
def items_for(idx: dict, label: str) -> list[dict]:
    got = {e["cls"]: e for e in idx.values() if e["label"] == label and e["k"] == 0 and e["scheduled"] and e["cls"] in CLASSES}
    return [got[c] for c in CLASSES]
def _plan_ids(cells: list[dict], rev: str) -> list[dict]:
    """v2: every cell's plan_id label is the id of the plan that executes it (the label agrees with the paths the runtime context derives)."""
    if rev == "v1":
        return cells
    stage_of = {"E-A": "E-A", "E-B": "E-B", "E-C": "E-C", "E2": "E2"}
    for c in cells:
        st = c.get("stage")
        if st in stage_of:
            c["plan_id"] = rctx.stage_plan_id(st, rev)
        elif st == "E-S" and c["id"] != "wf2e-select":
            c["plan_id"] = rctx.stage_plan_id("E-A" if "-32k-" in c["id"] else "E-B", rev)
        elif c["id"] == "wf2e-select":
            c["plan_id"] = "wf2-e-prefill-v2 (offline join of E-A and E-B)"
    return cells
def stages(rev: str = "v1") -> dict[str, list[dict]]:
    idx = json.loads((ROOT / WL / "workloads.json").read_text())["items"]
    a, b, c, e2 = [], [], [], []
    for label, out in (("32K", a), ("128K", b)):
        items = items_for(idx, label)
        for ch in CHUNKS:
            cell = bench_cell(label, ch, items, rev)
            out += [cell, vram_cell(cell, rev), summarize_cell(label, ch, rev)]
    for ch in CHUNKS:
        a += [quality_cell(ch), latency_cell(ch)]
        c.append(dispatch_cell(ch))
    for stem in TOKEN_PROMPTS:
        c += [token_cell(stem, ch) for ch in CHUNKS]
    c += [token_cell_128k(ch) for ch in CHUNKS]
    sel = select_cell([(ctx_of(lb, f"wf2e-{lb.lower()}-c{ch}-upgl", rev).cell_file(f"wf2e-{lb.lower()}-c{ch}-sum", "summary.json") if rev == "v2" else f"{RUNROOT}/wf2e-{lb.lower()}-c{ch}-sum/summary.json")
                       for lb in LABELS for ch in CHUNKS], rev)
    for ch in E2_CHUNKS:
        for lab, eng in gcg.ABBA:
            e2.append(e2_cell(ch, lab, eng))
    return {k: _plan_ids(v, rev) for k, v in {"E-A": a, "E-B": b, "E-C": c, "E-S": [sel], "E2": e2}.items()}
def validate(cs: list[dict]) -> list[str]:
    errs = [e for c in cs for e in o2_cells.validate_cell(c, set(gcf.IDENT["engines"])) if "mode 'cpu'" not in e]
    ids = [c["id"] for c in cs]
    if len(ids) != len(set(ids)):
        errs.append("duplicate cell ids")
    text = json.dumps(cs)
    for bad in ("f-03-dflash2", "f-04-dflash2", "f02-verdict"):
        if bad in text:
            errs.append(f"a cell references a held plan: {bad}")
    for c in cs:
        if c["mode"] == "serve" and c["engine_key"] != "UPGL":
            errs.append(f"{c['id']}: a serve cell on {c['engine_key']}, E1 runs on UPGL only")
        if c.get("stage") == "E2" and c["engine_key"] not in ("UP", "UP135"):
            errs.append(f"{c['id']}: an E2 cell on {c['engine_key']}")
    # isolation: within a stage, cells of one context/ABBA group differ in exactly one of engine, toolchain, chunk
    for lab in ("32K", "128K"):
        sv = [c for c in cs if c.get("kind") == "prefill-benchmark" and c["context"] == lab]
        def masked(argv):
            a = argv[argv.index("--") + 1:]
            i = a.index("--prefill")
            return json.dumps(a[:i + 1] + a[i + 2:])
        base = {masked(c["argv"]) for c in sv}
        if sv and len(base) != 1:
            errs.append(f"{lab}: server argv differs by more than the chunk")
    return errs
def doc(rev: str = "v1") -> dict:
    if rev == "v3":
        return doc_v3()
    st = stages(rev)
    cells = [c for cs in st.values() for c in cs]
    meta = {}
    for k, cs in st.items():
        est = sum(c["est_s"] for c in cs)
        meta[k] = {"cells": [c["id"] for c in cs], "est_s": est, "budget_s": gd.budget_s(est), "optional": k in ("E-B", "E2")}
    return {"schema": 1, "plan": PLAN, "plan_id": PID if rev == "v1" else "wf2-e-prefill-v2", **({} if rev == "v1" else {"revision": rev, "runtime_context": "tools/wildfire/runtime_context.py"}),
            "campaign": "FOXFIRE WILDFIRE II section 7",
            "run": "never run by this tool; frozen by campaign.py after preflight and authorized separately. No GPU use on this host.",
            "audit": "docs/WILDFIRE2_PREFILL_AUDIT.md", "engines": {"E1": "UPGL 19c488ac (the Campaign H engine)", "E2": "UP 91d60ed1 versus UP135 e631ccfc (existing builds, no new build)"},
            "new_build_required": False, "candidates": {"E1": "chunk size only (flag change), 1024, 2048, 4096, 8192 against the c256 control", "E2": "toolchain only at the E1-selected chunk",
                                                         "kernel": "none: no kernel change is a candidate in this plan"},
            "memory": {"128K_decision": "all five chunks scheduled in ascending order inside E-B; a cell that fails allocation or breaches the 1,024 MiB reserve drops the larger chunks (dropped, not shrunk)",
                       "evidence": "H-07 min free 9,828 MiB at c256; chunk workspace lent from the expert cache, 0.31 GiB (c256) to 2.12 GiB (c8192), card peak varied 0.7 % across the sweep (Campaign R)"},
            "selection": {"tool": "tools/wildfire/prefill_select.py", "rule": "smallest chunk, within 10 % of the best eligible TTFT, at least 25 % below c256 in every context, gates: reserve, quality, P99 ratio 2.0"},
            "not_measured_here": ["128K decode interference (no 128K task in task_eval; the 32K cells carry the interference measure)"],
            "stages": meta, "cells": cells, "validation_errors": validate(cells)}
def doc_v3() -> dict:
    st = stages_v3()
    cells = [c for cs in st.values() for c in cs]
    meta = {k: {"cells": [c["id"] for c in cs], "est_s": sum(c["est_s"] for c in cs), "budget_s": gd.budget_s(sum(c["est_s"] for c in cs)), "optional": k == "E-B"} for k, cs in st.items()}
    return {"schema": 1, "plan": PLAN, "plan_id": "wf2-e-prefill-v3", "revision": "v3", "runtime_context": "tools/wildfire/runtime_context.py", "campaign": "FOXFIRE ASCENSION Part E2 (FLIGHTCHECK E-A follow-up)",
            "run": "never run by this tool; frozen by campaign.py after preflight and authorized separately. No GPU use on this host.",
            "engines": {"E1": "UPGL 19c488ac (the Campaign H engine), as FLIGHTCHECK E-A"}, "new_build_required": False,
            "tasks": {lab: {t: {"label_tokens": te.task_by_id(t).get("label_tokens"), "sentences": te.task_by_id(t).get("sentences")} for t in ts if t.startswith("rt-")} for lab, ts in V3_TASKS.items()},
            "inherited_32k": INHERITED_32K, "phoenix_elimination": PHOENIX_ELIMINATION,
            "not_measured_here": ["128K decode interference (no 128K concurrent-decode cell: the 32K lat cells carry the interference measure)"],
            "selection": {"tool": "tools/wildfire/prefill_select.py", "rule": "unchanged; the operator joins the inherited 32K summaries, the v3 32K q/lat reports and the v3 128K summaries offline"},
            "stages": meta, "cells": cells, "validation_errors": validate(cells)}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--revision", choices=REVISIONS, default="v1", help="v1 (default) reproduces the frozen WILDFIRE II plan data; v2 derives every evidence path from the runtime context")
    a = ap.parse_args(argv)
    d = doc(a.revision)
    if d["validation_errors"]:
        for e in d["validation_errors"]:
            print("gen_wildfire2_e:", e)
        return 1
    text = json.dumps(d, indent=1, sort_keys=True) + "\n"
    if a.check:
        out = {"v1": OUT, "v2": OUT_V2, "v3": OUT_V3}[a.revision]
        return 0 if out.exists() and out.read_text() == text else 1
    out = {"v1": OUT, "v2": OUT_V2, "v3": OUT_V3}[a.revision]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    for k, s in d["stages"].items():
        print(f"stage {k}: {len(s['cells'])} cells, est {s['est_s']} s, budget {s['budget_s']} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())

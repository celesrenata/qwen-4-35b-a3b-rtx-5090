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
OUT = ROOT / "results" / "wildfire" / "wildfire2" / "plan-e-cells.json"
RUNROOT, PORT = gcf.RUNROOT, gcf.PORT
PLAN, PID = "WF2-E", "wf2-e-prefill-v1"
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
def bench_cell(label: str, chunk: int, items: list[dict]) -> dict:
    cid = f"wf2e-{label.lower()}-c{chunk}-upgl"
    ctx = LABELS[label]
    ids = [e["id"] for e in items]
    srv = gcf.server_cmd("UPGL", "${FOXFIRE_PACK}", 0, ["--kv", KV], None, ctx, 1, prefill=chunk)
    argv = ["${FOXFIRE_PY}", "tools/wildfire/spec_bench_client.py", "--base-url", f"http://127.0.0.1:{PORT}", "--workloads", WL, "--arm", "s0", "--label", label, "--items", ",".join(ids),
            "--out", f"{RUNROOT}/{cid}/bench.json", "--done-log", f"{RUNROOT}/{cid}/bench.server.stdout", "--"] + srv
    est, worst = gf.bounds(gf.LOAD_S + gf.STOP_S + 30 + sum(gf.request_seconds(e["n_prompt_tokens"], e["max_new"]) + e["n_prompt_tokens"] / 1000 for e in items))
    return {"id": cid, "feat": "FOXFIRE-WILDFIRE2-E", "kind": "prefill-benchmark", "comparison": True, "engine_key": "UPGL", "mode": "serve", "plan": PLAN, "plan_id": PID,
            "stage": "E-A" if label == "32K" else "E-B", "argv": argv, "env": {}, "arm": "s0", "context": label, "kv": KV, "chunk": chunk, "server_log": "${RUN}/bench.server",
            "inputs": HOST_FILES + [f"{WL}/workloads.json", gsc.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")] + [f"{WL}/{i}.json" for i in ids], "est_s": est, "worst_s": worst,
            "preflight": dict(ggc.DECLARE, evidence=[f"{RUNROOT}/{cid}/bench.json", f"{RUNROOT}/{cid}/bench.server.stdout"]),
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
def select_cell(summaries: list[str]) -> dict:
    argv = ["${FOXFIRE_PY}", "tools/wildfire/prefill_select.py", "select", "--summaries", *summaries, "--json", f"{RUNROOT}/wf2e-select/select.json"]
    c = gcf.cpu_cell("wf2e-select", "FOXFIRE-WILDFIRE2-E", PLAN, argv,
                     ["exit 0 only when one chunk is selected: the smallest eligible chunk within 10 % of the best TTFT that lowers TTFT by at least 25 % against c256 in EVERY context, with at least "
                      "1,024 MiB free, no task kind below the c256 control and P99 inter-token gap at most 2.0 x the control's; exit 5 means no chunk qualifies and E2 is skipped"],
                     ["tools/wildfire/prefill_select.py"], [f"{RUNROOT}/wf2e-select/select.json"])
    c["engine_key"], c["plan_id"], c["stage"] = "UPGL", PID, "E-S"
    return c
def summarize_cell(label: str, chunk: int) -> dict:
    cid = f"wf2e-{label.lower()}-c{chunk}-sum"
    d = f"{RUNROOT}/wf2e-{label.lower()}-c{chunk}-upgl"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/prefill_select.py", "summarize", "--bench", f"{d}/bench.json", "--chunk", str(chunk), "--context", label,
            "--json", f"{RUNROOT}/{cid}/summary.json"]
    c = gcf.cpu_cell(cid, "FOXFIRE-WILDFIRE2-E", PLAN, argv, ["exit 0; summary.json holds the median server TTFT and prefill tok/s of the cell's requests and its clean-stop flag"],
                     ["tools/wildfire/prefill_select.py"], [f"{RUNROOT}/{cid}/summary.json"])
    c["engine_key"], c["plan_id"], c["stage"] = "UPGL", PID, "E-S"
    c["note"] = "min free VRAM, quality_ok and the P99 gap are joined from vram.json, the wf2e-q report and the wf2e-lat report by the operator's analysis step; an unjoined gate is `unmeasured` and never passes"
    return c
def vram_cell(srv: dict) -> dict:
    cid = srv["id"]
    argv = ["${FOXFIRE_PY}", "tools/wildfire/vram_measure.py", "check", "--gpu-jsonl", f"{RUNROOT}/{PID}/{cid}.stdout.gpu.jsonl", "--home", f"{RUNROOT}/{cid}/home", "--json", f"{RUNROOT}/{cid}-vram/vram.json"]
    c = gcf.cpu_cell(f"{cid}-vram", "FOXFIRE-WILDFIRE2-E", PLAN, argv, ["exit 0 only when the step was sampled (>= 20 samples) and the minimum free VRAM is at least the 1,024 MiB safety reserve; "
                                                                      "vram.json holds peak and minimum free: scratch allocation and peak VRAM of this chunk"],
                     ["tools/wildfire/vram_measure.py"], [f"{RUNROOT}/{cid}-vram/vram.json"])
    c["engine_key"], c["plan_id"], c["stage"] = "UPGL", PID, srv["stage"]
    return c
def items_for(idx: dict, label: str) -> list[dict]:
    got = {e["cls"]: e for e in idx.values() if e["label"] == label and e["k"] == 0 and e["scheduled"] and e["cls"] in CLASSES}
    return [got[c] for c in CLASSES]
def stages() -> dict[str, list[dict]]:
    idx = json.loads((ROOT / WL / "workloads.json").read_text())["items"]
    a, b, c, e2 = [], [], [], []
    for label, out in (("32K", a), ("128K", b)):
        items = items_for(idx, label)
        for ch in CHUNKS:
            cell = bench_cell(label, ch, items)
            out += [cell, vram_cell(cell), summarize_cell(label, ch)]
    for ch in CHUNKS:
        a += [quality_cell(ch), latency_cell(ch)]
        c.append(dispatch_cell(ch))
    for stem in TOKEN_PROMPTS:
        c += [token_cell(stem, ch) for ch in CHUNKS]
    c += [token_cell_128k(ch) for ch in CHUNKS]
    sel = select_cell([f"{RUNROOT}/wf2e-{lb.lower()}-c{ch}-sum/summary.json" for lb in LABELS for ch in CHUNKS])
    for ch in E2_CHUNKS:
        for lab, eng in gcg.ABBA:
            e2.append(e2_cell(ch, lab, eng))
    return {"E-A": a, "E-B": b, "E-C": c, "E-S": [sel], "E2": e2}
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
        if len(base) != 1:
            errs.append(f"{lab}: server argv differs by more than the chunk")
    return errs
def doc() -> dict:
    st = stages()
    cells = [c for cs in st.values() for c in cs]
    meta = {}
    for k, cs in st.items():
        est = sum(c["est_s"] for c in cs)
        meta[k] = {"cells": [c["id"] for c in cs], "est_s": est, "budget_s": gd.budget_s(est), "optional": k in ("E-B", "E2")}
    return {"schema": 1, "plan": PLAN, "plan_id": PID, "campaign": "FOXFIRE WILDFIRE II section 7",
            "run": "never run by this tool; frozen by campaign.py after preflight and authorized separately. No GPU use on this host.",
            "audit": "docs/WILDFIRE2_PREFILL_AUDIT.md", "engines": {"E1": "UPGL 19c488ac (the Campaign H engine)", "E2": "UP 91d60ed1 versus UP135 e631ccfc (existing builds, no new build)"},
            "new_build_required": False, "candidates": {"E1": "chunk size only (flag change), 1024, 2048, 4096, 8192 against the c256 control", "E2": "toolchain only at the E1-selected chunk",
                                                         "kernel": "none: no kernel change is a candidate in this plan"},
            "memory": {"128K_decision": "all five chunks scheduled in ascending order inside E-B; a cell that fails allocation or breaches the 1,024 MiB reserve drops the larger chunks (dropped, not shrunk)",
                       "evidence": "H-07 min free 9,828 MiB at c256; chunk workspace lent from the expert cache, 0.31 GiB (c256) to 2.12 GiB (c8192), card peak varied 0.7 % across the sweep (Campaign R)"},
            "selection": {"tool": "tools/wildfire/prefill_select.py", "rule": "smallest chunk, within 10 % of the best eligible TTFT, at least 25 % below c256 in every context, gates: reserve, quality, P99 ratio 2.0"},
            "not_measured_here": ["128K decode interference (no 128K task in task_eval; the 32K cells carry the interference measure)"],
            "stages": meta, "cells": cells, "validation_errors": validate(cells)}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    d = doc()
    if d["validation_errors"]:
        for e in d["validation_errors"]:
            print("gen_wildfire2_e:", e)
        return 1
    text = json.dumps(d, indent=1, sort_keys=True) + "\n"
    if a.check:
        return 0 if OUT.exists() and OUT.read_text() == text else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    for k, s in d["stages"].items():
        print(f"stage {k}: {len(s['cells'])} cells, est {s['est_s']} s, budget {s['budget_s']} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())

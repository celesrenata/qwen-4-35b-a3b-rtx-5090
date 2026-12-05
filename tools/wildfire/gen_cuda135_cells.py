#!/usr/bin/env python3
"""Writes results/wildfire/overdrive2/cuda135-cells.json and prefill-quality-cells.json (OVERDRIVE phase 2 FEAT-005; data only, nothing is run).
  gen_cuda135_cells.py [--check]    write, or with --check exit 1 when a committed file differs

cuda135-cells.json
  c135-dec8K-*, c135-pf32K-*   ABBA of UP (CUDA 13.3, engine key UP) against UP135 (CUDA 13.5, same source and series), 8K decode (spec 2, 128 new) and 32K prefill
                               (chunk 4096, 64 new), same flags; ids are compared by tools/wildfire/ab_compare.py (stdout copies named greedy_{A1,B1,B2,A2}.stdout)
  c135-nsys-*                  nsys pairs for the kernel-family timing (the control pair showed routed-expert kernels 6.5 % slower on 13.5)
  dplan-*                      PR 1293 + PR 1284 dispatch proof (source: the pin contains both): kernel names expected in nsys and the round latency
prefill-quality-cells.json
  pq-q-*     task quality at chunk c256 / c4096 / c8192 / auto (tools/wildfire/task_eval.py: structured output, tool calls, coding, retrieval)
  pq-lat-*   concurrent decode latency P50/P95/P99 (inter-token gaps of 2 streaming decodes while two 32K prompts are prefilled)
  pq-alloc-* prefill workspace and VRAM after load per chunk (PR 1227 scratch fix), plus the control engine for the delta
  pq-tok-*   greedy token identity on held-out prompts, DIAGNOSTIC ONLY
The two arms of the toolchain A/B differ in nvcc, cuBLAS, CCCL, cudart and nvrtc together: a toolchain A/B, never a compiler-only claim."""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_dflash2_cells as g2  # noqa: E402
import gen_server_cells as gs  # noqa: E402
import task_eval as te  # noqa: E402
from server_regress.workload import hash_ids, spec_config_from_argv  # noqa: E402

OD2 = ROOT / "results" / "wildfire" / "overdrive2"
OUT_C135, OUT_PQ = OD2 / "cuda135-cells.json", OD2 / "prefill-quality-cells.json"
PROFILE = g2.PROFILE
RUN = "${FOXFIRE_RUN_ROOT}"
CHUNKS = ("256", "4096", "8192", "auto")
ABBA = (("A1", "UP"), ("B1", "UP135"), ("B2", "UP135"), ("A2", "UP"))
TOOLCHAIN_NOTE = "A = UP (CUDA 13.3), B = UP135 (CUDA 13.5): same upstream source bd262913, same series.upstream, same flags; nvcc, cuBLAS, CCCL, cudart and nvrtc differ together"
# the 1293 device-planned MoE tail: kernels the source says the one-card path launches (src/models/qwen4exp/kernels/dec_moe*.cu*, native_moe.cu)
DPLAN_KERNELS_EXPECTED = ["dm_route_kernel", "dm_combine4_kernel", "dm_vram_kernel or dm_vram_tma_kernel or dm_gu_kernel (CUDA0's own tier)"]
DPLAN_KERNELS_ABSENT = ["dm_peer_kernel (the peer card's persistent kernel; there is no peer on one card)"]


def ctl(chunk, placement=None, residency=None):
    c = dict(g2.CONTROLS)
    c["prefill_chunking"] = f"--prefill {chunk} on both sides of every comparison"
    if placement:
        c["expert_placement"] = placement
    if residency:
        c["cache_residency"] = residency
    return c


def ids_info(rel, max_new):
    ids = g2.read_ids(ROOT / rel)
    ctx = next(c for c in (8192, 16384, 32768, 65536, 131072) if len(ids) + max_new + 64 <= c)
    return {"ids": rel, "n": len(ids), "sha": hash_ids(ids), "ctx": ctx}


def gen_argv(w, chunk, spec, new, extra=(), draft_log=None):
    a = ["--model", "${FOXFIRE_PACK}", "--tokens-file", w["ids"], "--max-context", str(w["ctx"]), "--kv", "fp16", "--spec", str(spec), "--drafter", "mtp",
         "--prefill", str(chunk), "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--expert-profile", PROFILE, "--stats"]
    if draft_log and spec >= 2:
        a += ["--draft-log", f"{RUN}/{draft_log}/{draft_log}.draft.log"]
    return a + list(extra) + ["--max-new", str(new)]


def workload(argv, w, new):
    d = {k: v for k, v in spec_config_from_argv(argv).items() if v is not None}
    d.update(prompt_ids_sha256=w["sha"], prompt_tokens=w["n"], max_tokens=new, end="length", generated_tokens=new)
    return d


def gen_cell(cid, feat, kind, engine, w, chunk, spec, new, evidence, assertions, acceptance, controls, comparison=True, extra_argv=(), nsys=None, **more):
    argv = gen_argv(w, chunk, spec, new, extra_argv, cid)
    est, worst = g2.bounds(w["n"], new, spec)
    c = {"id": cid, "feat": feat, "kind": kind, "comparison": comparison, "engine_key": engine, "mode": "generate", "argv": argv, "pack": "r0",
         "inputs": [w["ids"], PROFILE], "est_s": est, "worst_s": worst, "evidence_class": evidence, "controls": controls,
         "assertions": ["exit 0", "workload identity valid (declared prompt ids SHA-256, prompt tokens, max new, end reason, speculation configuration)", *assertions],
         "acceptance": acceptance, "workload": workload(argv, w, new)}
    if not comparison:
        c.pop("controls")
    if nsys:
        out = f"{RUN}/{cid}/{cid}"
        c["wrapper"] = ["${FOXFIRE_NSYS_BIN}", "profile", "--trace=cuda,nvtx,osrt", "--cuda-graph-trace=node", "--sample=none", "--cpuctxsw=none", "--duration=150",
                        "--force-overwrite=true", "--export=sqlite", "-o", out, "--"]
        c["outputs"] = [f"{out}.nsys-rep", f"{out}.sqlite"]
        c["est_s"], c["worst_s"] = round(3 * est + 30, 1), int(round(3 * worst + 30, -1))
    c.update(more)
    return c


def cuda135_cells():
    out = []
    dec, pf = ids_info("results/wildfire/ids/coding_8K.txt", 128), ids_info("results/wildfire/ids/coding_32K.txt", 64)
    for tag, w, chunk, new in (("dec8K", dec, 256, 128), ("pf32K", pf, 4096, 64)):
        for label, eng in ABBA:
            cid = f"c135-{tag}-{label}"
            out.append(gen_cell(cid, "FEAT-005", "toolchain-abba", eng, w, chunk, 2, new, "qualified performance",
                                ["stdout `decode` and `time to first token` lines parse (ab_compare.parse)", "closure manifest of the engine under test records its bin/basalt SHA-256 (identities.json)"],
                                [f"{TOOLCHAIN_NOTE}. ABBA order A1, B1, B2, A2, fresh process each, one window; decode tok/s and prefill figures per arm with the ABBA means",
                                 "tools/wildfire/ab_compare.py on the four stdout files (copied as greedy_A1/B1/B2/A2.stdout): identical generated ids are the correctness gate, throughput is never a pass criterion; "
                                 "a difference is a finding to localize (the control pair 2a4a5a79/86a4db34 was identical)"],
                                ctl(chunk), group=f"c135-{tag}", abba_label=label, abba_order=[a for a, _ in ABBA], arm="A" if eng == "UP" else "B",
                                ab_compare_stdout=f"greedy_{label}.stdout", context="8K" if tag == "dec8K" else "32K", toolchain=("13.3" if eng == "UP" else "13.5")))
    for tag, w, chunk, new, pair in (("dec8K", dec, 256, 64, "decode"), ("pf32K", pf, 4096, 1, "prefill")):
        for eng in ("UP", "UP135"):
            cid = f"c135-nsys-{tag}-{eng.lower()}"
            out.append(gen_cell(cid, "FEAT-005", "toolchain-nsys", eng, w, chunk, 2, new, "runtime dispatch",
                                ["nsys-rep and sqlite written (150 s duration cap)", "kernel names and per-family GPU time extracted by tools/wildfire/nsys_breakdown.py"],
                                [f"{TOOLCHAIN_NOTE}. Kernel-family {pair} timing of the pair: the control pair showed routed-expert kernels 6.5 % slower on 13.5; "
                                 "a family that is slower under 13.5 here is reported next to the ABBA figure, never inferred from the static register audit",
                                 "kernel name sets of the two traces compared; a name present in one and absent in the other is reported (runtime dispatch, not a performance claim)"],
                                ctl(chunk), nsys=True, group=f"c135-nsys-{tag}", arm="A" if eng == "UP" else "B", toolchain=("13.3" if eng == "UP" else "13.5"),
                                optional="nsys pairs run when the window budget allows (step 2: 'if budget allows')"))
    # PR 1293 + PR 1284: the device-planned MoE tail needs experts that are NOT all resident
    mixed = ["--expert-cache", "4096"]
    mix_ctl = gs.MIXED
    d8 = ids_info("results/wildfire/ids/coding_8K.txt", 64)
    out.append(gen_cell("dplan-nsys-mixed-up", "FEAT-005", "dplan-dispatch", "UP", d8, 256, 8, 64, "runtime dispatch",
                        ["engine log has no 'the device-planned MoE tail is off' line (that warning names the reason: every expert is resident, no host residency table, window too large, unsupported expert format)",
                         "engine log reports 'on the CPU N' with N > 0 (the placement is not all-resident)"],
                        ["nsys kernel names include " + "; ".join(DPLAN_KERNELS_EXPECTED) + " and not " + "; ".join(DPLAN_KERNELS_ABSENT) + " (source-derived expectation, runtime dispatch is what this cell proves)",
                         "512-wide experts and rows: source says dm_rows = min(16, kDmCap 128 / top-k 8) = 16 on one card (peers keep kVerifyDmMaxT 12); generate mode caps a window at 8 rows, "
                         "so the 9..16-row windows are exercised by the server cell verify-rows-gt8-mixed (server-cells.json), not here",
                         "PR 1284 (CPU expert row stride from the model width, decode/expert_dispatch.cpp) is on the path of every CPU-computed expert of this cell: no hang, no NaN, ids recorded"],
                        mix_ctl, extra_argv=mixed, nsys=True, group="dplan", pr=["1293", "1284"], spec_note="--spec 8: lookup windows up to 8 rows"))
    out.append(gen_cell("dplan-round-mixed-up", "FEAT-005", "dplan-round", "UP", d8, 256, 8, 64, "qualified performance",
                        ["draft log written: W lines carry pre/window/post ms", "engine log reports 'on the CPU N' with N > 0"],
                        ["round latency (pre + window + post ms) by verify width W from the draft log, mixed residency, no profiler. 1293's RTX 5080 gains are claims to measure here, not a transfer: "
                         "there is no engine switch that turns the tail off at the same placement, so the cell has no like-for-like 'tail off' arm; a host-planned arm needs a patch (0013, not built, see findings)"],
                        mix_ctl, extra_argv=mixed, group="dplan", pr=["1293", "1284"]))
    out.append(gen_cell("dplan-round-resident-up", "FEAT-005", "dplan-round", "UP", d8, 256, 8, 64, "qualified performance",
                        ["engine log has 'the device-planned MoE tail is off: every expert is resident'"],
                        ["reference round latency with the tail OFF (all experts resident): NOT a like-for-like comparison with dplan-round-mixed-up (placement differs); "
                         "it shows what the resident-expert path costs, nothing more"],
                        mix_ctl, comparison=False, group="dplan", pr=["1293"]))
    return out


def server_cmd(chunk, port=gs.PORT):
    cmd = gs.server_cmd("UP", 2, max_context=40960, batch=4)
    cmd[cmd.index("--prefill") + 1] = chunk if chunk != "auto" else "auto"
    cmd[cmd.index("--port") + 1] = str(port)
    return cmd


def pq_serve_cell(cid, chunk, task_ids, concurrent, kind, evidence, assertions, acceptance):
    sizes = {t["id"]: t for t in te.all_tasks()}
    ids = task_ids or list(sizes)
    prompt = sum(sizes[i].get("approx_prompt_tokens", 400) for i in ids)
    new = sum(te.MAX_NEW[sizes[i]["kind"]] for i in ids)
    worst = int(round(gs.LOAD_WORST_S + gs.SHUTDOWN_S + 5 * len(ids) + prompt / 1000 + new / 50 + (60 if concurrent else 0), -1))
    argv = ["${FOXFIRE_PY}", "tools/wildfire/task_eval.py", "run", "--base-url", f"http://127.0.0.1:{gs.PORT}", "--out", f"{RUN}/{cid}"]
    if task_ids:
        argv += ["--tasks", ",".join(task_ids)]
    if concurrent:
        argv += ["--concurrent-decode", str(concurrent)]
    argv += ["--"] + server_cmd(chunk)
    return {"id": cid, "feat": "FEAT-005", "kind": kind, "comparison": True, "engine_key": "UP", "mode": "serve", "argv": argv,
            "inputs": ["tools/wildfire/task_eval.py", "tools/wildfire/server_regress/client.py", PROFILE], "est_s": worst // 2, "worst_s": worst,
            "evidence_class": evidence, "controls": ctl(chunk), "assertions": assertions, "acceptance": acceptance, "chunk": chunk, "tasks": ids, "group": f"pq-{kind}"}


def pq_cells():
    out = []
    for ch in CHUNKS:
        c = f"c{ch}" if ch != "auto" else "auto"
        out.append(pq_serve_cell(f"pq-q-{c}-up", ch, None, 0, "quality", "qualified performance",
                                 ["server healthy, SIGINT exit 0 (server_stop in report.json)", "outputs.json and report.json written; every task has a recorded status 200 and usage",
                                  "engine log 'prompt chunk auto: N tokens' recorded when the chunk is auto (the auto value is derived from the lendable expert slots, not a constant)"],
                                 ["tools/wildfire/task_eval.py grade: pass rate per kind (structured, tool_call, coding, retrieval) at this chunk; the same 14 tasks at every chunk, temperature 0",
                                  "a chunk qualifies for a quality claim only if no kind is below the c256 rate; the generated token ids are NOT the criterion (c4096 changed greedy tokens at token 5-8 on held-out prompts)"]))
        out.append(pq_serve_cell(f"pq-lat-{c}-up", ch, ["rt-32k-d25", "rt-32k-d75"], 2, "latency", "qualified performance",
                                 ["server healthy, SIGINT exit 0", "2 background streams delivered content events before the first long prompt (settle 5 s)"],
                                 ["inter-token gap P50, P95, P99 and max (ms) of the 2 concurrent streaming decodes while two ~32K prompts are prefilled at this chunk (task_eval latency_stats); "
                                  "a larger chunk is expected to raise the tail: the P99 is the cost side of the chunk's prefill gain",
                                  "the FEAT-002 harness (server_regress client and ServerProc) starts and stops the server; this cell is its latency counterpart"]))
    ws = ids_info("results/wildfire/ids/coding_32K.txt", 1)
    for ch in CHUNKS:
        c = f"c{ch}" if ch != "auto" else "auto"
        out.append(gen_cell(f"pq-alloc-{c}-up", "FEAT-005", "prefill-alloc", "UP", ws, ch, 0, 1, "runtime dispatch",
                            ["engine log load lines and 'prompt chunk auto: N tokens' when auto", "nvidia-smi memory.used at 1 Hz, plateau after load and peak during the prefill"],
                            ["prefill workspace per chunk = peak VRAM during the 32K prefill minus the plateau after load. PR 1227 (in the pin): the fp4_fused MoE scratch no longer sizes the MMQ "
                             "fallback for chunks above FP4_MIN_TOKENS (about 410 MiB claimed): read the delta between chunks and against the control cell"],
                            ctl(ch), group="pq-alloc", drafter_note="spec 0: no drafter state in the workspace figure"))
    out.append(gen_cell("pq-alloc-c4096-a", "FEAT-005", "prefill-alloc", "A", ws, "4096", 0, 1, "runtime dispatch",
                        ["same flags as pq-alloc-c4096-up except --drafter (control engine 53aa09a6 has no 1227 fix)"],
                        ["workspace delta UP versus the control at chunk 4096: includes every difference between the trees, not only PR 1227 (confounded, labelled)"],
                        ctl("4096"), group="pq-alloc"))
    out[-1]["argv"] = [x for i, x in enumerate(out[-1]["argv"]) if x != "--drafter" and (i == 0 or out[-1]["argv"][i - 1] != "--drafter")]
    out[-1]["workload"] = workload(out[-1]["argv"], ws, 1)
    # held-out prompts, token identity as a diagnostic across chunks
    for cls, stem in (("structured", "structured_8K"), ("reasoning", "reasoning_8K"), ("tools", "tool_call_8K")):
        w = ids_info(f"results/wildfire/ids/{stem}.txt", 64)
        for ch in CHUNKS:
            c = f"c{ch}" if ch != "auto" else "auto"
            out.append(gen_cell(f"pq-tok-{cls}-{c}-up", "FEAT-005", "prefill-token-diagnostic", "UP", w, ch, 0, 64, "measured numerical correctness",
                                ["64 generated ids recorded", "engine log 'prompt chunk auto: N tokens' when auto"],
                                ["DIAGNOSTIC ONLY: first differing id against the c256 run of the same prompt (task_eval.token_identity). A difference is not a quality verdict and an identity is not either; "
                                 "the verdicts are the pq-q and pq-lat cells. Candidate cause to test only if differences appear: upstream ed511041 (pinned algorithm per dense prompt product shape)"],
                                ctl(ch), group=f"pq-tok-{cls}", diagnostic_only=True, prompt_class=cls))
    return out


def facts():
    return {
        "source": "work/upstream/basalt at bd262913 (pins/upstream.lock): read, not run",
        "pr1293_device_planned_moe": {
            "present_in_pin": True, "merge": "4cbf9e366ab3f1c69f871bc42171f6820a70c4df",
            "expert_width": "dec_moe_formats_ok(..., peer) takes whether a peer joins; with no peer any expert width the grouped kernels take is accepted, so 512-wide experts (2048 hidden, 256 experts, top-8) plan the MoE tail on the device",
            "rows": "Verifier::dm_init (decode/verify/expert_resources.cpp): rows = peers ? kVerifyDmMaxT (12) : min(kVerifyDmMaxRows (16), kDmCap (128) / top-k) = 16 for top-8; dm_rows_ = min(max_t_, rows)",
            "off_when": ["the experts are not a native pack", "every expert is resident", "no host residency table", "the window is too large (rows * k > kDmCap)", "an expert format the kernels do not cover"],
            "batch": "a batch window takes the tail only when R <= dm_rows_ (batch_execution.cpp:161); more rows plan on the host",
            "switch": "none: there is no flag or environment variable that turns the tail off at the same placement",
            "log": "off: 'basalt verify: the device-planned MoE tail is off: <reason>' (warn)"},
        "pr1284_cpu_stride": {"present_in_pin": True, "merge": "da89c7cab40175b7ca208cfc1c918ac482d77af6", "change": "decode/expert_dispatch.cpp: the row stride of x_f and out is the model's width (lay.fmt[d.layers].n_embd)"},
        "pr1227_prefill": {
            "present_in_pin": True, "merge": "3536659f230b601e7029f7ba8b28268ccfe0c7a9",
            "platform_independent": ["include/basalt/prefill/chunk_plan.hpp one_card_chunks: a head chunk is used only when the balanced tail chunk is larger than it (the old `if (head >= want) head = 0` could leave a head chunk that the tail chunk did not exceed)",
                                     "prefill/layout.cpp moe_bufs: the MMQ fallback scratch is sized for min(T, FP4_MIN_TOKENS - 1) rows instead of min(T, stream_all_min() - 1) (the ~410 MiB claim; measured by pq-alloc cells)"],
            "windows_specific_synchronization": ["prefill/run.hpp give_back: cudaStreamQuery(m.cs) before releasing slots", "prefill/stream.cpp: cudaStreamQuery(m.copy) flushes every 16 copies and at job ends",
                                                 "prefill/expert_fp4.cpp: core::progress_beat() per fp4 batch (watchdog beat)"],
            "decision": "all three are in the pin and active in UP; no patch was written. The flush calls are WDDM-motivated; they are not removed or isolated here (no evidence that they cost anything on this driver, and removing them would be a separate candidate)"},
        "prefill_chunk_option": {
            "flag": "--prefill N | auto | auto:N (flags.cpp); not given = auto with fit and a 65536 ceiling (cli/options.cpp resolve_model_options)",
            "auto_value": "not a constant: load/prefill.cpp plan_lend picks the largest chunk the lendable expert slots hold (ceiling 65536 for plain auto, 8192/16384/32768/65536 for auto:N), then request_chunk() shrinks it to what the prompt needs; logged as 'prompt chunk auto: N tokens'",
            "without_profile": "auto with no --expert-profile falls back to a fixed 2048"}}


def document_c135():
    return {"schema": 1, "run": "never run by this tool; each cell is an independently authorized GPU experiment staged by FEAT-009. No GPU use on this host.",
            "engine_keys": ["UP", "UP135"], "toolchain_note": TOOLCHAIN_NOTE, "source_facts": facts(), "cells": cuda135_cells()}


def document_pq():
    return {"schema": 1, "run": "never run by this tool; each cell is an independently authorized GPU experiment staged by FEAT-009. No GPU use on this host.",
            "chunks": list(CHUNKS), "task_eval": "tools/wildfire/task_eval.py (deterministic validators, CPU-tested by tests/wildfire/test_task_eval.py)",
            "token_identity": "diagnostic only: never a pass criterion", "tasks": [{"id": t["id"], "kind": t["kind"]} for t in te.all_tasks()], "cells": pq_cells()}


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    files = ((OUT_C135, json.dumps(document_c135(), indent=1) + "\n"), (OUT_PQ, json.dumps(document_pq(), indent=1) + "\n"))
    if a.check:
        return 0 if all(p.exists() and p.read_text() == t for p, t in files) else 1
    for p, t in files:
        p.write_text(t)
        print(f"{len(json.loads(t)['cells'])} cells -> {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

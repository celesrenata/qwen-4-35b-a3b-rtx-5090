#!/usr/bin/env python3
"""Writes results/wildfire/overdrive2/server-cells.json: the server-mode gate cells and the GHOSTWIRE mixed-residency cells (data only;
nothing here starts a server or an engine).
  gen_server_cells.py [--check]    write, or with --check exit 1 when the committed file differs
Serve cells run tools/wildfire/server_regress.py (run mode) with the server as its child: `run ... -- SERVER_COMMAND`. Each compares to a
reference directory written by a reference cell of the SAME engine and flags (`srv-ref-*`, one fresh server per request, --fresh request):
a possible numerics difference between engines (token index 20, docs/UPSTREAM_DIVERGENCE.md) would otherwise read as a state bug.
Scenario names equal the gate-cells.json ids (results/wildfire/upstream/gate-cells.json), plus reused-slot-ple-1349 (PR 1349),
spec-rejection-forced (--spec-corrupt) and ghostwire-mixed-residency (patch 0005).
GHOSTWIRE mixed residency, from the source (flags read, not guessed): the prefill D2H copy is guarded by n_cpu > 0 (patch 0005), and
n_cpu > 0 needs experts OUTSIDE the VRAM expert cache whose blob has a host copy and at most MAXT=8 rows in the chunk
(prefill/cpu_experts.cpp cpu_select; kernels/cpu/kq_avx2.cpp MAXT). With --expert-profile the host copies are on by default
(cli/options.cpp: mmap_experts + resident_cpu_experts + resident_pin + resident_soft), so the one flag that forces CPU rows is
`--expert-cache 4096` (total slots, 102 per layer instead of 256: core/expert_tier.cpp cap_per_layer = expert_cache / n_layers).
`--prefill-cpu-share` defaults to 0.6 (load/prefill.cpp), `--prefill 256` keeps the per-expert row counts under 8 for the rarer experts.
The cells assert the engine line 'on the CPU N' with N > 0; if the run reports 'on the CPU 0' the cell is inconclusive, not a pass."""
import argparse
import json
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "wildfire" / "overdrive2" / "server-cells.json"
GATE_ORDER = ["seq-long-then-short", "seq-short-then-long", "spec-rejection", "eos", "cache-reuse", "cancel-slot-reuse", "long-retrieval", "six-sessions",
              "verify-rows-gt8"]
# scenario -> (requests issued in run mode, prompt tokens in total, new tokens in total, cancellations); defaults of server_regress (max 32, long 8192, needles 8192/32768)
SIZES = {"seq-long-then-short": (4, 16500, 128, 0), "seq-short-then-long": (4, 16500, 128, 0), "spec-rejection": (4, 100, 256, 0), "eos": (3, 100, 259, 0),
         "cache-reuse": (3, 1500, 96, 0), "cancel-slot-reuse": (3, 16500, 96 + 256, 2), "long-retrieval": (3, 41000, 64, 0), "six-sessions": (6, 2200, 192, 0),
         "verify-rows-gt8": (12, 600, 768, 0), "ple-reused-slot": (3, 1200, 96, 0), "ghostwire-mixed-residency": (2, 8300, 64, 0)}
UNIQUE_REFERENCE_REQUESTS = 28            # distinct (prompt, max_tokens) of all eleven scenarios (reference mode issues each once); drift-tested against the stub
SUFFIX = {"A": "", "GW": "_GW", "UP": "_UP"}
LOAD_WORST_S, SHUTDOWN_S = 45, 15         # server load worst case (Campaign R recalibration) and SIGINT exit allowance
PORT = 18190
RUNROOT = "${FOXFIRE_RUN_ROOT}"
PROFILE = "${FOXFIRE_REPO_ROOT}/results/firstlight/expert-profile-qwen4exp-40x256.prof"
CODE = ["tools/wildfire/server_regress.py", "tools/wildfire/server_regress/runner.py", "tools/wildfire/server_regress/scenarios.py", "tools/wildfire/server_regress/client.py",
        "tools/wildfire/server_regress/compare.py", "tools/wildfire/server_regress/workload.py", "tools/wildfire/spec_counters.py"]
def controls(placement, residency):
    return {"expert_placement": placement, "cache_residency": residency,
            "prefill_chunking": "--prefill 256 on the server of both the reference and the run (the prompt lengths differ from cell to cell, the chunk size does not)",
            "conversation_restore": "reference: fresh server process per request (--fresh request), no restore possible; run: the conversation cache is what the cell tests, "
                                    "so its cached token count is read from the server (usage.prompt_tokens_details.cached_tokens) and recorded, not assumed"}
ALL_RESIDENT = controls("all 10240 expert slots resident in the GPU cache (--expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof, --vram-reserve-mib 1024), "
                        "identical argv for the reference and the run except --draft-log and --spec where the cell says so",
                        "same pack file, page cache warm after the first load, 0 adaptive swaps")
MIXED = controls("--expert-cache 4096 on both sides: 4096 of 10240 expert slots in the GPU cache, the rest host-pinned by the profile order; the engine line must report "
                 "'on the CPU N' with N > 0 on both sides (PR 1337: CPU experts round differently, so GW and the control are compared at the SAME placement only)",
                 "same pack file, page cache warm, RAM complement as the engine reports it at start; the same --expert-cache and profile on both sides")
def server_cmd(engine, spec, extra=(), draft_log=None, max_context=40960, batch=6):
    c = ["${FOXFIRE_ENGINE_BIN" + SUFFIX[engine] + "}", "serve", "${FOXFIRE_PACK}", "--python", "${FOXFIRE_SERVE_PY}/bin/python3", "--port", str(PORT),
         "--max-context", str(max_context), "--spec", str(spec), "--prefill", "256", "--max-running", str(batch), "--gpu", "0", "--vram-reserve-mib", "1024",
         "--expert-profile", PROFILE]
    c += list(extra)
    if draft_log:
        c += ["--draft-log", draft_log]
    return c
def bounds(names):
    """(est_s, worst_s) of a run cell over scenarios: load + sequential worst case per request (5 s + prompt/1000 + new/50) + 1 s per cancel settle. est is half the worst
    (assumption until measured: the O-02 server request took about 30 s end to end including load)."""
    worst = LOAD_WORST_S + SHUTDOWN_S
    for n in names:
        r, p, new, c = SIZES[n]
        worst += 5 * r + p / 1000 + new / 50 + 2 * c
    worst = int(round(worst + 9, -1))
    return worst // 2, worst
def ref_bounds(n_requests):
    """One server start per request (45 s load + 15 s exit + 5 s request) plus the long prompts' prefill (8K and 32K needles) as a flat 150 s allowance."""
    worst = int(round(n_requests * (LOAD_WORST_S + SHUTDOWN_S + 5) + 150, -1))
    return worst // 2, worst
def run_argv(cell, names, engine, spec, ref, extra_server=(), extra_cli=(), declared=None):
    dl = f"{RUNROOT}/{cell}/{cell}.draft.log"
    a = ["${FOXFIRE_PY}", "tools/wildfire/server_regress.py", "run", "--base-url", f"http://127.0.0.1:{PORT}", "--scenarios", ",".join(names), "--out", f"{RUNROOT}/{cell}",
         "--reference", f"{RUNROOT}/{ref}", "--draft-log", dl, "--engine-log", f"{RUNROOT}/{cell}/server.stderr", "--declare-json", json.dumps(declared or {"spec": spec}, sort_keys=True),
         *extra_cli, "--"]
    return a + server_cmd(engine, spec, extra_server, dl)
def serve_cell(sid, scenario, engine, ref, desc, spec=2, extra_server=(), extra_cli=(), declared=None, ctl=ALL_RESIDENT, extra_assert=(), extra_accept=(), names=None):
    est, worst = bounds(names or [scenario])
    return {"id": sid, "feat": "FEAT-002", "kind": "server-regression", "comparison": True, "engine_key": engine, "mode": "serve", "scenario": scenario,
            "argv": run_argv(sid, names or [scenario], engine, spec, ref, extra_server, extra_cli, declared),
            "reference_cell": ref,
            "inputs": CODE + ["results/firstlight/expert-profile-qwen4exp-40x256.prof"], "est_s": est, "worst_s": worst,
            "evidence_class": "measured numerical correctness", "controls": ctl,
            "assertions": ["server healthy, SIGINT exit 0 (server_stop in run.json)", f"{scenario}.json status pass (exit 0); invalid_workload is exit 3 and excluded from performance numbers",
                           "workload identity (prompt tokens, requested and generated tokens, end reason, speculation configuration, effective verify width) valid for every request",
                           "MANIFEST.sha256 written for the output directory", *extra_assert],
            "acceptance": [desc, "every request token-exact (text, completion count, finish reason) to the same-engine fresh-server reference " + ref, *extra_accept]}
def ref_cell(rid, names, engine, spec, desc, n_requests, extra_server=(), ctl=ALL_RESIDENT):
    est, worst = ref_bounds(n_requests)
    a = ["${FOXFIRE_PY}", "tools/wildfire/server_regress.py", "reference", "--base-url", f"http://127.0.0.1:{PORT}", "--scenarios", ",".join(names), "--out", f"{RUNROOT}/{rid}",
         "--fresh", "request", "--declare-json", json.dumps({"spec": spec}), "--engine-log", f"{RUNROOT}/{rid}/server.stderr", "--"] + server_cmd(engine, spec, extra_server)
    return {"id": rid, "feat": "FEAT-002", "kind": "server-reference", "comparison": True, "engine_key": engine, "mode": "serve", "argv": a,
            "inputs": CODE + ["results/firstlight/expert-profile-qwen4exp-40x256.prof"], "est_s": est, "worst_s": worst,
            "evidence_class": "measured numerical correctness", "controls": ctl,
            "assertions": ["every request status 200", "reference.json and MANIFEST.sha256 written", "requests_with_cache_hits recorded (a nonzero count marks a request that was not fresh)"],
            "acceptance": [desc, "each request ran alone on a freshly started server (server restarted before every request); identical requests issued once"]}
def nsys_wrapper(cell):
    out = f"{RUNROOT}/{cell}/{cell}"
    return ["${FOXFIRE_NSYS_BIN}", "profile", "--trace=cuda,nvtx,osrt", "--cuda-graph-trace=node", "--sample=none", "--cpuctxsw=none", "--duration=150", "--force-overwrite=true",
            "--export=sqlite", "-o", out, "--"], [f"{out}.nsys-rep", f"{out}.sqlite"]
def gen_cell(cid, engine, chunk, desc, nsys=False):
    argv = ["--model", "${FOXFIRE_PACK}", "--tokens-file", "results/wildfire/ids/coding_8K.txt", "--max-context", "8192", "--kv", "fp16", "--spec", "0", "--prefill", str(chunk),
            "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--expert-profile", "results/firstlight/expert-profile-qwen4exp-40x256.prof", "--expert-cache", "4096",
            "--stats", "--max-new", "64"]
    c = {"id": cid, "feat": "FEAT-002", "kind": "ghostwire-residency", "comparison": True, "engine_key": engine, "mode": "generate", "argv": argv,
         "inputs": ["results/wildfire/ids/coding_8K.txt", "results/firstlight/expert-profile-qwen4exp-40x256.prof"],
         "est_s": 90 if nsys else 40, "worst_s": 600 if nsys else 200, "evidence_class": "runtime dispatch" if nsys else "measured numerical correctness", "controls": MIXED,
         "assertions": ["exit 0", "64 generated ids", "prefill log line reports 'on the CPU N' with N > 0 (else the cell is inconclusive, not a pass)",
                        "no 'every expert is resident' line (the device-planned MoE tail is a different path when all experts are resident)"],
         "acceptance": [desc]}
    if nsys:
        c["wrapper"], c["outputs"] = nsys_wrapper(cid)
        c["acceptance"].append("tools/wildfire/ghostwire_d2h.py on the sqlite export: GW has D2H copies of tokens x hidden x 4 bytes only for the (chunk, layer) groups with n_cpu > 0 "
                               "(count and bytes nonzero because n_cpu > 0, and fewer than the control's one copy per group); the control's count is one per group")
        c["inputs"].append("tools/wildfire/ghostwire_d2h.py")
    return c
def cells():
    out = []
    refs = {"UP": "srv-ref-UP", "UP0": "srv-ref-UP-spec0", "A": "srv-ref-A-mixed"}
    gate = GATE_ORDER + ["ple-reused-slot"]
    gate_desc = {c["id"]: c["desc"] for c in json.loads((ROOT / "results" / "wildfire" / "upstream" / "gate-cells.json").read_text())["cells"]}
    gate_desc["ple-reused-slot"] = "PR 1349 (5fddcd97): a conversation slot used by a solo decode, then reused by a batched prefill, gives the fresh-run output (PLE state not leaked)"
    for n in gate:
        cid = "reused-slot-ple-1349" if n == "ple-reused-slot" else n
        if n == "spec-rejection":
            out.append(serve_cell(cid, n, "UP", refs["UP0"], gate_desc[n] + " [natural rejection, reference = the same engine with --spec 0]", declared={"spec": 2},
                                  extra_accept=["PR 1337: the speculative run and the non-speculative reference share expert placement, cache residency, chunking and conversation restore"]))
            out.append(serve_cell("spec-rejection-forced", n, "UP", refs["UP0"], gate_desc[n] + " [forced rejection: the engine corrupts every 3rd draft, --spec-corrupt 3]",
                                  extra_server=["--spec-corrupt", "3"], extra_cli=["--expect-rejections"], declared={"spec": 2},
                                  extra_assert=["rejections-observed: draft log offered > accepted"]))
        elif n == "verify-rows-gt8":
            out.append(serve_cell(cid, n, "UP", refs["UP"], gate_desc[n], declared={"spec": 2, "max_verify_width": 4},
                                  extra_assert=["draft log shows width-4 windows"],
                                  extra_accept=["needs a cell where not all experts are resident (the device-planned MoE tail is off when every expert is resident): the mixed-residency "
                                                "variant of this cell is verify-rows-gt8-mixed"]))
            out.append(serve_cell("verify-rows-gt8-mixed", n, "UP", "srv-ref-UP-mixed", gate_desc[n] + " [--expert-cache 4096: the not-all-resident path, PR 1293 device-planned tail]",
                                  extra_server=["--expert-cache", "4096"], declared={"spec": 2, "max_verify_width": 4}, ctl=MIXED,
                                  extra_assert=["draft log shows width-4 windows"]))
        else:
            out.append(serve_cell(cid, n, "UP", refs["UP"], gate_desc[n]))
    out.append(serve_cell("ghostwire-mixed-residency", "ghostwire-mixed-residency", "GW", refs["A"],
                          "patch 0005 with CPU expert rows present: the GW candidate's server output equals the control's at the same --expert-cache 4096 placement",
                          spec=0, extra_server=["--expert-cache", "4096"], declared={"spec": 0}, ctl=MIXED,
                          extra_assert=["engine log 'on the CPU N' with N > 0 (cpu-expert-rows-present)"]))
    out.append(ref_cell("srv-ref-UP", [n for n in GATE_ORDER if n != "spec-rejection"] + ["ple-reused-slot"], "UP", 2, "same-engine fresh-server reference for the UP gate cells (spec 2, all experts resident)",
                        UNIQUE_REFERENCE_REQUESTS))
    out.append(ref_cell("srv-ref-UP-spec0", ["spec-rejection"], "UP", 0, "non-speculative greedy reference for spec-rejection (UP, --spec 0)", 4))
    out.append(ref_cell("srv-ref-UP-mixed", ["verify-rows-gt8"], "UP", 2, "reference for verify-rows-gt8-mixed (UP, --expert-cache 4096)", 12, extra_server=["--expert-cache", "4096"], ctl=MIXED))
    out.append(ref_cell("srv-ref-A-mixed", ["ghostwire-mixed-residency"], "A", 0, "control reference for ghostwire-mixed-residency (engine A, --spec 0, --expert-cache 4096)", 2,
                        extra_server=["--expert-cache", "4096"], ctl=MIXED))
    for chunk in (256, 1024):
        for key, eng in (("a", "A"), ("gw", "GW")):
            out.append(gen_cell(f"gw-mixed-{key}-c{chunk}", eng, chunk, f"8K coding, chunk {chunk}, mixed residency (--expert-cache 4096), engine {eng}: the 64 generated ids are recorded; "
                                "control and GW must be token-identical at the same chunk (patch 0005 changes no arithmetic)"))
    for cid, eng, chunk in (("gw-mixed-nsys-gw-c256", "GW", 256), ("gw-mixed-nsys-gw-c1024", "GW", 1024), ("gw-mixed-nsys-a-c256", "A", 256)):
        out.append(gen_cell(cid, eng, chunk, f"nsys trace of the 8K coding prefill at chunk {chunk}, mixed residency, engine {eng}: D2H bytes when n_cpu > 0", nsys=True))
    return out
def document():
    return {"schema": 1, "run": "never run by this tool; each cell is an independently authorized GPU experiment staged by FEAT-009. No GPU use on this host.",
            "harness": "tools/wildfire/server_regress.py (run | reference | list); stub-tested by tests/wildfire/test_server_regress.py (tests/wildfire/stub_server.py)",
            "ghostwire_residency_flag": "--expert-cache 4096 (source: prefill/cpu_experts.cpp cpu_select, cli/options.cpp, core/expert_tier.cpp; no --resident-cpu-experts needed: the profile enables host copies)",
            "cells": cells()}
def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    text = json.dumps(document(), indent=1) + "\n"
    if a.check:
        return 0 if OUT.exists() and OUT.read_text() == text else 1
    OUT.write_text(text)
    print(f"{len(document()['cells'])} cells -> {OUT}")
    return 0
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

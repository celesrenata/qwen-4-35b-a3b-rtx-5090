#!/usr/bin/env python3
"""OVERDRIVE Campaign Q (phase 2): the next GPU campaign, generated from the cells of FEAT-001..008 in the owner's priority order (AMENDMENT-01 section 9
and the progressive-qualification direction). Deterministic; CPU only; records no authorization and runs nothing.
Writes recipes/foxfire/wildfire/campaign-q/<id>.yaml, results/wildfire/campaign-q/frozen-plans.json, the identity-binding stage scripts
results/wildfire/campaign-q/stage/cq2-authorize.sh and cq2-window.sh, and docs/OVERDRIVE_CAMPAIGN_Q2_REQUEST.md. The plan schema is Campaign O's (gen_campaign_o,
whose helpers this imports unchanged); tools/wildfire/campaign.py, qwen4-window.sh and the committed campaign-o outputs are not touched.
Order: q-01 upstream correctness (FEAT-001), q-02 DFlash2 (003), q-03 long-context speculation (004), q-04 multi-sequence state and cache (002), q-05 upstream
CUDA 13.5 (005), q-05b prefill quality (005), q-06 allocation (007), q-07 Four Over Six (007), q-08a/b/c targeted ncu chain A, B, C (006), q-09 expert benchmark (008).
Budget (the controller's, unchanged): a plan is admitted only when its full worst case (steps + 60 s freeze + 30 s release + 60 s allowance + 30 s kill grace + 60 s GPU
release + monitoring) fits before the 210 s restoration reserve. The plans are filled IN ORDER into at most two windows of 2,700 s; the first plan that fits in neither
window and everything after it is a `reserve` plan: generated, hashed and rehearsed, but NOT requested (a later campaign window, its own freeze and authorization).
Cells are the committed cells verbatim (argv, env, worst-case limit) selected per plan from results/wildfire/overdrive2/*-cells.json, plus the q04-* server cells
derived with tools/wildfire/gen_server_cells.py for the scenarios this campaign can afford. Every step is wrapped by tools/wildfire/baseline_harness.py (FOXFIRE_MEASURE
line, GPU sampler; the harness only starts the command it is given). Teacher-forced cells are fed by tools/wildfire/serve_stdin.py (a controller step has no stdin).
Evidence classes stay as the cells declare them; no limit here is measured except where the cell says so."""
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
import cq_cell_fixes as fixes  # noqa: E402
import gen_campaign_r as gcr  # noqa: E402
import gen_campaign_specs as gcs  # noqa: E402
import gen_server_cells as gsc  # noqa: E402
import gen_specs as gs  # noqa: E402
import o2_cells  # noqa: E402
import partition as part  # noqa: E402
from server_regress.workload import hash_ids, spec_config_from_argv  # noqa: E402
CAMPAIGN_ID = "overdrive-q-v2"
OUT_DIR = ROOT / "recipes" / "foxfire" / "wildfire" / "campaign-q"
MANIFEST = ROOT / "results" / "wildfire" / "campaign-q" / "frozen-plans.json"
STAGE_DIR = ROOT / "results" / "wildfire" / "campaign-q" / "stage"
REQUEST_DOC = ROOT / "docs" / "OVERDRIVE_CAMPAIGN_Q2_REQUEST.md"
STAGED = ROOT / "results" / "wildfire" / "campaign-q" / "staged-identities-v2.json"   # written at staging (host freeze); absent before it
CAP_S = go.CAP_S
START_MARGIN_S = go.START_MARGIN_S
FREEZE_S, RELEASE_S = gcr.FREEZE_S, gcr.RELEASE_S
HARNESS = gcr.HARNESS
OVERDRIVE2 = "results/wildfire/overdrive2"
IDENT = json.loads((ROOT / OVERDRIVE2 / "identities.json").read_text())
PROBE_MAX_S = int(0.05 * CAP_S)          # a first profiler step is a fail-fast probe: at most 5% of the window (ncu_plans.py rule)
SUFFIX = {"A": "", "B": "_135", "GW": "_GW", "UP": "_UP", "UP135": "_UP135", "UPDIAG": "_UPDIAG", "NCUREPLAY": "_NCUREPLAY", "UPKVREPORT": "_UPKVREPORT", "UPF6": "_UPF6",
          "UPKV": "_UPKV", "E2E": "_E2E", "OCC": "_OCC"}
CLOSURE = {"A": "results/firstlight/closure-manifest.txt", "B": "results/wildfire/closure/cuda135-closure-manifest.txt", "GW": "results/wildfire/closure/ghostwire-closure-manifest.txt",
           "UP": "results/wildfire/closure/upstream-assimilation-closure-manifest.txt", "UP135": "results/wildfire/closure/upstream-cuda135-closure-manifest.txt",
           "UPDIAG": "results/wildfire/closure/upstream-diag-closure-manifest.txt", "NCUREPLAY": "results/wildfire/closure/ncu-replay-closure-manifest.txt",
           "UPKVREPORT": "results/wildfire/closure/upstream-kvreport-closure-manifest.txt", "UPF6": "results/wildfire/closure/upstream-f6-closure-manifest.txt",
           "UPKV": "results/wildfire/closure/upstream-kv-closure-manifest.txt", "E2E": "results/wildfire/closure/expert-e2e-closure-manifest.txt",
           "OCC": "results/wildfire/closure/upstream-occupancy-closure-manifest.txt"}
LABEL = {"A": "control, CUDA 13.3", "B": "CUDA 13.5 control build", "GW": "ghostwire candidate", "UP": "upstream assimilation (bd262913 + 0004), CUDA 13.3, primary candidate",
         "UP135": "UP built with CUDA 13.5", "UPDIAG": "UP + patch 0011 (opt-in fused-hc / mid-chain disable switch)", "NCUREPLAY": "UP source with the GPU parity programs (isolated ncu replay)",
         "UPKVREPORT": "UP + patch 0006 (KV component report, log only)", "UPF6": "UP + patch 0010 (Four Over Six KV writer, opt-in)", "UPKV": "UP + 0006 + 0010",
         "E2E": "UP source with the end-to-end expert benchmark program", "OCC": "UP + patch 0007 (routing occupancy log, opt-in)"}
PACK_DFLASH2_HOST = "/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt"
def engine_out(key: str) -> str:
    return IDENT["engines"][key]["store_path"]
def binvar(key: str) -> str:
    return "${FOXFIRE_ENGINE_BIN" + SUFFIX[key] + "}"
def engine_vars(key: str) -> list[str]:
    s = SUFFIX[key]
    return [f"FOXFIRE_ENGINE_BIN{s}", f"FOXFIRE_ENGINE_ROOT{s}", f"FOXFIRE_CLOSURE_MANIFEST{s}"]
def _extra_host_vars() -> dict[str, str]:
    v = dict(go.EXTRA_HOST_VARS)
    for k in SUFFIX:
        if k == "A" or k == "B":
            continue
        s, out = SUFFIX[k], engine_out(k)
        v.update({f"FOXFIRE_ENGINE_BIN{s}": out + "/bin/basalt", f"FOXFIRE_ENGINE_ROOT{s}": out, f"FOXFIRE_CLOSURE_MANIFEST{s}": f"{gcs.HOST_REPO}/{CLOSURE[k]}"})
    v["FOXFIRE_PACK_DFLASH2"] = PACK_DFLASH2_HOST
    v["FOXFIRE_E2E_BIN"] = engine_out("E2E") + "/bin/qwen4exp_expert_e2e_bench"
    return v
EXTRA_HOST_VARS_Q = _extra_host_vars()
HOST_VARS_Q = {**gcs.HOST_VARS, **EXTRA_HOST_VARS_Q}
# ---------------------------------------------------------------- cells
def _derived_server_cells() -> list[dict]:
    """The q04-* cells: gen_server_cells' own builders at a scenario subset this campaign can afford (reference + two run cells, same engine and flags)."""
    gate = {c["id"]: c["desc"] for c in json.loads((ROOT / "results/wildfire/upstream/gate-cells.json").read_text())["cells"]}
    gate["ple-reused-slot"] = "PR 1349 (5fddcd97): a conversation slot used by a solo decode, then reused by a batched prefill, gives the fresh-run output (PLE state not leaked)"
    ref = "q04-srv-ref-UP"
    out = [gsc.ref_cell(ref, ["six-sessions", "ple-reused-slot"], "UP", 2, "same-engine fresh-server reference for six-sessions and ple-reused-slot (UP, spec 2, all experts resident)", 9),
           gsc.serve_cell("q04-six-sessions", "six-sessions", "UP", ref, gate["six-sessions"]),
           gsc.serve_cell("q04-reused-slot-ple-1349", "ple-reused-slot", "UP", ref, gate["ple-reused-slot"])]
    for c in out:
        c["feat"] = "FEAT-009 (derived from FEAT-002 builders)"
    return out
def load_cells() -> dict[str, dict]:
    cells = {}
    for c in o2_cells.load_all() + _derived_server_cells():
        c = {k: v for k, v in c.items() if k != "_file"}
        cells[c["id"]] = c
    return cells
CELLS = load_cells()
# ---------------------------------------------------------------- plans (data)
PLAN_DEFS = [
    {"id": "q-01-upstream-correctness-v2", "feat": "FEAT-001", "priority": "core",
     "cells": ["gen-up-c256-s0", "gen-up-c256-s2", "tf-a-c256-t1", "tf-up-c256-t1", "tf-up-c256-t4", "tf-updiag-nohc-c256-t1", "tf-updiag-nomid-c256-t1",
               "tf-updiag-nohcmid-c256-t1", "gen-updiag-unset-c256-s2"],
     "desc": "Upstream (UP) correctness and the token-20 divergence: UP free-running ids with speculation off (the engine's own `--serve --spec 0` protocol through serve_stdin: generate mode refuses --spec < 2) and on (generate --spec 2) first (spec0 equal to spec2 removes speculation as the cause, "
             "both different from the control at index 20 means numerics), then teacher-forced scoring of the control's 128 ids through the verify path (control A as reference "
             "TSV, UP at window 1 and 4) and the two single-change switches of UPDIAG (fused hyper-connection read off, fused GDN mid chain off), each alone and then both off (only after the single-change cells), plus UPDIAG with the switch unset (dispatch must equal UP). Layer dump and the "
             "single-layer float64 oracle are not defined (FEAT-001).",
     "control": "control engine A teacher-forced ppl_t=1 (tf-a-c256-t1) is the reference of every teacher-forced cell and runs in the same window; the within-engine window-1/window-4 "
                "pair is the control of speculative errors; UPDIAG hc-off and mid-off are single-change controls against UP, never both at once.",
     "acceptance": ["every step exits 0 (serve_stdin steps fail on a cancelled request or an empty output); the first differing index of gen-up-c256-s0 (its ids.txt: the `T <id>` lines of the serve request) and gen-up-c256-s2 (generate output line) against the control ids of Campaign O (corr_ctrl_8K_c256) is computed from the two id lists (tools/wildfire/divergence.py for the generate side)",
                    "tf rows: tools/wildfire/agreement_parse.forced_score_compare against the tf-a TSV: max |dNLL| below 0.05 nats and zero top-1 flips is acceptable numerical variation; error growing with position or any row >= 1 nat is state corruption",
                    "window width 1 versus 4 inside UP agree within the noise bound (speculative verify width invariance)",
                    "UPDIAG hc-off and mid-off each give their own tf row set; the one that moves the rows toward the control is the cause, else neither is localized (reported, not assumed)"]},
    {"id": "q-02-dflash2-v2", "feat": "FEAT-003", "priority": "core",
     "cells": ["df2-tf-up-c256-t1", "df2-tf-up-c256-t8", "df2-r0d-s0-coding8K-up", "df2-r0d-mtp2-coding8K-up", "df2-r0d-d8-coding8K-up", "df2-r0d-d8w4-coding8K-up", "df2-r0-mtp2-coding8K-up"],
     "desc": "DFlash2 on the independently hashed R0D pack (R0 plus the dflash2 section, target-equivalence proven): teacher-forced rows through the DFlash2 verify width, then "
             "the 8K coding arms no speculation (server protocol `--serve --spec 0`, as generate mode refuses --spec < 2), upstream MTP (explicit --drafter mtp), DFlash2 depth 8 with BF16 projections and DFlash2 depth 8 with PR 1341 NVFP4 projections "
             "(identical target weights: the four arms load FOXFIRE_PACK_DFLASH2), and upstream MTP on the original R0 pack as the pack-neutrality control. Every arm declares its workload identity; committed tokens per round and complete round latency "
             "come from the draft log, not from acceptance alone.",
     "control": "df2-r0d-s0 (no speculation) and df2-r0d-mtp2 (upstream MTP) on the same pack and prompt are the controls of the DFlash2 arms; the BF16 DFlash2 arm is the control of the NVFP4-projection arm.",
     "acceptance": ["every step exits 0; the four performance arms report the same prompt ids SHA-256 and generated-token count (workload identity), otherwise invalid_workload",
                    "committed tokens per round, complete round latency, accepted tokens by source and verify width are computed from the draft log (spec_counters.py); 412 tok/s needs 2.07 committed per 5.02 ms round, 600 tok/s needs 3.01",
                    "load VRAM of the NVFP4-projection arm versus BF16 gives the actual saving (claimed 306 MiB net, weights-only 351.6 MiB derived)",
                    "teacher-forced t8 rows agree with t1 within the noise bound, else DFlash2 verification is not numerically equivalent"]},
    {"id": "q-03-longctx-speculation-8k-v2", "feat": "FEAT-004", "priority": "core",
     "cells": ["spec-srv-ref-8k-up", "spec-srv-long-8k-s0-up", "spec-srv-long-8k-d2-up", "spec-srv-long-8k-d4-up", "spec-srv-long-8k-d8-up"],
     "desc": "Server-mode speculation with a real 8K prompt (7,680 tokens, 256 new): a fresh-server --spec 0 reference, then --spec 0, depth 2, 4 and 8 with prompt lookup on. "
             "The O-02 server comparison used a 33-token prompt and 54 generated tokens; every cell here asserts prompt tokens within 3% of 7,680 and completion tokens >= 64, and an "
             "unmatched workload is invalid_workload. 32K and 128K cells (allocation fits) are not scheduled for budget.",
     "control": "spec-srv-ref-8k-up (UP, --spec 0, one fresh server per request) is the token-exact reference and spec-srv-long-8k-s0-up the same-flags no-speculation run; same engine, same placement, same chunking.",
     "acceptance": ["every step exits 0; each run cell is token-exact to the reference (text, completion count, finish reason) or the first difference is reported",
                    "committed tokens per GPU millisecond per depth from the draft log (spec_counters.py --done-log), not acceptance alone; serve and generate numbers are never mixed",
                    "load VRAM recorded against the allocation fit (8K fp16 fits with 8,948 MiB headroom, derived)"]},
    {"id": "q-04-multisequence-state-cache-v2", "feat": "FEAT-002", "priority": "core",
     "cells": ["q04-srv-ref-UP", "q04-six-sessions", "q04-reused-slot-ple-1349"],
     "desc": "Multi-sequence state and cache on UP: a fresh-server reference of six concurrent sessions and the PR 1349 reused-slot case (a solo decode, then a batched prefill into "
             "the same slot, PLE state compared with a fresh slot), then the two run cells. Cancel/slot reuse, long-then-short, cache reuse, EOS, rejection and >8-row cells are "
             "not scheduled for budget (the reference restarts the server for every request: 65 s each in the model).",
     "control": "q04-srv-ref-UP (same engine and flags, one fresh server per request, no conversation restore possible) is the reference of both run cells.",
     "acceptance": ["every step exits 0; every request of both run cells is token-exact to the reference; any difference is a state bug candidate (same-engine reference, so not numerics)",
                    "workload identity valid for every request (prompt tokens, requested/generated tokens, end reason, speculation configuration)",
                    "the cached-token count of every request is recorded from usage.prompt_tokens_details.cached_tokens"]},
    {"id": "q-05-upstream-cuda133-vs-135-v2", "feat": "FEAT-005", "priority": "reserve",
     "cells": ["c135-dec8K-A1", "c135-dec8K-B1", "c135-dec8K-B2", "c135-dec8K-A2", "c135-pf32K-A1", "c135-pf32K-B1", "c135-pf32K-B2", "c135-pf32K-A2"],
     "desc": "Upstream CUDA 13.3 (UP, control) versus CUDA 13.5 (UP135) ABBA with identical pack, prompt ids, flags and measurement boundaries: 8K decode at chunk 256 and 32K prefill at chunk 4096. "
             "Whether the original engine's 9% prefill gain transfers to upstream is the question; nothing else changes between the arms.",
     "control": "UP (CUDA 13.3) is the control: the A arms bracket the B arms in each workload.",
     "acceptance": ["every step exits 0; generated ids of A1, B1, B2, A2 identical per workload (ab_compare.py) or the difference is a finding",
                    "decode tok/s, prefill tok/s and time to first token per arm with ABBA means; 13.5 is retained only if performance and correctness both pass"]},
    {"id": "q-05b-prefill-quality-v2", "feat": "FEAT-005", "priority": "reserve",
     "cells": ["pq-q-c256-up", "pq-q-c4096-up", "pq-lat-c4096-up", "pq-alloc-auto-up"],
     "desc": "Prefill chunk qualification by task quality (structured output, tool-call validity, coding by execution, retrieval at 8K/32K) at chunk 256 and 4096, concurrent-decode latency at 4096 "
             "and the automatic chunk allocation. Token identity is a diagnostic only and is not scheduled.",
     "control": "chunk 256 (the current default) is the control of chunk 4096; both run on UP with identical server flags except --prefill.",
     "acceptance": ["every step exits 0; task graders (tools/wildfire/task_eval.py) report per-task pass/fail; no pass is inferred from token identity",
                    "P50/P95/P99 decode latency of a concurrent stream during a long prefill at chunk 4096 versus the chunk-256 control"]},
    {"id": "q-06-kv-allocation-components-v2", "feat": "FEAT-007", "priority": "reserve",
     "cells": ["kvr-alloc-8K-upkvreport", "kvr-alloc-32K-upkvreport", "kvr-alloc-64K-upkvreport", "kvr-alloc-32K-fp16-upkvreport", "kvr-base-8K-up"],
     "desc": "Allocation component report (UPKVREPORT, patch 0006: log-only `basalt kv: components` lines) at 8K, 32K and 64K NVFP4 and 32K fp16, with UP at 8K as the control (identical load). "
             "The FP8 indexer cells are not scheduled: patch 0009 was not reached (blocked cells in kv-cells.json).",
     "control": "kvr-base-8K-up (UP, no patch 0006) must load with the same allocation as kvr-alloc-8K-upkvreport: the report patch changes only log lines.",
     "acceptance": ["every step exits 0; alloc_breakdown.py reproduces 73,575,424 + 7,310 x positions (main) from the component lines and attributes 5,760 / 1,280 / 270 bytes per position",
                    "no FP8 indexer claim: storage precision is unchanged in these cells"]},
    {"id": "q-07-four-over-six-numerical-v2", "feat": "FEAT-007", "priority": "reserve",
     "cells": ["kvf6-ids-up", "kvf6-ids-upf6-unset", "kvf6-ids-upf6-off", "kvf6-ids-upf6-k", "kvf6-ids-upf6-v", "kvf6-ids-upf6-kv", "kvf6-rb-on-upf6-kv", "kvf6-rb-forced-3-upf6-kv"],
     "desc": "Four Over Six NVFP4 KV writer on the upstream layout (UPF6, patch 0010, BASALT_QWEN4_KV_F6=off|k|v|kv): UP versus UPF6 with the flag unset (default-path equivalence), off, K only, V only "
             "and K+V generated ids, then the speculative rollback check with the writer on. Independent K-only, V-only and combined variants.",
     "control": "UP (unmodified) and UPF6 with the flag unset are the controls: unset must reproduce UP's ids exactly.",
     "acceptance": ["every step exits 0; kvf6-ids-upf6-unset and -off equal kvf6-ids-up token for token, else the default path changed",
                    "k, v, kv ids are compared with the control and the first differing index reported; no quality claim from token identity",
                    "rollback steps: rollback_check.py reports state after rollback equal to state before the rejected window"]},
    {"id": "q-08a-ncu-graph-probe-v2", "feat": "FEAT-006", "priority": "reserve",
     "cells": ["o2-ncu-graph-probe"],
     "desc": "Nsight Compute chain A: one graph-granularity profile of the decode window on UP (fail-fast probe, 50 s limit derived from measured startup). Pass means B only localizes kernels inside the graph.",
     "control": "the same engine and prompt unprofiled (the first-token ids of q-01's UP cell) is the control of the ids check.",
     "acceptance": ["exit 0 within the limit and a report with at least one graph workload carrying gpu__time_duration.sum, or a recorded failure",
                    "ncu durations are instrumented, never production timings"]},
    {"id": "q-08b-ncu-eager-probe-v2", "feat": "FEAT-006", "priority": "reserve",
     "cells": ["o2-ncu-eager-count", "o2-ncu-eager-probe"],
     "desc": "Nsight Compute chain B: an nsys launch count of the eager (--no-capture --no-pool) decode, then an NVTX-selected ncu probe of three decode_window launches. A different model "
             "from the production graph (a GPU-only floor); hc_fused and k_mid are not reachable here (graph-capture paths only).",
     "control": "the nsys count of the same eager run supplies the launch-skip/NVTX selector; chain A's result decides whether this plan is needed.",
     "acceptance": ["the count step exits 0 and its sqlite shows the NVTX range or a counted launch-skip is substituted at staging",
                    "the probe exits 0 within 60 s with three profiled launches, or the failure is recorded"]},
    {"id": "q-08c-ncu-kernel-replay-v2", "feat": "FEAT-006", "priority": "reserve",
     "cells": ["o2-ncu-replay-hc_fused", "o2-ncu-replay-k_mid", "o2-ncu-replay-native_grouped", "o2-ncu-replay-dense_tc"],
     "desc": "Nsight Compute chain C (the expansion and preferred final method): isolated real-shape replay of the UP parity programs (NCUREPLAY, synthetic real-shape inputs, not the pack's weights) "
             "for hc_fused, mid chain, native grouped experts and dense_tc. Each program is launched for three profiled kernels and ends.",
     "control": "each replay program's --check-only result (bitwise parity with its reference) must pass in the same run: a profile of a program that fails its parity check is discarded.",
     "acceptance": ["every step exits 0 within 60 s with a report of three profiled launches; the first step is the fail-fast probe of the chain",
                    "memory-bound or compute-bound classification from the requested metrics per kernel; ncu durations are instrumented, never production timings"]},
    {"id": "q-09-expert-e2e-benchmark-v2", "feat": "FEAT-008", "priority": "reserve",
     "cells": ["o2-expert-e2e"],
     "desc": "End-to-end expert benchmark (Option A, four arms) on one layer of the pack, 21 routing cases (M 1..64 x uniform, zipf, profile order), graph timing, outputs compared with a float64 "
             "reference on the CPU. The pack is read-only (sha 6dd4272a before and after). Arm 4 (tensor-core small-M kernels) is unvalidated on a GPU: numerics may fail on first run.",
     "control": "arm 1 (the engine's native grouped path at plain buffers) is the control of arms 2 to 4; every arm is compared with the float64 reference.",
     "acceptance": ["exit 0 and expert_e2e.json written with per-arm per-case timings and per-arm x files; `python -m expert_e2e report` computes error versus float64 and the crossover table",
                    "the routing sources uniform, zipf and profile_rank are ASSUMED distributions (the profile file holds no frequencies); no conclusion on real occupancy"]},
]
# ---------------------------------------------------------------- repairs of the scheduled cells (cq-w1-r1 defects)
def repair_scheduled_cells() -> list[dict]:
    """A scheduled generate cell the engine refuses (--spec < 2) is repaired by its recorded decision (cq_cell_fixes.DECISIONS); the records go into the manifest."""
    done = []
    for cid in dict.fromkeys(c for d in PLAN_DEFS for c in d["cells"]):
        cell = CELLS[cid]
        fixed, rec = fixes.fix_cell(cell, set(cc.load_table(cell["engine_key"])["engine_flags"]), hash_ids, spec_config_from_argv)
        if rec:
            CELLS[cid] = fixed
            done.append(rec)
    return done
GENERATOR_DECISIONS = repair_scheduled_cells()
ERRORS = o2_cells.validate_all(list(CELLS.values()), set(IDENT["engines"]))
assert not ERRORS, ERRORS
# ---------------------------------------------------------------- steps
def sub(a: str, cid: str) -> str:
    return a.replace("${RUN}", f"{gs.RUN}/{cid}").replace("${CELL}", cid)
def workload_of(cell: dict) -> dict:
    """Workload identity of a cell (declared, never measured here): the cell's own `workload`, else derived from its argv and input files."""
    if cell.get("workload"):
        return dict(cell["workload"])
    a = cell["argv"]
    w: dict = {}
    if "--tokens-file" in a:
        ids = [int(x) for x in (ROOT / a[a.index("--tokens-file") + 1]).read_text().replace(",", " ").split()]
        w = {"prompt_ids_sha256": hash_ids(ids), "prompt_tokens": len(ids)}
        if "--max-new" in a:
            w["max_tokens"] = int(a[a.index("--max-new") + 1])
        w.update({k: v for k, v in spec_config_from_argv(a).items() if v is not None})
    elif cell.get("stdin") and cell.get("teacher_forced_input"):
        t = cell["teacher_forced_input"]
        m = re.search(r"score=(\d+).*?ppl_t=(\d+)", cell["stdin"])
        w = {"forced_ids_file": t["file"], "forced_ids_sha256": t["sha256"], "score_from": t["score_from"], "rows": t["rows"], "ppl_t": int(m.group(2)) if m else None}
    elif "--declare-json" in a:
        w = dict(json.loads(a[a.index("--declare-json") + 1]))
        w["scenarios"] = a[a.index("--scenarios") + 1].split(",")
    elif "tools/wildfire/task_eval.py" in a:
        w = {"harness": "tools/wildfire/task_eval.py", "chunk": cell.get("chunk"), "tasks": cell.get("tasks"),
             "concurrent_decode": int(a[a.index("--concurrent-decode") + 1]) if "--concurrent-decode" in a else None, "max_running": int(a[a.index("--max-running") + 1]) if "--max-running" in a else None}
    elif cell["mode"] == "ncu":
        w = {"launch_count": int(a[a.index("--launch-count") + 1]) if "--launch-count" in a else None, "metrics": a[a.index("--metrics") + 1].split(",")[0] if "--metrics" in a else None}
    elif cell["mode"] == "bench":
        w = {"routing_file": "results/wildfire/overdrive2/expert-routing.txt", "layer": 20}
    return {k: v for k, v in w.items() if v is not None}
def cell_command(cell: dict, run: str) -> tuple[list[str], dict]:
    cid, key = cell["id"], cell["engine_key"]
    argv = [sub(a, cid) for a in cell["argv"]]
    env = dict(gs.SERVE_ENV if cell["mode"] == "serve" else gs.ENV)
    env.update(cell.get("env") or {})
    if cell["mode"] == "serve" and argv[0] == "--serve":
        feed = cell.get("stdin_feed")
        if feed is None:                                                       # a teacher-forced cell: the GEN line is its declared stdin
            m = re.match(r"^(GEN 1 [^<]*?)\s*<", cell["stdin"])
            feed = {"gen": m.group(1), "ids_file": cell["teacher_forced_input"]["file"]}
        guard = ["--require-done"]                                             # an empty output must not exit 0 (cq-w1-r1: 0-byte rows, exit 0)
        if "--ppl-out" in argv:
            guard += ["--require-file", argv[argv.index("--ppl-out") + 1]]
        if feed.get("require_ids"):
            guard += ["--require-ids", str(feed["require_ids"])]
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
    for d in [o.rsplit("/", 1)[0] for o in declared] + ([cmd[cmd.index("-o") + 1].rsplit("/", 1)[0]] if "-o" in cmd else []):
        if d not in dirs:
            dirs.append(d)                                                    # a profiler writes its report where -o says; the harness creates the directory first
    h = ["${FOXFIRE_PY}", HARNESS, "run", "--step", cid, "--smi-interval", "0.5"]
    for d in dirs:
        h += ["--mkdir", d]
    h += ["--stdout-file", f"{plan_run}/{cid}.stdout", "--stderr-file", f"{plan_run}/{cid}.stderr"]
    if cell["mode"] == "generate" and "--tokens-file" in cell["argv"] and binvar(cell["engine_key"]) in cmd and "--no-pool" not in cmd:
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
    return sorted(keys, key=lambda k: (k != "A", keys.index(k)))          # the control's version step first
def build_spec(defn: dict) -> dict:
    pid = defn["id"]
    cells = [CELLS[c] for c in defn["cells"]]
    engines = plan_engines(defn)
    steps = [version_step(k) for k in engines] + [cell_step(pid, c) for c in cells]
    text = json.dumps([[s["argv"], s["env"]] for s in steps])
    used = set(re.findall(r"\$\{(FOXFIRE_[A-Z0-9_]+)\}", text))
    extra_vars = []
    for k in engines:
        if k != "A":
            extra_vars += engine_vars(k)
    for v in sorted(used):
        if v not in gs.VARIABLES and v not in extra_vars:
            extra_vars.append(v)
    serve = bool({"FOXFIRE_SERVE_PY", "FOXFIRE_REPO_ROOT"} & used)
    inputs: list = []
    paths = []
    for c in cells:
        for p in c["inputs"]:
            p = p if "/" in p else f"{OVERDRIVE2}/{p}"
            if p not in paths:
                paths.append(p)
    code = [HARNESS, "tools/wildfire/spec_counters.py", "tools/wildfire/serve_stdin.py", "tools/wildfire/agreement_parse.py", "tools/wildfire/divergence.py", "tools/quantize/kv_alloc.py"]
    ins = [{"kind": "file", "path": p} for p in paths + code if p not in inputs]
    for c in cells:
        if "--tokens-file" in c["argv"]:
            p = c["argv"][c["argv"].index("--tokens-file") + 1]
            if {"kind": "file", "path": p} not in ins:
                ins.append({"kind": "file", "path": p})
    for k in engines:
        if k != "A":
            ins += [{"kind": "tree", "path": "${FOXFIRE_ENGINE_ROOT" + SUFFIX[k] + "}"}, {"kind": "file", "path": "${FOXFIRE_CLOSURE_MANIFEST" + SUFFIX[k] + "}"}]
    if "FOXFIRE_PACK_DFLASH2" in used:
        ins.append({"kind": "file", "path": "${FOXFIRE_PACK_DFLASH2}"})
    if "FOXFIRE_E2E_BIN" in used:
        ins.append({"kind": "file", "path": "${FOXFIRE_E2E_BIN}"})
    for v, tree in (("FOXFIRE_NSYS_BIN", "${FOXFIRE_NSYS_ROOT}"), ("FOXFIRE_NCU_BIN", "${FOXFIRE_NCU_ROOT}")):
        if v in used:
            ins.append({"kind": "tree", "path": tree})
            extra_vars += [x for x in (v, tree[2:-1]) if x not in extra_vars]
    if serve:
        ins.append({"kind": "tree", "path": "${FOXFIRE_SERVE_PY}"})
    hours = round(sum(s["timeout_s"] for s in steps) / 3600, 2)
    s = gs.base(pid, defn["desc"], hours, steps, ins, defn["acceptance"], serve=False)
    s["variables"] = list(s["variables"]) + [v for v in extra_vars if v not in s["variables"]]
    s["authorization_step"] = f"gpu:{pid}"
    return gcs.finalize(s)
def strip_private(s: dict) -> tuple[dict, list[float], list[dict]]:
    exp, meta = [], []
    for c in s["commands"]:
        exp.append(c.pop("_expected_s"))
        cid = c.pop("_cell", None)
        eng = c.pop("_engine", None)
        meta.append({"step": c["id"], "cell": cid, "engine": eng or (CELLS[cid]["engine_key"] if cid else None)})
    return s, exp, meta
def profiler_kind(argv: list[str]) -> str | None:
    if "${FOXFIRE_NCU_BIN}" in argv:
        return "ncu"
    if "${FOXFIRE_NSYS_BIN}" in argv:
        return "nsys"
    return None
def cell_record(step: dict, cell: dict | None, meta: dict) -> dict:
    if cell is None:
        return {"step": step["id"], "kind": "version", "engine": meta["engine"], "workload": {}, "assertions": ["exit 0, prints the engine version line"], "timeout_s": step["timeout_s"]}
    r = {"step": step["id"], "cell": cell["id"], "feat": cell["feat"], "kind": cell.get("kind", cell["mode"]), "engine": cell["engine_key"], "mode": cell["mode"],
         "evidence_class": cell["evidence_class"], "workload": workload_of(cell), "assertions": cell["assertions"], "acceptance": cell.get("acceptance", []),
         "est_s": cell["est_s"], "worst_s": cell["worst_s"], "timeout_s": step["timeout_s"], "comparison": bool(cell.get("comparison"))}
    if cell.get("controls"):
        r["controls"] = cell["controls"]
    if cell.get("reference_cell"):
        r["reference_cell"] = cell["reference_cell"]
    pk = profiler_kind(step["argv"])
    if pk:
        a = step["argv"]
        r["profiler"] = {"tool": pk, "launch_count": int(a[a.index("--launch-count") + 1]) if "--launch-count" in a else None,
                         "duration_s": int(next(x for x in a if x.startswith("--duration=")).split("=")[1]) if any(x.startswith("--duration=") for x in a) else None,
                         "fail_fast_probe": step["timeout_s"] <= PROBE_MAX_S}
    return r
# ---------------------------------------------------------------- manifest
def run_root(window: int) -> str:
    return f"{gcs.HOST_RUNS}/cq2-w{window}-r1"
def precompute(spec_: dict, rr: str) -> str:
    saved = dict(gcs.HOST_VARS)
    gcs.HOST_VARS.update(EXTRA_HOST_VARS_Q)
    try:
        return gcs.precompute(spec_, "control", rr)
    finally:
        gcs.HOST_VARS.clear()
        gcs.HOST_VARS.update(saved)
def built_plans() -> list[dict]:
    """Every plan once, with a provisional run root; the window assignment (and so the run root and the hash) is done in make()."""
    out = []
    for defn in PLAN_DEFS:
        s = build_spec(defn)
        s, exp, meta = strip_private(s)
        out.append({"defn": defn, "spec": s, "expected": exp, "meta": meta})
    return out
def admission_of(spec_: dict) -> tuple[int, float, list[int]]:
    ports = gcs.ports_of(spec_)
    est = part.plan_estimate_s([c["timeout_s"] for c in spec_["commands"]], FREEZE_S, RELEASE_S)
    return est, go.admission_total_s(est, ports), ports
def assign_windows(plans: list[dict]) -> None:
    """Strict in-order fill of two windows by the controller's full-budget admission; the first plan that fits nowhere and all after it are reserve."""
    b = part.Budgets()
    reserve_s = b.restore_s + b.kill_grace_s + START_MARGIN_S
    used = {1: 0.0, 2: 0.0}
    window, closed = 1, False
    for p in plans:
        est, adm, ports = admission_of(p["spec"])
        p.update(estimate_s=est, admission_total_s=adm, ports=ports)
        p["window"] = None
        while not closed and window <= 2:
            if used[window] + adm + reserve_s <= CAP_S:
                used[window] += adm
                p["window"] = window
                break
            window += 1
        if p["window"] is None:
            closed = True
def make(out_dir: pathlib.Path = OUT_DIR) -> dict:
    plans = built_plans()
    conformance = cc.gate({p["spec"]["id"]: p["spec"] for p in plans}, {v: k for k, v in SUFFIX.items()}, IDENT)   # raises before anything is written: no freeze on an unknown flag
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.yaml"):
        old.unlink()
    assign_windows(plans)
    records = []
    for order, p in enumerate(plans, 1):
        defn, s = p["defn"], p["spec"]
        w = p["window"]
        rr = run_root(w or 3)
        path = out_dir / f"{s['id']}.yaml"
        path.write_text(f"# OVERDRIVE Campaign Q plan {s['id']} ({'window ' + str(w) if w else 'RESERVE: not requested in this campaign'}). Prepared only: needs its own scoped authorization for its exact host plan hash.\n"
                        "# Generated by tools/wildfire/gen_campaign_q.py. Do not edit.\n" + yaml.safe_dump(s, sort_keys=False, width=200))
        reloaded = yaml.safe_load(path.read_text())
        cells_meta = [cell_record(c, CELLS.get(m["cell"]) if m["cell"] else None, m) for c, m in zip(s["commands"], p["meta"])]
        engines = sorted({m["engine"] for m in p["meta"] if m["engine"]} - {"A"})
        records.append({"order": order, "priority": defn["priority"], "requested": bool(w), "experiment_id": s["id"], "feat": defn["feat"], "authorization_step": s["authorization_step"],
                        "engine_role": "control", "spec_path": f"recipes/foxfire/wildfire/campaign-q/{s['id']}.yaml", "spec_sha256": cp.spec_canonical_sha256(reloaded),
                        "plan_sha256_precomputed": precompute(reloaded, rr), "plan_sha256": None, "window": w, "run_root": rr, "run_dir": f"{rr}/executor-{s['id']}",
                        "estimate_s": p["estimate_s"], "admission_total_s": p["admission_total_s"], "expected_s": round(sum(p["expected"]) + gcr.MEASURED["freeze_s_approx"] + 5, 1),
                        "steps": [c["id"] for c in s["commands"]], "step_timeouts_s": {c["id"]: c["timeout_s"] for c in s["commands"]}, "cells": cells_meta,
                        "control": defn["control"], "acceptance": defn["acceptance"], "memory": dict(gcs.MEMORY), "ports": p["ports"], "required_evidence": cp.required_evidence(reloaded),
                        "pack_variables": sorted({v for v in ("FOXFIRE_PACK", "FOXFIRE_PACK_DFLASH2") if v in s["variables"]}),
                        "staging_prerequisites": [f"stage the {LABEL[k]} engine ({k}): nix copy to esnixi, compare NAR hashes with {CLOSURE[k]}, write FOXFIRE_*{SUFFIX[k]} into campaign.env" for k in engines],
                        "split_from": None, "engine": {"role": "control", **{k: gcs.ENGINES["control"][k] for k in ("flake_output", "out", "built")}}, "also_uses_engines": engines})
    b = part.Budgets()
    windows = []
    for wi in (1, 2):
        ps = [r for r in records if r["window"] == wi]
        adm = sum(r["admission_total_s"] for r in ps) + b.restore_s + b.kill_grace_s + START_MARGIN_S
        windows.append({"index": wi, "plans": [r["experiment_id"] for r in ps], "plan_s": sum(r["estimate_s"] for r in ps), "overhead_s": b.overhead_s, "total_s": CAP_S, "cap_s": CAP_S,
                        "exceeds_cap": False, "required_cap_s": None, "exceeds_max_window": False, "max_outage_s": CAP_S, "run_root": run_root(wi),
                        "semantics": "total_s is the absolute outage cap; plans whose full admission budget no longer fits are not started (deferred, authorization unconsumed)",
                        "core_plans": [r["experiment_id"] for r in ps if r["priority"] == "core"], "core_worst_case_admission_s": round(adm, 1), "core_slack_s": round(CAP_S - adm, 1),
                        "expected_s": round(sum(r["expected_s"] for r in ps) + 15, 1)})
    requested = [r for r in records if r["requested"]]
    reserve = [r for r in records if not r["requested"]]
    used_engines = sorted({e for r in requested for e in r["also_uses_engines"]} | {"A"})
    identity = {"pack_sha256": IDENT["pack"]["r0"]["sha256"], "pack_bytes": IDENT["pack"]["r0"]["bytes"], "pack_dflash2_sha256": IDENT["pack"]["r0_dflash2"]["sha256"],
                "pack_dflash2_bytes": IDENT["pack"]["r0_dflash2"]["bytes"], "pack_dflash2_host_path": PACK_DFLASH2_HOST,
                "engines": {k: {"variable_suffix": SUFFIX[k], "out": engine_out(k), "bin_sha256": IDENT["engines"][k]["bin_sha256"], "what": LABEL[k],
                                "closure_manifest": CLOSURE[k], "requested": k in used_engines, "nar_hash": IDENT["engines"][k].get("nar_hash") or "filled at staging (nix path-info on esnixi vs the closure manifest)"}
                            for k in sorted(SUFFIX) if k in IDENT["engines"] and k not in ("B", "GW", "UPCPU")}}
    return {"schema": 1, "campaign_id": CAMPAIGN_ID, "base_commit": "427b198", "precomputed": True, "host_frozen": False, "host": gcr.HOST, "measured_basis": gcr.MEASURED,
            "cli_conformance": {"gate": "tools/wildfire/cli_conformance.py: every engine and server argv of every plan validated against the option tables of results/wildfire/cli-options "
                                        "(engine binary strings + the revision's C++ parser + the server's argparse; CPU only, no binary executed); the freeze fails on any unknown or invalid flag", **conformance},
            "generator_decisions": GENERATOR_DECISIONS,
            "cap": {"default_s": CAP_S, "used_s": CAP_S, "owner_may_change": True, "basis": "Campaign O maximum outage 2,700 s, two windows"},
            "budgets": {"stop_s": b.stop_s, "gpu_free_s": b.gpu_free_s, "kill_grace_s": b.kill_grace_s, "restore_s": b.restore_s, "overhead_s": b.overhead_s, "freeze_s": FREEZE_S,
                        "plan_release_s": RELEASE_S, "max_window_s": part.MAX_WINDOW_S, "exec_allowance_s": cp.EXEC_ALLOWANCE_S,
                        "estimate": "step timeout = the cell's worst_s (FEAT-001..008 cell models: load 45 s + prompt/1000 tok/s + new/50 tok/s, nsys 3x + 30 s, ncu derived from measured startup, "
                                    "server reference 65 s per request); plan = steps + freeze + release; est_s = half of worst_s is an ASSUMPTION until a window measures it",
                        "expected": "sum of the cells' est_s + 27 s freeze + 5 s release per plan"},
            "identity": identity, "precomputed_assumptions": gcs.PRECOMPUTED_ASSUMPTIONS[:1] + ["closure manifests of the new engines are committed (nix path-info on gremlin-1); their NAR hashes on esnixi are compared at staging",
                                                                                              f"{PACK_DFLASH2_HOST} is where staging places the R0D pack (copied from the Mac, hash-verified on esnixi)"],
            "host_python": gcs.HOST_PYTHON, "host_vars": {k: v for k, v in sorted(HOST_VARS_Q.items())}, "plans": requested, "reserve_plans": reserve, "windows": windows, "templates": [],
            "omitted": OMITTED, "preserved_matrices": preserved(), "window_order_rule": "plans are filled in the owner's priority order; window 1 holds the first plans that fit, window 2 the next; "
            "the first plan that fits neither window and every later plan are `reserve_plans` (not requested)",
            "conditional": {"q-08a/b/c": "chain A -> B -> C (docs/NCU_REDESIGN.md decision rule); each is its own plan, a failed plan does not stop the next; every plan opens with a fail-fast probe step bounded at 5% of the window",
                            "q-01": "gen-up-c256-s0 first: s0 equal to s2 removes speculation as the cause of the token-20 divergence"}}
def preserved() -> dict:
    out = {}
    scheduled = {c for d in PLAN_DEFS for c in d["cells"]}
    for path in sorted((ROOT / OVERDRIVE2).glob("*-cells.json")):
        ids = [c["id"] for c in json.loads(path.read_text())["cells"]]
        out[path.name] = {"cells": len(ids), "scheduled": sorted(i for i in ids if i in scheduled), "preserved_not_scheduled": len([i for i in ids if i not in scheduled])}
    return out
OMITTED = [
    {"id": "q-01/full-matrix", "reason": "the 38 correctness cells are preserved; scheduled are the 7 that decide the token-20 question first (UP s0/s2, control and UP teacher-forced, UPDIAG hc-off and mid-off alone); chunk 1024, "
                                         "prefill-state (pf-*), both-off and unset cells wait for the answer"},
    {"id": "q-01/layer-dump", "reason": "layer dump and the single-layer float64 oracle are not defined (FEAT-001: needs device-to-host copies inside captured verify graphs)"},
    {"id": "q-02/other-arms", "reason": "the other 79 DFlash2 cells (depths 6/4/2, no-lookup, 32K, 128K NVFP4 KV, other workloads, allocation, server cells, PR 1303 community benchmark at 2,400 s each) do not fit two windows; preserved"},
    {"id": "q-03/32K-128K", "reason": "32K and 128K server cells fit the allocation model but their references alone are 390 s and 480 s worst case; preserved in spec-cells.json"},
    {"id": "q-04/other-scenarios", "reason": "seq-long-then-short, seq-short-then-long, cancel-slot-reuse, cache-reuse, eos, long-retrieval, verify-rows-gt8 (and -mixed) are preserved: the same-engine reference restarts the server per request"},
    {"id": "q-06/fp8-indexer", "reason": "patch 0009 (FP8 indexer) was not reached in FEAT-007; its cells are blocked in kv-cells.json; q-06 carries the allocation component report only"},
    {"id": "all/reserve", "reason": "plans after q-04 are generated and hashed but not requested: the two windows are full at their worst case"},
    {"id": "all/ghostwire-mixed-residency", "reason": "gw-mixed-* and ghostwire-mixed-residency cells (patch 0005 at --expert-cache 4096) are preserved; GHOSTWIRE is not a primary target (amendment 01 section 8)"},
]
# ---------------------------------------------------------------- stage scripts
SMI, SMI_SHA = go.SMI, go.SMI_SHA
def _engine_lines(keys: list[str]) -> str:
    out = []
    for k in keys:
        e = IDENT["engines"][k]
        out.append(f"ENG_{k}={e['store_path']}; ENG_{k}_SHA={e['bin_sha256']}        # {LABEL[k]}")
    return "\n".join(out)
def stage_scripts(m: dict) -> dict[str, str]:
    keys = [k for k, v in m["identity"]["engines"].items() if v["requested"]]
    short = "/".join(IDENT["engines"][k]["bin_sha256"][:8] for k in keys)
    common = f"""MANIFEST_SHA=@HOST_MANIFEST_SHA@
ARCHIVE_SHA=@ARCHIVE_SHA@
TREE_SHA=@TREE_SHA@
CONTROLLER_SHA={go.sha("tools/wildfire/campaign.py")}
WRAPPER_SHA={go.sha("tools/deploy/qwen4-campaign.sh")}
SMI={SMI}
SMI_SHA={SMI_SHA}
PACK_R0=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt; PACK_R0_SHA_PREFIX={IDENT['pack']['r0']['sha256'][:8]}; PACK_R0_BYTES={IDENT['pack']['r0']['bytes']}
PACK_R0D={PACK_DFLASH2_HOST}; PACK_R0D_SHA_PREFIX={IDENT['pack']['r0_dflash2']['sha256'][:8]}; PACK_R0D_BYTES={IDENT['pack']['r0_dflash2']['bytes']}
{_engine_lines(keys)}
fail() {{ echo "cq2: $*; $ON_FAIL"; exit 1; }}
h() {{ sha256sum "$1" | cut -c1-64; }}
case "$MANIFEST_SHA$ARCHIVE_SHA$TREE_SHA" in *@*) fail "stage script identities are not bound (replace the three @...@ placeholders after the host freeze; docs/OVERDRIVE_CAMPAIGN_Q2_REQUEST.md)";; esac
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
    auth = ("#!/usr/bin/env bash\n# OVERDRIVE Campaign Q: records one single-use authorization per requested frozen plan (windows 1 and 2), each scoped to (gpu:<id>, <id>, host plan_sha256)\n"
            "# from the host manifest. Refuses unless the manifest, repository archive and tree, controller, wrapper, the requested engine binaries, both packs' sizes and nvidia-smi are the\n"
            "# identities below (the three @...@ values are bound after the host freeze). Touches nothing but the ledger. Reserve plans are not in the host manifest and are never recorded.\n"
            "set -euo pipefail\nname=${1:?usage: cq2-authorize.sh \"<owner name>\" \"<note>\"}; note=${2:?note}\nON_FAIL=\"nothing recorded\"\n"
            "M=/var/lib/foxfire/stage/cq2-host-frozen-plans.json\nR=/var/lib/foxfire/repo\n" + common +
            "cd $R\nexec runuser -u vllm -- env -i PATH=/run/current-system/sw/bin PYTHONDONTWRITEBYTECODE=1 " + gcs.HOST_VARS["FOXFIRE_PY"] + " -c '\n"
            "import json, sys; sys.path.insert(0, \"tools\"); import foxfire_env; from foxfire_quantize import ledger\nm = json.load(open(sys.argv[3]))\n"
            "for p in m[\"plans\"]:\n    e = ledger.record_authorization(p[\"authorization_step\"], sys.argv[1], note=sys.argv[2], experiment_id=p[\"experiment_id\"], plan_sha256=p[\"plan_sha256\"])\n"
            "    print(\"recorded\", e[\"auth_id\"], p[\"experiment_id\"], e[\"plan_sha256\"])' \"$name\" \"$note; $ID\" \"$M\"\n")
    win = ("#!/usr/bin/env bash\n# OVERDRIVE Campaign Q: ONE maintenance window per run, `cq2-window.sh 1` or `cq2-window.sh 2`, each with the absolute deadline T0 + 2,700 s. Stops inkling2-rtx once,\n"
           "# runs that window's frozen plans in manifest order through the controller (full-budget admission, 210 s restoration reserve), restores and verifies production on any end.\n"
           "# Refuses before anything is stopped unless every identity below matches. No plan of windows 1 and 2 profiles with Nsight Compute, so the unit keeps its normal user\n"
           "# (no root unit here); the reserve ncu plans are a separate request. tools/deploy/qwen4-window.sh is not edited.\n"
           "set -euo pipefail\nON_FAIL=\"nothing was changed\"\nW=${1:?usage: cq2-window.sh 1|2}\ncase \"$W\" in 1|2) ;; *) echo \"cq2: window must be 1 or 2\"; exit 1;; esac\n"
           "M=/var/lib/foxfire/stage/cq2-host-frozen-plans.json\nR=/var/lib/foxfire/repo\n" + common +
           f"for v in {need}; do grep -q \"^$v=\" /var/lib/foxfire/stage/campaign.env || fail \"campaign.env lacks $v\"; done\n"
           "export WINDOW_SH=/nix/store/wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window/bin/qwen4-window\n"
           "export CAMPAIGN_ENV_FILE=/var/lib/foxfire/stage/campaign.env REPO_ROOT=$R\n"
           "export FOXFIRE_PY=" + gcs.HOST_VARS["FOXFIRE_PY"] + " PYTHONDONTWRITEBYTECODE=1\n"
           "export FL_SANDBOX=1\ncd $R\nexec bash tools/deploy/qwen4-campaign.sh run \"$M\" \"$W\" " + str(CAP_S) + "\n")
    return {"cq2-authorize.sh": auth, "cq2-window.sh": win}
# ---------------------------------------------------------------- owner request
def fmt_s(x) -> str:
    return f"{round(x):,} s"
def load_staged() -> dict | None:
    return json.loads(STAGED.read_text()) if STAGED.exists() else None
def render_request(m: dict, manifest_sha: str, staged: dict | None = None) -> str:
    st = staged or {}
    plans, reserve, wins, b, ids = m["plans"], m["reserve_plans"], m["windows"], m["budgets"], m["identity"]
    o = [f"# OVERDRIVE Campaign Q: owner authorization request (NOT AUTHORIZED, NOT RECORDED, {'HOST-FROZEN' if st else 'NOT HOST-FROZEN'})", "",
         f"Generated by `tools/wildfire/gen_campaign_q.py` from `results/wildfire/campaign-q/frozen-plans.json` (SHA-256 `{manifest_sha}`); a test fails if they disagree. Nothing here is a GPU authorization. "
         + ("Staged and host-frozen on esnixi (identities in `results/wildfire/campaign-q/staged-identities-v2.json`, `docs/OVERDRIVE_CAMPAIGN_Q2_STAGED_IDENTITIES.md`): the plan table shows the CPU-side precomputed hashes (drift check only), the identity table the authorizable host hashes." if st else
          "Hashes below are the CPU-side precomputed ones (drift check only); the authorizable hashes and the three bound stage-script values exist after the host freeze and read **filled at staging** until then."), "",
         "## What is asked", "",
         f"Two maintenance windows on esnixi, each with an **absolute maximum outage of {wins[0]['cap_s']:,} s** (deadline fixed at T0). Each stops `inkling2-rtx.service` once, runs its plans in order under the "
         "unchanged campaign controller (full-budget admission, 210 s restoration reserve) and restores and verifies production on any end. The order is the owner's priority order (upstream correctness first). "
         "Decisions asked:", "",
         "1. Approve the exact identities below for the host-frozen plans of window 1 (`cq2-window.sh 1`) and, separately, window 2 (`cq2-window.sh 2`); one authorization per plan, single use.",
         "2. **Root-unit and masking question:** none of the requested plans uses a profiler, so the unit runs as its normal user with the sandbox on (`FL_USER` is not changed) and the secret-masking drop-in "
         "(`results/wildfire/campaign-o/stage/foxfire-fl-no-secrets.conf`, b09c5dd9) is **not needed and not requested**. The Nsight Compute plans (reserve, below) prefer **isolated privileged profiling**: only `ncu` "
         "started as root on the short replay programs, never the whole inference unit as root. The unit-as-root fallback with the approved masking pattern would need its own approval at that time. "
         "No profiling permission, driver or NixOS setting changes in either case.", "",
         "## Plans requested, in the order they run", "",
         "| # | Window | Plan | Class | Steps | Worst case | Admission needs | Expected | Precomputed hash |", "|---|---|---|---|---|---:|---:|---:|---|"]
    for p in plans:
        o.append(f"| {p['order']} | {p['window']} | `{p['experiment_id']}` | {p['priority']} | {', '.join(p['steps'])} | {p['estimate_s']:,} s | {round(p['admission_total_s']):,} s | {p['expected_s']:,} s | `{p['plan_sha256_precomputed'][:16]}` |")
    o += [""]
    for w in wins:
        o.append(f"Window {w['index']} (`{', '.join(w['plans'])}`) at its full worst case needs {w['core_worst_case_admission_s']:,} s of the {w['cap_s']:,} s cap (slack {w['core_slack_s']:,} s); run root `{w['run_root']}`; expected about {w['expected_s']:,} s. "
                 "A plan whose full admission budget no longer fits is not started and its authorization stays unconsumed.")
    o += ["", f"Step model: {b['estimate']}. Every step carries workload-identity declarations (prompt ids hash and token count, requested and generated tokens, end reason, speculation configuration, verify width where applicable). "
          "Enforcement differs by mode: `server_regress` cells compare the declaration with the observed output in the run and fail with exit 3; generate-mode cells have no in-run comparison, and are invalidated after the window by `spectre_reconcile --declare-json`. "
          "A cell whose run does not match its declared workload is `invalid_workload` and excluded from every performance number. Every comparison cell names its same-window control and the four PR 1337 controls "
          "(expert placement, cache residency, prefill chunking, conversation restore).", "", "### What each plan decides", ""]
    for p in plans:
        o.append(f"- `{p['experiment_id']}` ({p['feat']}): {p['control']}")
    o += ["", "## Reserve plans (generated and hashed, NOT requested)", "",
          "The two windows are full at their worst case. These plans exist as recipes with precomputed hashes so a later campaign can request them; they are not in the host manifest and no authorization is asked for them.", "",
          "| Plan | Feat | Steps | Worst case | Run root | Precomputed hash |", "|---|---|---|---:|---|---|"]
    for p in reserve:
        o.append(f"| `{p['experiment_id']}` | {p['feat']} | {', '.join(p['steps'])} | {p['estimate_s']:,} s | `{p['run_root']}` | `{p['plan_sha256_precomputed'][:16]}` |")
    o += ["", "Not scheduled: " + "; ".join(f"{x['id']} ({x['reason']})" for x in m["omitted"]) + ".", "",
          "## Identities", "", "| | |", "|---|---|"]
    for k, v in ids["engines"].items():
        o.append(f"| Engine {k}{'' if v['requested'] else ' (reserve)'}: {v['what']} | `{v['out']}`, `bin/basalt` SHA-256 `{v['bin_sha256'][:8]}...`, NAR `{st.get('engine_nar', {}).get(k, v['nar_hash'])}`, closure `{v['closure_manifest']}` |")
    o += [f"| Pack R0 (all plans) | `/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt`, SHA-256 `{ids['pack_sha256'][:8]}...`, {ids['pack_bytes']:,} B (unchanged) |",
          f"| Pack R0D (q-02) | `{ids['pack_dflash2_host_path']}`, SHA-256 `{ids['pack_dflash2_sha256'][:8]}...`, {ids['pack_dflash2_bytes']:,} B; copied from the Mac and hash-verified on esnixi: " + (f"`{st['pack_dflash2_sha256_on_host']}` (equal to the manifest value) |" if st else "**filled at staging** |"),
          "| Controller | `tools/wildfire/campaign.py`, `qwen4-campaign.sh` and `qwen4-window.sh` are byte-identical to Campaign R (`174cb7e`); a test asserts it |",
          f"| Manifest | `{m['campaign_id']}`, SHA-256 of the committed precomputed manifest `{manifest_sha[:16]}...`; host manifest `/var/lib/foxfire/stage/cq2-host-frozen-plans.json` SHA-256 " + (f"`{st['host_manifest_sha256']}`" if st else "**filled at staging**") + " |",
          ("| Repository archive and tree digest | `git archive` of `" + st["archive_commit"] + "`, SHA-256 `" + st["archive_sha256"] + "`; tree digest (stage-script rule) `" + st["tree_digest"] + "` |" if st else "| Repository archive and tree digest | **filled at staging** |"),
          ("| Host plan_sha256 of every requested plan | " + "; ".join(f"`{k}` `{v}`" for k, v in st["host_plan_sha256"].items()) + " (`campaign.py freeze` as vllm on esnixi) |" if st else "| Host plan_sha256 of every requested plan | **filled at staging** (`campaign.py freeze` on esnixi) |"),
          "| Host | esnixi, driver 620.85.02, RTX 5090 `GPU-e01f787f` (only NVIDIA GPU) |",
          "| Stage scripts | `results/wildfire/campaign-q/stage/cq2-authorize.sh`, `cq2-window.sh`: refuse unless every identity matches; three `@...@` placeholders are bound after the host freeze |", "",
          "## Steps before the windows (CPU, production keeps running)", "",
          "1. Copy the closures of the requested engines (A, UP, UPDIAG) to esnixi's store with `nix copy`, run `nix path-info -r --json` there and `tools/wildfire/closure_manifest.py check` against the committed manifest; copy the R0D pack and hash it.",
          "2. Install the repository archive, write the new `FOXFIRE_*_UPDIAG` and `FOXFIRE_PACK_DFLASH2` lines into `campaign.env`, run `campaign.py freeze` for the requested plans as `vllm`, bind the three placeholders, re-read this request with the real hashes.",
          "3. Close Discord or any other desktop application using the GPU: the controller refuses to start with a foreign GPU process (`gpu_not_exclusive`) and nothing runs.", "",
          "## Not authorized", "",
          "Any GPU use outside these plans; a second run of any plan; the reserve plans; changes to Inkling, its unit, files or routing, the driver, NixOS, OmniRoute, profiling permissions or page-cache state; promotion of any candidate "
          "(UP, UPDIAG, CUDA 13.5, DFlash2, chunk size) into production. Results are classified by evidence only (source-derived, compiled, engine-log claim, runtime dispatch, measured numerical correctness, qualified performance); acceptance is evaluated by a person.", ""]
    return "\n".join(o)
def main() -> int:
    m = make()
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(m, indent=1, sort_keys=True) + "\n"
    MANIFEST.write_text(text)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    for name, t in stage_scripts(m).items():
        (STAGE_DIR / name).write_text(t)
    REQUEST_DOC.write_text(render_request(m, hashlib.sha256(text.encode()).hexdigest(), load_staged()))
    print(f"wrote {MANIFEST.relative_to(ROOT)}: {len(m['plans'])} requested plans in {len(m['windows'])} windows, {len(m['reserve_plans'])} reserve plans")
    for w in m["windows"]:
        print(f"  window {w['index']}: {w['plans']} worst-case admission {w['core_worst_case_admission_s']} s of {CAP_S} s (slack {w['core_slack_s']} s), expected {w['expected_s']} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""PHOENIX Stage 1 REFORGE: the experimental intent as data (CPU only; starts nothing). The 31 launching cells of results/phoenix/ignition/stage1-plan.json in the certified
o2_cells schema, the dependency layers L0..L10, the gate steps gate-<layer> and the per-window precondition steps pre-wN.
What is taken unchanged from the plan: flags, packs, thresholds, depends_on, B7 priorities, step timeouts (gen_stage1_authorization._timeout: 420 s, 900 s for 128K/256K, 600 s for P-cells).
What this module adds (execution form only, no engine argument is changed): `--model PACK --tokens-file IDS` (stage1_engine_grammar.bind_inputs) for generate cells, the
`serve` command line and its client for serve cells, evidence plumbing flags where a threshold needs a file (`--diag-logits`, `--max-new 16` on S1-08), the cell's driver and its declared outputs.
Reading choices (plan.md section 2; each one is recorded in the cell's assertions): see READING below."""
from __future__ import annotations
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_b6_windows as b6  # noqa: E402
import preflight  # noqa: E402
import gen_stage1_authorization as ga  # noqa: E402
import stage1_engine_grammar as eg  # noqa: E402
PLAN_FILE = ROOT / "results" / "phoenix" / "ignition" / "stage1-plan.json"
ENGINE_KEY = "U7"
ENGINE_SHA256 = "8ca943963fa98714222b98fc0c8e514b99b30cb58d94ea4b788dc21846991297"
ENGINE_STORE = "/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0"
CLOSURE_MANIFEST = "results/phoenix/ignition/u7-closure-manifest.txt"
PACK_VAR = {"R0": "${FOXFIRE_PACK}", "R0D": "${FOXFIRE_PACK_DFLASH2}"}
PACK_SHA_PREFIX = {"R0": "6dd4272a", "R0D": "7782d445"}
RUN = "${FOXFIRE_RUN_ROOT}"
BIN = "${FOXFIRE_ENGINE_BIN_U7}"
PY = "${FOXFIRE_PY}"
PORT = 18190
PROFILE = "${FOXFIRE_REPO_ROOT}/results/firstlight/expert-profile-qwen4exp-40x256.prof"
FIRSTLIGHT = "results/firstlight/ids"
WILDFIRE_IDS = "results/wildfire/ids"
WORKLOADS = "results/wildfire/firebreak/workloads"
GATE_S = 10                       # gate-<layer> and pre-wN: CPU steps (JSON reads, one nvidia-smi query)
HOST_MIB_MAX, GPU_MIB_MAX, MIN_FREE_MIB, PRE_LOAD_USED_MAX_MIB = 49152, 31583, 1024, 1500
DRIVER = "tools/phoenix/stage1_drive.py"
VALIDATOR = "tools/phoenix/stage1_validate.py"
# The certified executor ends a plan at its first failing command, so the DFlash2 cells (S1-02, S1-16, P-03) and their serve-checks run in their own layers after the
# independent cells of their window (L1D, L3D after L3; L9D after L10): a DFlash2 evidence or engine failure cannot stop an unrelated correctness or performance cell.
# Every stage1-plan.json dependency still holds: S1-16 (needs S1-02, S1-05) follows gate-L1D, and every cell that needs S1-02 or S1-16 (S1-17-128K, S1-17-256K, M, P) comes later.
LAYERS = {"L0": ["S1-01"], "L1": ["S1-03", "S1-04"], "L2": ["S1-05"],
          "L3": ["S1-06", "S1-07", "S1-09", "S1-12", "S1-13", "S1-14", "S1-17-8K"], "L1D": ["S1-02"], "L3D": ["S1-16"],
          "L4": ["S1-08", "S1-10", "S1-18", "S1-17-16K"], "L5": ["S1-11", "S1-19", "S1-17-32K"], "L6": ["S1-17-64K"], "L7": ["S1-17-128K"], "L8": ["S1-17-256K"],
          "L9": ["P-01", "P-02", "P-04"], "L10": ["P-05", "P-06", "P-08"], "L9D": ["P-03"]}
LAYER_ORDER = list(LAYERS)
LAYER_OF = {c: l for l, cs in LAYERS.items() for c in cs}
# observation rows have no command: their verdict is written by the gate of the layer that holds the producing cell (M rows: plan `observed_in`; P-07: the window's P cells, L10)
def _observation_layer() -> dict[str, str]:
    out = {c["id"]: LAYER_OF[c["observed_in"]] for c in json.loads(PLAN_FILE.read_text())["cells"] if c["id"].startswith("M-")}
    out["P-07"] = "L10"
    return out
OBSERVATION_LAYER = _observation_layer()
GENERATE = {"S1-01", "S1-03", "S1-04", "S1-05", "S1-06", "S1-08", "S1-09", "S1-17-8K", "S1-17-16K", "S1-17-32K", "S1-17-64K", "S1-17-128K", "S1-17-256K"}
# validator kind per cell (plan.md section 2) and its parameters
SPEC = {
    "S1-01": dict(kind="load", ids="greedy_short", runs=1, resident=False),
    "S1-02": dict(kind="load", serve="bench", items="novel_code-8K-0", label="8K", ctx=8192, repr="stored", dflash2=True),
    "S1-03": dict(kind="load", ids="greedy_short", runs=1, resident=True),
    "S1-04": dict(kind="cut", ids_dir=FIRSTLIGHT, runs=1),
    "S1-05": dict(kind="ids", ids_dir=FIRSTLIGHT, runs=2),
    "S1-06": dict(kind="forced", ids="greedy_short", runs=2, pairs=[["base.r1", "base.r2"]]),
    "S1-08": dict(kind="forced", ids="greedy_short", runs=1, variants=["w1:set:--mtp-max-t=1", "w3:set:--mtp-max-t=3"], pairs=[["base.r1", "w1.r1"], ["base.r1", "w3.r1"]]),
    "S1-09": dict(kind="ids", ids="ramp_1024", runs=1, variants=["c256:set:--prefill=256"], pairs=[["base.r1", "c256.r1"]], chunk_pair=True),
    "S1-16": dict(kind="mtp", serve="bench-pair", items="novel_code-8K-0", label="8K", ctx=8192, repr="stored", dflash2=True, variants=["off:del:--drafter;del:--draft-log;set:--spec=0"]),
    "S1-07": dict(kind="regress", scenarios="six-sessions", ctx=8192),
    "S1-10": dict(kind="regress", scenarios="ple-reused-slot", ctx=8192),
    "S1-11": dict(kind="regress", scenarios="cache-reuse", ctx=8192),
    "S1-12": dict(kind="grade", tasks="rt-8k-d25-v2,rt-8k-d75-v2", task_class="retrieval", ctx=8192),
    "S1-13": dict(kind="grade", tasks="tc-weather,tc-stock,tc-event", task_class="tool_call", ctx=8192),
    "S1-14": dict(kind="grade", tasks="st-person,st-invoice,st-ticket", task_class="structured", ctx=8192),
    "S1-18": dict(kind="grade", tasks="rt-8k-d25-v2,rt-8k-d75-v2,rt-32k-d25-v2,rt-32k-d75-v2", task_class="retrieval", ctx=32768),
    "S1-19": dict(kind="grade", tasks="co-fizz,co-merge,co-roman,co-wordfreq", task_class="coding", ctx=8192),
}
for _n, (_ids, _ctx) in {"8K": ("coding_8K", 8192), "16K": ("coding_16K", 16384), "32K": ("coding_32K", 32768), "64K": ("coding_64K", 65536),
                         "128K": ("coding_128K", 131072), "256K": ("coding_256K", 262144)}.items():
    SPEC[f"S1-17-{_n}"] = dict(kind="overlap", ids=_ids, runs=1, variants=["ref:set:--prefill=128"], pairs=[["base.r1", "ref.r1"]])
_P = {"P-01": ("8K", "novel_code-8K-0"), "P-02": ("8K", "novel_code-8K-0"), "P-03": ("8K", "novel_code-8K-0"), "P-04": ("8K", "novel_code-8K-0"), "P-05": ("8K", "novel_code-8K-0"),
      "P-06": ("32K", "novel_code-32K-0"), "P-08": ("32K", "novel_code-32K-0")}
for _c, (_label, _item) in _P.items():
    SPEC[_c] = dict(kind="perf", label=_label, items=_item, ctx=32768 if _label == "32K" else 8192, dflash2=_c == "P-03", repr="stored" if _c == "P-03" else None)
READING = {
    "a": "task_pass: the control pass set is the grader's own verdict per task (no recorded control result is invented); per-task outcomes are recorded",
    "b": "overlap_repro: a divergence between the cell's arm and its reference arm is the recorded result (exit 0); only invalid or missing evidence fails",
    "c": "cut_behaviour: the adapter's cut for a plain ids prompt is the prompt length (no cut); the engine's reported cut= must equal it",
    "d": "S1-08 gets --max-new 16 and --diag-logits (evidence plumbing); width 1 and width 3 are --mtp-max-t 1 and 3 (generate mode refuses --spec < 2)",
    "e": "S1-15's MTP-off arm is --mtp-max-t 1 (no draft tokens; generate mode refuses --spec < 2); S1-16's drafter-off arm is the same server with --spec 0 and without --drafter",
    "f": "overlap reference arm: --prefill 128 (a different chunking of the same prompt); no 64K ids file exists, so results/phoenix/reforge/ids/coding_64K.txt is the first 65,000 ids of coding_128K (derived, hashed)",
    "i": "S1-02 and S1-16 are serve cells (not generate): the certified preflight refuses a DFlash2 cell in generate mode (it never drafts there); each has a serve-check step <cell>-repr",
    "k": "retrieval tasks are the corrected v2 tasks of task_eval.py (the v1 `rt-8k-*` prompts are 15.7K tokens and fail the certified context preflight)",
    "j": "generate cells carry --max-context (certified preflight: prompt + max_new + CTX_SLACK must fit a configured context): the smallest multiple of 1,024 for the largest prompt of the cell",
    "g": "serve cells keep every flag of the plan (including --max-new); --max-context is the context named by the cell, else 8192 (32768 for S1-18's 32K needles)",
    "h": "S1-15 is blocked (BLOCKED): its 100 prompts have no recoverable documented source (regeneration attempted), and the cell would not fit its 420 s step",
    "m": "the proposal-log half of the S1-02, S1-16 and P-03 serve-checks is blocked (BLOCKED_PROPOSAL_EVIDENCE: patch 0021 does not log batched serve rounds, patch 0016 not carried); "
         "the loaded-representation half stays a hard gate; draft-log accept counts are diagnostic only; DFlash2 throughput and acceptance are measured, not qualified",
    "l": "S1-16's mtp_exact gate is blocked (BLOCKED_GATES: serve equivalence not shown); S1-16 still runs, DFlash2 executes and a text or count difference fails it. P-03's only_if "
         "(S1-02 and S1-16 passed) is read as: S1-02 passed and S1-16 did not fail; P-03 runs and its verdict lists S1-16 (and the blocked S1-15) under unqualified_dependencies, so its "
         "DFlash2 throughput is reported as unqualified",
}
# Blocked cells stay in stage1-plan.json and are never launched, gated or counted among the launching cells (S1-20 is blocked there already).
BLOCKED = {"S1-15": "mtp_exact needs at least 100 prompts (docs/QUALIFICATION_PLAN.md Q6; stage1-plan.json min_prompts 100). Regeneration from the original documented source was attempted "
                    "(execute-directive decision 3): Q6, docs/phoenix/PHOENIX_QUALIFICATION_PLAN.md S1-5, docs/phoenix/IGNITION_STAGE1_PLAN.md and stage1-plan.json state only the count; no "
                    "document, generator, seed or corpus in this tree, its git history or the Inkling repository defines the 100 prompts (results/firstlight/ids holds 7, results/wildfire/ids 22 "
                    "sizes of 5 kinds, results/ignition_calibration 48 samples). Not shrunk to the 7 available prompts: blocked until an owner-defined 100-prompt set (hashed) and its step budget exist.",
           "S1-20": "RATFIRE/FOXFIRE corpus: Qwen4 rendering and qualification inputs not ready (stage1-plan.json)"}
# Cells that execute and are validated, but whose qualification claim is blocked: the serve form cannot show the plan's threshold (execute-directive decision 4). Their verdict is
# `recorded` (never `pass`) with qualification `blocked`; any measured violation still fails them. Cells that depend on them report them as unqualified dependencies.
BLOCKED_GATES = {"S1-06": "forced_score needs the --diag-logits rows; ENGINE DEFECT: the U7 generate path accepts --diag-logits FILE and exits 0 without writing FILE while MTP drafts. "
                          "Reproduction (W1 v4, /var/lib/foxfire/runs/phoenix-s1-w1-r4/S1-06/runs.json): basalt --model R0 --tokens-file greedy_short.ids.txt --greedy --gpu 0 --vram-reserve-mib 1024 "
                          "--eos-ids 248046,248044 --spec 2 --prefill 256 --kv fp16 --max-new 16 --diag-logits greedy_short.base.r1.logits.bin --max-context 1024 -> rc 0, stdout `speculation 9 rounds of 4, "
                          "drafts accepted 9 of 10`, no logits file; the binary's own string `--diag-logits: no drafting, one row per window` never printed. Both runs (r1, r2) identical. "
                          "Producing the rows would need a different engine argument (no drafting), outside the approved scope; its W1 v4 verdict `fail` stands",
                 "S1-04": "cut_behaviour needs the engine's reported cut= value; the U7 generate path prints none (W1 v3: 0 of 7 prompts, stdout and stderr), and the cut= plumbing is exercised "
                          "only by a started server (docs/phoenix/LOCAL_PATCH_COMPATIBILITY.md section 7, [U]); the FLIGHTCHECK stub's `prompt cut=` line has no counterpart in the real engine. "
                          "The prompt-id identity check of S1-04 still gates; a reported cut= that differs from the adapter's still fails",
                 "S1-16": "mtp_exact is token-for-token identity; the serve API returns no token ids, so text plus completion count equality cannot establish it (serve-mode equivalence not shown)"}
# Proposal-log half of the DFlash2 serve-checks: blocked (owner decision (A) on W1 attempt 2, execute-directive decision 4). The loaded-representation half (requested=stored,
# loaded=bf16, bf16 dispatch, one load line under the cell's own HOME) stays a hard gate. The serve-check runs with --min-windows 0, so the proposal log is parsed and recorded
# (malformed lines still fail) but its window count does not gate; the draft log's per-window accept counts are recorded as diagnostic evidence only. DFlash2 throughput and
# acceptance are reported as measured, not qualified.
PROPOSAL_EVIDENCE_BLOCKED_REASON = ("engine-instrumentation defect: patch 0021 (BASALT_QWEN4_PROPOSAL_LOG) logs only solo decode windows and does not log batched serve rounds; "
                                    "patch 0016's batched proposal logging was not carried forward to UP07-R0D (docs/phoenix/LOCAL_PATCH_COMPATIBILITY.md). In serve mode DFlash2 "
                                    "windows run in batch rounds, so the proposal log cannot show verifier consumption (W1 attempt 2: 188 draft-log windows, 2 proposal-log records)")
BLOCKED_PROPOSAL_EVIDENCE = {c: PROPOSAL_EVIDENCE_BLOCKED_REASON for c in ("S1-02", "S1-16", "P-03")}
# W1 v4 (/var/lib/foxfire/runs/phoenix-s1-w1-r4, plan phoenix-stage1-w1-v4) already holds these verdicts: they are not re-run; the pass plan's pre step requires the ones its cells depend on.
# Runs whose verdicts this package reads (v6: W3; W1 v4 and the W2 v5 pass plan). pre-w3 refuses unless every passed/recorded prerequisite verdict exists there.
PRIOR_RUNS = [{"run_root": "/var/lib/foxfire/runs/phoenix-s1-w1-r4", "plan_id": "phoenix-stage1-w1-v4",
               "cells": ["S1-01", "S1-03", "S1-04", "S1-05", "S1-06", "S1-07", "S1-09", "S1-12", "S1-13", "S1-14", "S1-17-8K", "M-01", "M-02", "M-03", "M-04", "M-05", "M-08", "M-10", "M-11"]},
              {"run_root": "/var/lib/foxfire/runs/phoenix-s1-w2-r5", "plan_id": "phoenix-stage1-w2-v5",
               "cells": ["S1-02", "S1-10", "S1-11", "S1-16", "S1-17-16K", "S1-17-32K", "S1-17-64K", "S1-18", "S1-19", "M-06", "M-07", "M-09"]}]
PRIOR_RUN = PRIOR_RUNS[0]
PRIOR_DONE = tuple(c for r in PRIOR_RUNS for c in r["cells"] if not c.startswith("M-"))
PRIOR_FAILED = {"S1-06": "W1 v4 verdict fail: no --diag-logits file (engine defect, BLOCKED_GATES)",
                "S1-09": "W1 v4 verdict fail: ramp_1024 greedy ids at --prefill 1024 and 256 differ from generated index 32 of 64 (token_identity); S1-09 diagnostic: "
                         "chunk-dependent drift, teacher-forced max |dNLL| 0.51 nats (SUSPECT), both chunk sizes log `prefill MMQ`",
                "S1-11": "W2 v5 verdict fail: cache-reuse scenario, 0 output mismatches, 4 cache assertions failed (no usage cached_tokens; new chat with the same system prompt 0 cached)"}
# Owner exception (chat, relayed by the parent session after W2 v5): "run them" -- the W3 P cells run as UNQUALIFIED performance measurements despite the failed prerequisites.
# Correctness-before-performance is waived for these W3 measurements only. P-08 stays excluded (it depends on S1-06, and its only_if needs S1-09 passed).
OWNER_EXCEPTION = ("owner decision in chat (relayed 2026-12-07 after W2 v5): correctness-before-performance waived for the W3 P-cell measurements only; every W3 result is UNQUALIFIED "
                   "and is never a qualification pass. Failed prerequisites: S1-09 (chunk-dependent drift, max |dNLL| 0.51 nats, both chunk sizes logging MMQ), S1-06 (--diag-logits "
                   "ignored under MTP), S1-11 (cache-reuse assertions). P-08 excluded. Memory limits, the 1,024 MiB free-VRAM reserve, deadman, exclusive GPU and the restoration verifier unchanged.")
OWNER_EXCEPTION_DOC = "results/phoenix/reforge/W3_OWNER_EXCEPTION.md"
UNQUALIFIED_RUN = ("P-01", "P-02", "P-03", "P-04", "P-05", "P-06")
def _dependency_failed() -> dict[str, str]:
    """Cells not launched because a stage1-plan.json dependency failed in W1 v4 (owner decision A); the reason names the failed dependency."""
    out = {}
    for c in load_plan()["cells"]:
        if c["status"] != "planned" or not c["flags"] or c["id"] in BLOCKED:
            continue
        bad = [d for d in c["depends_on"] if d in PRIOR_FAILED]
        if bad and not c["id"].startswith("M-") and c["id"] not in UNQUALIFIED_RUN:
            out[c["id"]] = "dependency failed: " + "; ".join(f"{d} ({PRIOR_FAILED[d]})" for d in bad)
    return out
# Pass plan (W1 remainder + W2, window slot 2): independent chains run in this order; every gate step records verdicts and exits 0, and a cell whose in-plan dependency
# did not pass is skipped by its guard (verdict dependency_failed), so one failed chain does not stop the others. gate-final exits 1 if any verdict failed.
PASS_LAYER_ORDER = ["L9", "L10", "L9D"]          # v6 = W3 (v5 ran L4, L5, L6, L1D, L3D, DX)
GUARD_SLACK_S = 15                 # the guard kills its command this long before the step timeout, so a hang never ends the plan
# S1-09 diagnostic (diagnostic only, never a qualification): teacher-force W1 v4's chunk-1024 greedy stream (prompt 1052 ids + 64 generated) through the --serve score= mode
# at --prefill 1024 and 256 with score_top 20, and read top-1/top-2 at generated index 32 (stream position 1083), where the free-running chunk-256 run chose 1 instead of 1149.
DX_IDS = "results/phoenix/reforge/ids/s1-09-forced-base-c1024.txt"
DX_SCORE_FROM, DX_DIVERGE_AT, DX_TOP = 1051, 32, 20
DX_CELLS = {"S1-09-DX-c1024": "1024", "S1-09-DX-c256": "256"}
LAYERS["DX"] = list(DX_CELLS)
LAYER_OF.update({c: "DX" for c in DX_CELLS})
# per-cell notes of cells whose execution form differs from the plan's generate argv (reviewer checks these)
def mode_notes() -> dict[str, dict]:
    pcs = plan_cells()
    out = {}
    for cid, why in (("S1-02", "dflash2_gate (exact): the loaded-representation line `dflash2: weights requested=stored loaded=bf16 ...` and the dispatch line are printed by the loader in both modes; serve-check reads them from the engine log. The quantity (requested=stored, loaded=bf16, big/small bf16) is the same. The serve form's added proposal-log proof that the drafter's proposals reached the verifier is blocked (BLOCKED_PROPOSAL_EVIDENCE); the draft log is recorded as diagnostic evidence only."),
                     ("S1-16", "mtp_exact (exact): DFlash2 output equals drafter-off output at T=0, token for token. Serve compares the client's completion text and completion token count of the same request on a drafter-on and a --spec 0 server; the serve API returns no token ids, so the comparison is on text plus counts (necessary, not sufficient for token identity), and serve-check proves the drafter ran. Equivalence NOT established: the mtp_exact gate is blocked (BLOCKED_GATES); a text or count difference still fails the cell.")):
        flags = pcs[cid]["flags"]
        c = cell(cid)
        out[cid] = {"original_generate_argv": eg.bind_inputs(flags, PACK_VAR[pcs[cid]["pack"]], ids_path("greedy_short")), "serve_argv": c["argv"], "request": SPEC[cid]["items"],
                    "threshold": pcs[cid]["threshold"], "same_quantity": why, "reason_for_serve": "certified preflight.argv_rule_errors: generate mode never drafts with DFlash2 (load/decode.cpp, Campaign Q2)",
                    "equivalence": "not_established" if cid in BLOCKED_GATES else "established", "gate": "blocked" if cid in BLOCKED_GATES else "qualifying"}
    return out
def load_plan() -> dict:
    return json.loads(PLAN_FILE.read_text())
def plan_cells() -> dict[str, dict]:
    return {c["id"]: c for c in load_plan()["cells"]}
def launching_ids() -> list[str]:
    """The plan cells this package launches: planned, not blocked, not already done in W1 v4, no failed dependency."""
    dep = _dependency_failed()
    return [c["id"] for c in load_plan()["cells"] if c["status"] == "planned" and c["flags"] and c["id"] not in BLOCKED and c["id"] not in PRIOR_DONE and c["id"] not in dep]
def timeout_of(cell: dict) -> int:
    return ga._timeout(cell)
DERIVED_IDS = "results/phoenix/reforge/ids"
DERIVED = {"coding_64K": ("coding_128K", 65000)}      # name -> (source ids file under results/wildfire/ids, number of leading ids kept)
def ids_path(name: str) -> str:
    if name in DERIVED:
        return f"{DERIVED_IDS}/{name}.txt"
    return f"{FIRSTLIGHT}/{name}.txt" if (ROOT / FIRSTLIGHT / f"{name}.txt").is_file() else f"{WILDFIRE_IDS}/{name}.txt"
def derived_ids() -> dict[str, str]:
    """{repo path: text} of the derived ids files (deterministic: leading ids of an existing workload)."""
    import re
    out = {}
    for name, (src, n) in DERIVED.items():
        toks = re.findall(r"-?\d+", (ROOT / WILDFIRE_IDS / f"{src}.txt").read_text())[:n]
        out[f"{DERIVED_IDS}/{name}.txt"] = ",".join(toks) + "\n"
    return out
def n_ids(path: str) -> int:
    import re
    p = ROOT / path
    if not p.is_file() and path in derived_ids():
        return len(re.findall(r"-?\d+", derived_ids()[path]))
    return len(re.findall(r"-?\d+", p.read_text()))
def context_for(paths: list[str], max_new: int) -> int:
    need = max(n_ids(p) for p in paths) + max_new + preflight.ctx_slack(ENGINE_KEY)
    return -(-need // 1024) * 1024
def ordered_ids() -> list[str]:
    """Launching cells of the pass in PASS_LAYER_ORDER; within a layer: own B7 priority, then position in the plan; the DX cells last."""
    pos = {c["id"]: n for n, c in enumerate(load_plan()["cells"])}
    live = set(launching_ids())
    out: list[str] = []
    for layer in PASS_LAYER_ORDER:
        if layer == "DX":
            out += list(DX_CELLS)
            continue
        out += sorted([i for i in LAYERS[layer] if i in live], key=lambda i: (b6.OWN_PRIORITY[i], pos[i]))
    return out
def items() -> list[tuple[str, str]]:
    """The order of the pass: ("cell", id) and ("gate", layer); gate-<layer> follows the last cell of its layer; empty layers have no gate; gate-final closes the plan."""
    order = ordered_ids()
    out: list[tuple[str, str]] = []
    for layer in PASS_LAYER_ORDER:
        cells = [i for i in order if LAYER_OF[i] == layer]
        if not cells:
            continue
        for i in cells:
            out += [("cell", i)] + ([("cell", f"{i}-repr")] if i in REPR_CELLS else [])
        out.append(("gate", layer))
    out.append(("gate", "final"))
    return out
def gate_targets(layer: str) -> list[str]:
    """Cells whose verdict gate-<layer> writes: the layer's launching cells and the observation rows produced by them; gate-final names every cell of the pass."""
    live = set(ordered_ids())
    if layer == "final":
        return [t for l in PASS_LAYER_ORDER for t in gate_targets(l)]
    obs = [o for o in OBSERVATION_LAYER if OBSERVATION_LAYER[o] == layer and (plan_cells()[o].get("observed_in") in live if plan_cells()[o].get("observed_in") else any(LAYER_OF.get(i) in ("L9", "L10", "L9D") for i in live))]
    return [i for i in ordered_ids() if LAYER_OF[i] == layer] + obs
def in_plan_requires(cid: str) -> list[str]:
    """stage1-plan.json dependencies of a cell that this pass itself runs (prior ones are checked by pre-w2)."""
    if cid not in plan_cells():
        return []
    live = set(ordered_ids())
    return [d for d in plan_cells()[cid]["depends_on"] if d in live]
def prior_requires() -> list[str]:
    """W1 v4 cells the pass cells depend on: pre-w2 refuses unless each has a pass or recorded verdict there."""
    out: list[str] = []
    for cid in ordered_ids():
        for d in plan_cells().get(cid, {}).get("depends_on", []) if cid in plan_cells() else []:
            if (d in PRIOR_DONE or (d.startswith("M-") and any(d in r["cells"] for r in PRIOR_RUNS))) and d not in PRIOR_FAILED and d not in out:
                out.append(d)
    return out
def guard(cid: str, timeout_s: int) -> list[str]:
    """The tolerant guard every launching step runs under (stage1_validate.py guard): skips the command when an in-plan dependency's verdict is not pass/recorded,
    kills it GUARD_SLACK_S before the step timeout, records the command's exit code in <cell>/guard.json, and exits 0."""
    t = timeout_s - GUARD_SLACK_S if timeout_s > 2 * GUARD_SLACK_S else max(3, timeout_s - 3)
    g = [PY, VALIDATOR, "guard", "--run-root", RUN, "--cell", cid, "--timeout", str(t)]
    req = in_plan_requires(cid)
    if req:
        g += ["--requires", ",".join(req)]
    return g + ["--"]
def cell_dir(cid: str) -> str:
    return f"{RUN}/{cid}"
def _variant_args(spec: dict) -> list[str]:
    out = []
    for v in spec.get("variants", []):
        out += ["--variant", v]
    return out
def _flags(plan_cell: dict, cid: str, extra: list[str]) -> list[str]:
    return [f.replace("${OUT}", "${RUN}") for f in plan_cell["flags"]] + extra
def _generate(pc: dict, cid: str, spec: dict) -> dict:
    extra = ["--max-new", "16", "--diag-logits", "${RUN}/logits.bin"] if cid == "S1-08" else []
    flags = _flags(pc, cid, extra)
    if "ids_dir" in spec:
        files = sorted(f"{spec['ids_dir']}/{p.name}" for p in (ROOT / spec["ids_dir"]).glob("*.txt"))
        ids_src, ids_opt = f"{spec['ids_dir']}/greedy_short.txt", ["--ids-dir", spec["ids_dir"]]
    else:
        ids_src = ids_path(spec["ids"])
        files, ids_opt = [ids_src], ["--ids-file", ids_src]
    if "--max-context" not in flags:
        max_new = int(flags[flags.index("--max-new") + 1]) if "--max-new" in flags else 0
        flags += ["--max-context", str(context_for(files, max_new))]
    argv = eg.bind_inputs(flags, PACK_VAR[pc["pack"]], ids_src)
    wrapper = [PY, DRIVER, "generate", "--cell-id", cid, "--out", cell_dir(cid), *ids_opt, "--runs", str(spec["runs"])] + _variant_args(spec) + ["--"]
    return {"mode": "generate", "argv": argv, "wrapper": wrapper, "outputs": [f"{cell_dir(cid)}/runs.json"], "inputs": [DRIVER] + files}
def _server(pc: dict, spec: dict, extra: list[str]) -> list[str]:
    fl = pc["flags"]
    ctx = [] if "--max-context" in fl else ["--max-context", str(spec["ctx"])]
    return [BIN, "serve", PACK_VAR[pc["pack"]], "--python", "${FOXFIRE_SERVE_PY}/bin/python3", "--port", str(PORT), *ctx, *fl, "--expert-profile", PROFILE, *extra]
def _bench_client(cid: str, spec: dict, out: str, dl: str | None) -> list[str]:
    c = [PY, "tools/wildfire/spec_bench_client.py", "--base-url", f"http://127.0.0.1:{PORT}", "--workloads", WORKLOADS, "--arm", cid.lower(), "--label", spec["label"], "--items", spec["items"], "--out", out]
    return c + (["--draft-log", dl] if dl else [])
def _serve(pc: dict, cid: str, spec: dict) -> dict:
    run = cell_dir(cid)
    spec_n = int(pc["flags"][pc["flags"].index("--spec") + 1])
    dl = f"{run}/{cid}.draft.log" if spec_n >= 2 else None
    bench_ins = ["tools/wildfire/spec_bench_client.py", "tools/wildfire/gen_spec_workloads.py", f"{WORKLOADS}/workloads.json", "tools/wildfire/spec_counters.py"]
    extra: dict = {}
    if spec["kind"] == "regress":
        client = [PY, DRIVER, "serve-regress", "--cell-id", cid, "--out", run, "--scenarios", spec["scenarios"], "--base-url", f"http://127.0.0.1:{PORT}"]
        ins = [DRIVER] + [f"tools/wildfire/{n}" for n in ("server_regress.py", "server_regress/runner.py", "server_regress/scenarios.py", "server_regress/client.py", "server_regress/compare.py",
                                                         "server_regress/workload.py", "spec_counters.py")]
        outs, server = [f"{run}/runs.json", f"{run}/ref/reference.json", f"{run}/run/run.json"], _server(pc, spec, [])
    elif spec["kind"] == "grade":
        client = [PY, "tools/wildfire/task_eval.py", "run", "--base-url", f"http://127.0.0.1:{PORT}", "--out", run, "--tasks", spec["tasks"]]
        ins, outs, server = ["tools/wildfire/task_eval.py"], [f"{run}/outputs.json", f"{run}/report.json"], _server(pc, spec, [])
        extra["workload"] = {"requests": spec["tasks"].split(",")}
    elif spec.get("serve") == "bench-pair":
        client = [PY, DRIVER, "serve-bench", "--cell-id", cid, "--out", run, "--workloads", WORKLOADS, "--label", spec["label"], "--items", spec["items"], "--base-url", f"http://127.0.0.1:{PORT}"] + _variant_args(spec)
        ins, outs = [DRIVER] + bench_ins + [f"{WORKLOADS}/{spec['items']}.json"], [f"{run}/runs.json", f"{run}/bench.json", f"{run}/bench.server.stdout"] + ([dl] if dl else [])
        server = _server(pc, spec, ["--draft-log", dl] if dl else [])
        extra["workload"] = {"requests": [spec["items"]]}
    else:                                        # one bench client against one server: S1-02 and the P cells
        client = _bench_client(cid, spec, f"{run}/bench.json", dl)
        ins, outs = bench_ins + [f"{WORKLOADS}/{spec['items']}.json"], [f"{run}/bench.json", f"{run}/bench.server.stdout"] + ([dl] if dl else [])
        server = _server(pc, spec, ["--draft-log", dl] if dl else [])
        extra["workload"] = {"requests": [spec["items"]]}
    if spec.get("dflash2"):
        extra["env"] = {"HOME": "${RUN}/home", "XDG_CACHE_HOME": "${RUN}/home/.cache", "BASALT_QWEN4_PROPOSAL_LOG": "${RUN}/proposals.jsonl"}
        extra["mkdirs"] = ["${RUN}/home", "${RUN}/home/.cache"]
        outs = outs + [f"{run}/proposals.jsonl"]
    if extra.get("workload"):
        extra["preflight"] = {"output_tokens": "usage.completion_tokens", "eos": "stop_or_length", "evidence": [o for o in outs if f"/{cid}/" in o]}
    return {"mode": "serve", "argv": client + ["--"] + server, "outputs": outs, "inputs": ins + [PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")], "extra": extra}
def _assertions(pc: dict, cid: str, spec: dict) -> list[str]:
    a = list(pc.get("checks") or [pc["change"]])
    a.append(f"gate-{LAYER_OF[cid]} runs `stage1_validate.py {spec['kind']}` over this cell and writes gates/{cid}.verdict.json (threshold {pc['threshold']})")
    a.append("effective argv, engine sha256 8ca94396, pack path, prompt/completion token counts, step stdout/stderr/gpu.jsonl, peak used <= 31,583 MiB and free >= 1,024 MiB are checked by the validator")
    return a
def cell(cid: str) -> dict:
    """One launching cell in the o2_cells schema."""
    pc = plan_cells()[cid]
    spec = SPEC[cid]
    body = _generate(pc, cid, spec) if cid in GENERATE else _serve(pc, cid, spec)
    worst = timeout_of(pc)
    perf = spec["kind"] == "perf"
    c = {"id": cid, "feat": "PHOENIX-STAGE1", "kind": "stage1-" + spec["kind"], "engine_key": ENGINE_KEY, "mode": body["mode"], "argv": body["argv"], "wrapper": body.get("wrapper"),
            "outputs": body["outputs"], "inputs": sorted(set(body["inputs"] + [VALIDATOR, "results/phoenix/ignition/stage1-plan.json"])), "est_s": max(1, worst // 3), "worst_s": worst,
            "evidence_class": "runtime dispatch" if perf else "measured numerical correctness", "assertions": _assertions(pc, cid, spec),
            "acceptance": [f"threshold {pc['threshold']}: " + load_plan()["thresholds"][pc["threshold"]].get("what", json.dumps(load_plan()["thresholds"][pc["threshold"]], sort_keys=True))],
            "workload": {"pack": pc["pack"], "flags": pc["flags"], "depends_on": pc["depends_on"], "b7_own_priority": b6.OWN_PRIORITY[cid], "layer": LAYER_OF[cid]}}
    ex = body.get("extra") or {}
    c["workload"].update(ex.pop("workload", {}))
    c.update(ex)
    if cid in UNQUALIFIED_RUN:
        c["inputs"] = sorted(set(c["inputs"] + [OWNER_EXCEPTION_DOC]))
        c["evidence_class"] = "runtime dispatch"
        c["assertions"] = c["assertions"] + ["UNQUALIFIED performance measurement (owner exception, " + OWNER_EXCEPTION_DOC + "): never a qualification pass"]
    if c["mode"] == "generate":
        c["wrapper"] = guard(cid, worst) + list(c["wrapper"])
    else:
        c["argv"] = guard(cid, worst) + list(c["argv"])
    return c
def repr_cell(cid: str) -> dict:
    """serve-check of a DFlash2 serve cell (certified: the engine log named on the server's stdout under the cell's own HOME, plus consumed proposals)."""
    blocked = cid in BLOCKED_PROPOSAL_EVIDENCE
    argv = [PY, "tools/wildfire/dflash2_repr_check.py", "serve-check", "--stdout", f"{cell_dir(cid)}/bench.server.stdout", "--home", f"{cell_dir(cid)}/home", "--want", "stored",
            "--proposals", f"{cell_dir(cid)}/proposals.jsonl", "--min-windows", "0" if blocked else "3", "--json", f"{RUN}/{cid}-repr/repr.json"]
    proof = ("the proposal-log window count is recorded, not gated (BLOCKED_PROPOSAL_EVIDENCE: " + BLOCKED_PROPOSAL_EVIDENCE[cid] + ")") if blocked else "at least 3 natural dflash2 windows consumed by the verifier"
    argv = guard(f"{cid}-repr", GATE_S) + argv
    return _cpu(f"{cid}-repr", argv, ["tools/wildfire/dflash2_repr_check.py"], [f"{RUN}/{cid}-repr/repr.json"],
                [f"`dflash2_repr_check.py serve-check --want stored` exits 0: one load line under {cid}'s isolated HOME, requested=stored loaded=bf16, dispatch seen; {proof}"],
                "exit 0; a non-zero exit ends the plan")
def _cpu(cid: str, argv: list[str], inputs: list[str], outputs: list[str], assertions: list[str], acceptance: str) -> dict:
    return {"id": cid, "feat": "PHOENIX-STAGE1", "kind": "cpu-check", "engine_key": ENGINE_KEY, "mode": "cpu", "argv": argv, "inputs": sorted(set(inputs + [VALIDATOR, "results/phoenix/ignition/stage1-plan.json"])),
            "est_s": 3, "worst_s": GATE_S, "evidence_class": "measured numerical correctness", "assertions": assertions, "acceptance": [acceptance], "outputs": outputs, "workload": {}}
def gate_cell(layer: str, plan_id: str) -> dict:
    targets = gate_targets(layer)
    if layer == "final":
        argv = [PY, VALIDATOR, "summary", "--run-root", RUN, "--plan-id", plan_id, "--cells", ",".join(targets)]
        return _cpu("gate-final", argv, ["tools/wildfire/runtime_context.py"], [f"{RUN}/gates/summary.json"],
                    [f"reads the verdicts of {', '.join(targets)}; writes gates/summary.json; exit 1 if any is fail (the plan's outcome), after every other step ran"],
                    "exit 0 when no verdict is fail")
    argv = [PY, VALIDATOR, "gate", "--record-only", "--run-root", RUN, "--plan-id", plan_id, "--layer", layer, "--cells", ",".join(targets), "--engine-root", "${FOXFIRE_ENGINE_ROOT_U7}", "--engine-sha256", ENGINE_SHA256]
    return _cpu(f"gate-{layer}", argv, ["tools/wildfire/runtime_context.py"], [f"{RUN}/gates/{t}.verdict.json" for t in targets],
                [f"validates {', '.join(targets)} with their own validators and writes one verdict per target; exits 0 (--record-only): a fail is carried by the verdict, "
                 "the dependents' guards skip on it and gate-final ends the plan with exit 1"],
                "exit 0 and one verdict file per target")
def pre_cell(n: int, plan_id: str, prior_roots: list[str], prior_cells: list[str], prior_plan_ids: list[str] | None = None) -> dict:
    argv = [PY, VALIDATOR, "precondition", "--run-root", RUN, "--plan-id", plan_id, "--window", str(n), "--gpu-mib-max", str(GPU_MIB_MAX), "--min-free-mib", str(MIN_FREE_MIB)]
    for r in prior_roots:
        argv += ["--prior-run-root", r]
    for q in prior_plan_ids or []:                      # paired with --prior-run-root in order: a verdict counts only if it names the plan of its own run root
        argv += ["--prior-plan-id", q]
    if prior_cells:
        argv += ["--require-cells", ",".join(prior_cells)]
    return _cpu(f"pre-w{n}", argv, [], [f"{RUN}/gates/pre-w{n}.verdict.json"],
                ["exit 5 (refused) unless runtime GPU capacity total - 1,024 >= 31,583 MiB and every earlier window's gate verdict exists for the same campaign and none is fail"],
                "exit 0 writes gates/pre-wN.verdict.json; exit 5 refuses the plan")
REPR_CELLS = [i for i, v in SPEC.items() if v.get("dflash2") and i in launching_ids()]
def dx_cell(cid: str) -> dict:
    """S1-09 diagnostic (diagnostic only): teacher-forced scoring of W1 v4's chunk-1024 greedy stream through the engine's --serve `score=` mode (serve_stdin.py feeds the line)."""
    chunk = DX_CELLS[cid]
    flags = plan_cells()["S1-09"]["flags"]
    fl = [f for f in flags]
    fl[fl.index("--prefill") + 1] = chunk
    worst = 180
    tsv = f"{cell_dir(cid)}/score.tsv"
    eng = [BIN, "--serve", "--model", PACK_VAR["R0"], *fl, "--max-context", "2048", "--expert-profile", PROFILE, "--ppl-out", tsv]
    feed = [PY, "tools/wildfire/serve_stdin.py", "--gen", f"GEN 1 temperature=0 score={DX_SCORE_FROM} score_top={DX_TOP} ppl_t=1", "--ids-file", DX_IDS, "--out-dir", cell_dir(cid),
            "--timeout", str(worst - GUARD_SLACK_S - 10), "--require-done", "--require-file", tsv, "--"]
    argv = guard(cid, worst) + feed + eng
    return {"id": cid, "feat": "PHOENIX-STAGE1", "kind": "stage1-diag", "engine_key": ENGINE_KEY, "mode": "serve", "argv": argv,
            "outputs": [f"{cell_dir(cid)}/score.tsv"], "inputs": sorted({DX_IDS, VALIDATOR, "tools/wildfire/serve_stdin.py", "tools/wildfire/agreement_parse.py", PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")}),
            "est_s": 60, "worst_s": worst, "evidence_class": "engine-log claim", "workload": {"pack": "R0", "flags": fl, "depends_on": [], "layer": "DX", "diagnostic_only": True},
            "assertions": [f"DIAGNOSTIC ONLY: S1-09's threshold is unchanged and this cell qualifies nothing; rows {DX_SCORE_FROM}.. of the forced stream at --prefill {chunk}, top {DX_TOP} logprobs per row"],
            "acceptance": ["diagnostic only: gate-DX records top-1/top-2 and their margin at generated index 32 for both chunk sizes and max |dNLL| between them; verdict `recorded`"],
            "mkdirs": [cell_dir(cid)]}
def all_cells() -> dict[str, dict]:
    out = {i: cell(i) for i in launching_ids()}
    out.update({f"{i}-repr": repr_cell(i) for i in REPR_CELLS})
    out.update({c: dx_cell(c) for c in DX_CELLS})
    return out
if __name__ == "__main__":
    ids = launching_ids()
    print(len(ids), "launching cells;", sum(timeout_of(plan_cells()[i]) for i in ids), "s of step timeouts;", len(items()), "items")

#!/usr/bin/env python3
"""Generate the PHOENIX IGNITION Stage 1 plan (CPU only; reads input hashes, writes one JSON file, runs no engine and touches no GPU).

The plan is data: ordered cells, each with ONE change, a threshold or an explicit observe-only label, and a stop reference. Thresholds and stop rules live in
this file as data so a test can check them. The output is deterministic (no clock, no host data) and carries its own sha256 (`plan_sha256`, computed over the
canonical JSON without that field). Engine: U7 on CUDA 13.3 only; the 13.5 comparison is a later, separate plan.

  gen_stage1_plan.py [--out results/phoenix/ignition/stage1-plan.json] [--root DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_OUT = "results/phoenix/ignition/stage1-plan.json"

ENGINE = {
    "id": "U7",
    "upstream": "a8c99e072946458da9744423202cb2d3795cefa9",
    "fallback_upstream": "7e84cb3512cb79fd0ea613a5f9fc2bedef914dae",
    "series": "patches/basalt/series.up07-r0d",
    "flake_output": "basalt-up07-r0d",
    "store_path": "/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0",
    "bin_sha256": "8ca943963fa98714222b98fc0c8e514b99b30cb58d94ea4b788dc21846991297",  # B6 rebuild; the original 286945e044724e9868a537b9a112d70055af922d057ca54212086d36ce799236 no longer exists (docs/phoenix/B6_ENGINE_REBUILD_RECORD.md)
    "cuda": "13.3",
    "env_var": "FOXFIRE_ENGINE_BIN",
}
PACKS = {
    "R0": {"path": "work/packs/qwen4-radixark-nvfp4-text.basalt", "env_var": "FOXFIRE_PACK", "modified": False},
    "R0D": {"path": "work/packs/qwen4-radixark-nvfp4-text-dflash2.basalt", "env_var": "FOXFIRE_PACK", "modified": False},
}
# Input files hashed into the plan (relative to the repo root). Absent files are recorded as "absent", never invented.
INPUTS = {
    "firstlight_ids": "results/firstlight/ids",
    "calibration_corpus": "results/ignition_calibration/calibration.jsonl",
    "calibration_report": "results/ignition_calibration/corpus_report.json",
    "heldout_hashes": "results/ignition_calibration/heldout_hashes.txt",
    "firebreak_workloads": "results/wildfire/firebreak/workloads/workloads.json",
    "firebreak_task_subset": "results/wildfire/firebreak/f07-task-subset.json",
    "f6_doc": "docs/F6_NUMERICAL_CHARACTERIZATION.md",
}
RATFIRE_BLOCK = ("the RATFIRE split hashes are not present locally (results/ignition_calibration/corpus_report.json: ratfire_split BLOCKED); "
                 "no RATFIRE or FOXFIRE coding-agent transcript corpus was found under work/, results/ or recipes/. Not invented.")

BASE = ["--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--eos-ids", "248046,248044"]
CTRL = BASE + ["--spec", "2", "--prefill", "256", "--kv", "fp16"]  # numerical control: chunk 256, never silently replaced by 16384
MIB_RESERVE = 1024
FREE_VRAM_GUARD = {"reserve_mib": MIB_RESERVE, "pre_load_used_mib_max": 1500, "free_below_plan_mib_max": 1024}

THRESHOLDS = {
    "token_identity": {"kind": "exact", "what": "generated or prompt token ids equal the reference token for token"},
    "cut_behaviour": {"kind": "exact", "what": "the cut= value the engine reports equals the adapter's"},
    "forced_score": {"kind": "bound", "metric": "max_abs_dnll_nats", "noise_max": 0.05, "suspect_max": 1.0, "top1_must_agree": True,
                     "report": ["margin_at_first_divergence", "kl_a_b", "max_abs_dlogit"],
                     "source": "tools/wildfire/logits_compare.py verdict (below 0.05 nats noise, below 1.0 SUSPECT, else CORRUPTION); F6_NUMERICAL_CHARACTERIZATION.md covers writer-policy variants only [V]",
                     "written_before_run": True},
    "mtp_exact": {"kind": "exact", "what": "MTP-on output equals MTP-off output at T=0, token for token"},
    "batch_vs_single": {"kind": "bound", "metric": "max_abs_dnll_nats", "noise_max": 0.05, "suspect_max": 1.0, "top1_must_agree": True,
                        "written_before_run": True},
    "slot_isolation": {"kind": "exact", "what": "a sequence's output is identical alone and beside other slots, and after slot reuse"},
    "width_agreement": {"kind": "bound", "metric": "max_abs_dnll_nats", "noise_max": 0.05, "suspect_max": 1.0, "top1_must_agree": True,
                        "written_before_run": True},
    "task_pass": {"kind": "exact", "what": "every graded task that the control passes is passed; per-task outcomes and seeds reported"},
    "retrieval_exact": {"kind": "exact", "what": "the instruction or fact is reproduced exactly"},
    "overlap_repro": {"kind": "exact", "what": "output equals the non-overlapped reference; a divergence is the recorded result"},
    "dflash2_gate": {"kind": "exact", "what": "tools/wildfire/dflash2_repr_check.py exits 0 with requested=stored"},
    "observe": {"kind": "observe_only", "what": "value recorded with its evidence tag, compared against CONTEXT_MEMORY_MODEL.md, not a pass criterion"},
    "smoke": {"kind": "observe_only", "what": "performance smoke observation, not a qualified matched performance result"},
}

STOP_RULES = [
    {"id": "SR1", "rule": "an identity or exactness gate fails", "action": "stop the stage; run no performance cell"},
    {"id": "SR2", "rule": "engine does not start, aborts, reports cudaError, an Xid, cudaErrorIllegalAddress or a wait-abort record", "action": "stop the window; keep the abort record's reason and ring fields"},
    {"id": "SR3", "rule": "GPU memory used before load exceeds 1,500 MiB, or free VRAM at load is below the planned figure by more than 1,024 MiB", "action": "stop; do not shrink the context to make a cell fit"},
    {"id": "SR4", "rule": "a cell exceeds its RuntimeMaxSec or step timeout", "action": "end the cell; no retry"},
    {"id": "SR5", "rule": "a concurrent cell's aggregate falls below a single stream's rate by the plan's factor", "action": "the cell ends at its step timeout and is not retried; the collapse is a result"},
    {"id": "SR6", "rule": "the window's wall clock reaches its authorized length", "action": "end the window"},
    {"id": "SR7", "rule": "an observation that a prior stage's identity assumption no longer holds", "action": "stop"},
    {"id": "SRV", "rule": "free VRAM would fall below the 1,024 MiB reserve, or a configuration would allocate six x 262,144 positions", "action": "refuse the cell; the planner's refusal is the result"},
]

NUMERICAL = "numerical"


def cell(cid, group, title, change, pack, flags, threshold, stop="SR1", depends_on=None, **extra):
    c = {"id": cid, "group": group, "title": title, "change": change, "pack": pack, "flags": flags, "threshold": threshold,
         "stop": stop, "depends_on": depends_on or [], "status": "planned"}
    c.update(extra)
    return c


def build_cells() -> list[dict]:
    N = NUMERICAL
    cells = []
    add = cells.append
    add(cell("S1-01", N, "load and tensor provenance on R0", "engine U7 on R0 at the control flags; read the loaded-representation and section-hash lines",
             "R0", CTRL + ["--max-new", "64"], "token_identity", stop="SR2",
             checks=["loads without conversion", "section hashes equal the headers in LOCAL_PATCH_COMPATIBILITY.md", "baseline GPU memory read before load"]))
    add(cell("S1-02", N, "load, repr gate stored, on R0D", "pack R0D with --drafter dflash2; dflash2_repr_check requested=stored",
             "R0D", CTRL + ["--drafter", "dflash2", "--max-new", "64"], "dflash2_gate", stop="SR2", depends_on=["S1-01"],
             checks=["tools/wildfire/dflash2_repr_check.py --requested stored exits 0", "unknown representation rejected", "tensor provenance from the engine log"]))
    add(cell("S1-03", N, "full expert residency", "read the resident line on R0 at the control flags", "R0", CTRL + ["--max-new", "1"], "token_identity",
             stop="SR3", depends_on=["S1-01"], checks=["engine log holds `every expert is resident` (dflash2_repr_check.RESIDENT_LINE)", "10,240 experts resident"]))
    add(cell("S1-04", N, "prompt token identity and cut= behaviour", "firstlight ids prompts through the engine tokenizer path",
             "R0", CTRL + ["--max-new", "1"], "cut_behaviour", depends_on=["S1-01"], ids="results/firstlight/ids",
             checks=["server /tokenize ids equal tools/phoenix/qwen4_token_identity.py ids", "logged prompt token count equals the adapter's", "cut= value reported"]))
    add(cell("S1-05", N, "short deterministic generation", "two greedy runs per firstlight prompt", "R0", CTRL + ["--max-new", "64"], "token_identity",
             depends_on=["S1-04"], ids="results/firstlight/ids", checks=["two runs equal", "ids equal the stored CTRL ids or the first divergence is reported with logit margin"]))
    add(cell("S1-06", N, "forced-score agreement against CTRL", "tools/wildfire/logits_compare.py on fixed prompts, U7 against CTRL", "R0",
             CTRL + ["--max-new", "16", "--diag-logits", "${OUT}/logits.bin"], "forced_score", depends_on=["S1-05"]))
    add(cell("S1-07", N, "single session against batched", "same prompt alone then in a batch of 2 slots", "R0", CTRL + ["--max-running", "2"], "batch_vs_single",
             depends_on=["S1-05"], checks=["near ties reported with margins"]))
    add(cell("S1-08", N, "width-dependent agreement", "decode width 1 against MTP verify width 3 on the same ids", "R0", CTRL, "width_agreement", depends_on=["S1-06"]))
    add(cell("S1-09", N, "GDN recurrent state handling", "prefill chunk 256 against 1,024 on a prompt longer than one chunk", "R0",
             BASE + ["--spec", "2", "--prefill", "1024", "--kv", "fp16", "--max-new", "64"], "token_identity", depends_on=["S1-05"],
             checks=["ids equal across chunk sizes (GDN state carried across chunk boundaries)", "97c10413 / 8d0062af interaction"]))
    add(cell("S1-10", N, "slot reuse and sequence isolation", "request A, cancel, request B reusing the slot, then A again", "R0", CTRL + ["--max-running", "2"],
             "slot_isolation", depends_on=["S1-07"], checks=["960fd62c, c1509cb3, 9ce39b07, 57fe74ee are slot-restore fixes after the baseline; the baseline's behaviour is the result, not an assumption"]))
    add(cell("S1-11", N, "prefix-cache restoration", "same long prefix twice, second served from restored prefix", "R0", CTRL + ["--max-running", "2"], "token_identity",
             depends_on=["S1-10"]))
    add(cell("S1-12", N, "trailing-instruction retrieval", "instruction placed last after a long body, 8K", "R0", CTRL + ["--max-new", "64"], "retrieval_exact",
             depends_on=["S1-05"], context_tokens=8192))
    add(cell("S1-13", N, "tool definitions near the end of a long prompt", "tool definitions in the last 10% of an 8K prompt", "R0", CTRL + ["--max-new", "192"],
             "task_pass", depends_on=["S1-05"], context_tokens=8192, corpus="results/wildfire/firebreak/workloads/workloads.json"))
    add(cell("S1-14", N, "multi-pass reasoning", "reasoning on, two passes over the same context", "R0", CTRL + ["--max-new", "256"], "task_pass", depends_on=["S1-05"]))
    add(cell("S1-15", N, "speculative verification and rollback", "--spec-corrupt 3 against clean MTP and MTP-off at T=0, at least 100 prompts", "R0",
             CTRL + ["--spec-corrupt", "3", "--max-new", "64"], "mtp_exact", depends_on=["S1-05"], min_prompts=100))
    add(cell("S1-16", N, "DFlash2 output correctness", "R0D with --drafter dflash2, T=0 output against drafter-off", "R0D", CTRL + ["--drafter", "dflash2", "--max-new", "64"],
             "mtp_exact", depends_on=["S1-02", "S1-05"],
             checks=["acceptance is reported but NOT compared with the historical 89 to 90% (draft-keep rule changed in 0.7.0)", "tokens per window reported beside it"]))
    short = [("8K", 8192), ("16K", 16384), ("32K", 32768), ("64K", 65536)]
    prev = ["S1-05"]
    for label, n in short:
        cid = f"S1-17-{label}"
        add(cell(cid, N, f"#1540 scratch-overlap reproduction at {label}",
                 "older-pack scratch-overlap failure class of upstream issue #1540: prompt longer than the scratch layout at the context, R0 (older pack), not assumed fixed",
                 "R0", BASE + ["--spec", "2", "--prefill", "256", "--kv", "fp16", "--max-context", str(n), "--max-new", "32"], "overlap_repro",
                 depends_on=list(prev), context_tokens=n))
        prev = [cid]
    shorter_numerical = [c["id"] for c in cells]
    for label, n in [("128K", 131072), ("256K", 262144)]:
        add(cell(f"S1-17-{label}", N, f"#1540 scratch-overlap reproduction at {label}", "same as the shorter rungs; runs only when every shorter numerical cell passed",
                 "R0", BASE + ["--spec", "2", "--prefill", "256", "--kv", "nvfp4", "--max-context", str(n), "--max-new", "32"], "overlap_repro",
                 depends_on=list(shorter_numerical), context_tokens=n, gated="all shorter numerical cells pass", sessions=1))
        shorter_numerical = shorter_numerical + [f"S1-17-{label}"]
    ctx_ids = [c["id"] for c in cells if c["group"] == N]
    add(cell("S1-18", N, "retrieval diagnostics (synthetic needles)", "needle at depth, 8K and 32K; diagnostic only, never promotes", "R0", CTRL + ["--max-new", "64"],
             "retrieval_exact", depends_on=["S1-12"], promotes=False, corpus="tools/wildfire/task_eval.py retrieval tasks"))
    add(cell("S1-19", N, "coding-agent tasks from the firebreak workloads", "debugging, multi_file_edit, novel_code at 8K and 32K; graded by task_eval.py", "R0",
             CTRL + ["--max-new", "512"], "task_pass", depends_on=["S1-13", "S1-18"], corpus="results/wildfire/firebreak/workloads/workloads.json",
             promotes=True))
    add(cell("S1-20", N, "coding-agent tasks from the RATFIRE/FOXFIRE corpora", "blocked: corpus not found", "R0", [], "task_pass", depends_on=["S1-19"],
             status="blocked", blocked_reason=RATFIRE_BLOCK, promotes=True))
    ctx_ids = [c["id"] for c in cells if c["group"] == N and c["status"] != "blocked"]  # a blocked cell is reported, it cannot gate
    mem = [
        ("M-01", "baseline GPU memory", "S1-01"), ("M-02", "model load allocations", "S1-01"), ("M-03", "actual free VRAM after load", "S1-01"),
        ("M-04", "fixed runtime allocations", "S1-01"), ("M-05", "per-slot backing", "S1-07"), ("M-06", "NVFP4 cache allocation at two positions of one session", "S1-17-32K"),
        ("M-07", "pool granularity", "S1-17-32K"), ("M-08", "batch-window allocation", "S1-07"), ("M-09", "DFlash2 allocations", "S1-02"),
        ("M-10", "PLE residency", "S1-01"), ("M-11", "expert residency", "S1-03"),
    ]
    for cid, what, src in mem:
        add(cell(cid, "memory", what, "read-only observation inside the named cell; no extra engine launch", "R0D" if cid == "M-09" else "R0", [], "observe",
                 stop="SRV", depends_on=list(ctx_ids), observed_in=src, compare_with="docs/phoenix/CONTEXT_MEMORY_MODEL.md",
                 evidence="cudaMemGetInfo or nvidia-smi before load, after load and at the end, plus the engine's allocation lines"))
    mem_ids = [m[0] for m in mem]
    gate = ctx_ids + mem_ids
    acct = {"tool": "tools/wildfire/throughput_accounting.py", "basis": "server_decode_interval"}
    perf = [
        ("P-01", "native single-session decode", "R0", BASE + ["--spec", "0", "--prefill", "256", "--kv", "nvfp4", "--max-context", "8192"], {}),
        ("P-02", "MTP2 single-session decode", "R0", BASE + ["--spec", "2", "--prefill", "256", "--kv", "nvfp4", "--max-context", "8192"], {}),
        ("P-03", "stored BF16 DFlash2 decode", "R0D", BASE + ["--spec", "2", "--drafter", "dflash2", "--prefill", "256", "--kv", "nvfp4", "--max-context", "8192"],
         {"only_if": "S1-02 and S1-16 passed"}),
        ("P-04", "actual prefill chunk size", "R0", BASE + ["--spec", "2", "--prefill", "256", "--kv", "fp16"], {"observe": "chunk size the engine reports"}),
        ("P-05", "warmed 8K prefill", "R0", BASE + ["--spec", "2", "--prefill", "256", "--kv", "fp16", "--max-context", "8192"], {"warmup_runs": 1}),
        ("P-06", "warmed 32K prefill", "R0", BASE + ["--spec", "2", "--prefill", "256", "--kv", "fp16", "--max-context", "32768"], {"warmup_runs": 1}),
        ("P-07", "minimum free VRAM and dispatch families", "R0", [], {"observe": "min free VRAM over the window; dispatch families where observable"}),
        ("P-08", "upstream default prefill chunk 16,384 (separate labelled cell)", "R0",
         BASE + ["--spec", "2", "--prefill", "16384", "--kv", "fp16", "--max-context", "32768"],
         {"only_if": "free VRAM stays at or above the 1,024 MiB reserve and S1-09 passed at chunk 1,024 and 16,384 ids",
          "never_replaces": "the chunk-256 numerical control", "external_reference": "31,466 prefill tok/s is an external reference, not an expected R0D result"}),
    ]
    for cid, title, pack, flags, extra in perf:
        add(cell(cid, "performance", title, "one factor against the matched chunk-256 control", pack, flags, "smoke", stop="SRV", depends_on=list(gate),
                 label="smoke", accounting=acct, **extra))
    return cells


def sha_path(root: pathlib.Path, rel: str) -> dict:
    p = root / rel
    if p.is_file():
        return {"path": rel, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "bytes": p.stat().st_size}
    if p.is_dir():
        h = hashlib.sha256()
        files = sorted(f for f in p.rglob("*") if f.is_file())
        for f in files:
            h.update(f.relative_to(p).as_posix().encode() + b"\0" + hashlib.sha256(f.read_bytes()).digest())
        return {"path": rel, "sha256": h.hexdigest(), "files": len(files)}
    return {"path": rel, "sha256": "absent"}


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=True).encode() + b"\n"


def build_plan(root: pathlib.Path = ROOT) -> dict:
    plan = {
        "id": "ignition-stage1",
        "engine": ENGINE,
        "packs": PACKS,
        "toolchain": "CUDA 13.3 only; CUDA 13.5 is a later isolated plan",
        "inputs": {k: sha_path(root, v) for k, v in sorted(INPUTS.items())},
        "authorization": "none; this plan implies none and consumes none",
        "constraints": {"flightcheck_paths_touched": False, "pack_modified": False, "free_vram_guard": FREE_VRAM_GUARD,
                        "forbidden": {"sessions": 6, "context_per_session": 262144, "reason": "memory model deficit 2.34 to 2.69 GiB (CONTEXT_MEMORY_MODEL.md section 5)"}},
        "thresholds": THRESHOLDS,
        "stop_rules": STOP_RULES,
        "ordering": "numerical cells, then memory observations, then performance smoke; 128K and 256K only after every shorter numerical cell passes",
        "cells": build_cells(),
    }
    plan["plan_sha256"] = hashlib.sha256(canonical(plan)).hexdigest()
    return plan


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    out = pathlib.Path(a.out)
    if not out.is_absolute():
        out = root / out
    plan = build_plan(root)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(canonical(plan))
    print(f"{out} plan_sha256={plan['plan_sha256']} cells={len(plan['cells'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

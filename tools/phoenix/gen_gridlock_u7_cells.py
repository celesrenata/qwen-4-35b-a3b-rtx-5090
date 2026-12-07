#!/usr/bin/env python3
"""PHOENIX IGNITION GRIDLOCK U7 matrix (CPU only; data only, nothing here starts an engine, a server or touches a GPU).
Cells: KV {fp16, int8, nvfp4} x --max-context {8192, 16384} x sessions {1, 2}, speculation off, engine U7 (series.up07-r0d, CUDA 13.3) = 12 cells.
Every cell uses the workload of tools/wildfire/gen_gridlock_cells_h.py (agent_load `conc` pattern: sequence i sends decode prompt i and a 512-token budget at
every level, seed 20260101, --max-running 6 constant) so exactly one factor differs between paired cells. Accounting is throughput_accounting.py basis
`server_decode_interval` (gridlock_accounting.py reads the cell directory). Each cell records configured context (the --max-context flag) and asks for the
occupied context (usage.prompt_tokens + completion_tokens per request) so the two are never conflated. The engine facts of PHOENIX_QUALIFICATION_PLAN.md
section 6 step 2 are listed per cell as observe-only log extractions.
FLIGHTCHECK A3 results are read (never written) through read_a3_results() from the directory in env FLIGHTCHECK_A3_RESULTS; absent => 'not yet available'.
  gen_gridlock_u7_cells.py [--out results/phoenix/ignition/gridlock-u7-cells.json] [--root DIR]
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_f_cells as gf  # noqa: E402

DEFAULT_OUT = "results/phoenix/ignition/gridlock-u7-cells.json"
KVS = ("fp16", "int8", "nvfp4")
CONTEXTS = (8192, 16384)
SESSIONS = (1, 2)
FACTORS = ("kv", "max_context", "sessions")
MAX_RUNNING, SEED, REPEATS = 6, 20260101, 3          # --max-running and the workload seed are those of Campaign H (gen_gridlock_cells_h.CONC_*, SEED); constant across all cells
OVERLAP_MIN = 0.80                                    # gen_gridlock_cells_h.OVERLAP_MIN
BASIS = "server_decode_interval"                      # throughput_accounting.BASES
A3_ENV = "FLIGHTCHECK_A3_RESULTS"
# What the engine says about the path it took (observe-only; extracted from server.stdout after the cell). Section 6 step 2 of PHOENIX_QUALIFICATION_PLAN.md.
ENGINE_FACTS = [
    {"id": "turns", "what": "whether the slots take turns (kv_has_batch_kernels false). The baseline prints no line for it [V, GRIDLOCK_SOURCE_ANALYSIS.md section 1]: derive it from the selector "
                            "(Q4/cli/kv_batch.hpp:10, serve/verify.cpp:181) and from the scheduler events when a follow-up cell enables them; absence of a line is not evidence of batching.",
     "source": "selector + sched events (patch 0022, BASALT_QWEN4_SCHED_EVENTS, follow-up cell only)"},
    {"id": "solo_window_warnings", "what": "lines matching `slot <N>'s solo windows` (serve/qfn_solo.cpp:41)", "source": "server.stdout", "pattern": r"slot \d+'s solo windows"},
    {"id": "expert_cache_shrink", "what": "expert-cache shrink or `would take experts out of VRAM` lines made by graph_room (serve/kv.cpp:439-470)", "source": "server.stdout",
     "pattern": r"(shrink|would take experts out of VRAM)"},
    {"id": "residency", "what": "the residency lines (`100% VRAM resident: zero-doorbell graph`, the device-planned-tail line)", "source": "server.stdout", "pattern": r"(VRAM resident|zero-doorbell|device-planned)"},
    {"id": "pool", "what": "the planner's slot count and KV pool lines when below --max-running", "source": "server.stdout", "pattern": r"(slots|pool)"},
]
FOLLOW_UP_IF_COLLAPSE = {"env": {"BASALT_QWEN4_SCHED_EVENTS": "<RUNROOT>/<cell>/sched.jsonl", "BASALT_QWEN4_SCHED_CATEGORIES": "iter,rows,graph,state,prefill,sync,kpath"},
                         "rule": "a separate, labelled cell after the matched cells (it is instrumented, so never a throughput cell); only if a 2-session cell collapses (PHOENIX_QUALIFICATION_PLAN.md section 6 step 2)"}


def cell_id(kv: str, ctx: int, n: int) -> str:
    return f"u7-{kv}-{ctx // 1024}k-n{n}"


def server_argv(kv: str, ctx: int) -> list[str]:
    """gen_f_cells.server_command for arm s0 (speculation off); the engine variable is U7's FOXFIRE_ENGINE_BIN, not Campaign F's _UP."""
    return [x.replace("${FOXFIRE_ENGINE_BIN_UP}", "${FOXFIRE_ENGINE_BIN}") for x in gf.server_command("s0", ctx, kv, None, MAX_RUNNING)]


def build_cell(kv: str, ctx: int, n: int) -> dict:
    cid = f"{gf.RUNROOT}/{cell_id(kv, ctx, n)}"
    argv = ["${FOXFIRE_PY}", "tools/wildfire/agent_load.py", "--base-url", f"http://127.0.0.1:{gf.PORT}", "--out", cid, "--burst", "conc", "--levels", str(n),
            "--repeats", str(REPEATS), "--seed", str(SEED), "--workloads", gf.WL, "--"] + server_argv(kv, ctx)
    return {
        "id": cell_id(kv, ctx, n), "plan": "U7-GRIDLOCK", "kind": "gridlock-concurrency", "engine": "U7", "mode": "serve", "argv": argv, "env": {},
        "factors": {"kv": kv, "max_context": ctx, "sessions": n},
        "constants": {"spec": 0, "drafter": None, "max_running": MAX_RUNNING, "prefill_chunk": 256, "vram_reserve_mib": 1024, "seed": SEED, "repeats": REPEATS,
                      "workload": "agent_load conc pattern: sequence i sends decode prompt i and a 512-token budget at every level (same as gen_gridlock_cells_h.py)",
                      "instrumentation": "off (no BASALT_QWEN4_SCHED_* variable): the uninstrumented throughput control"},
        "context_record": {"configured": ctx, "configured_flag": "--max-context",
                           "occupied": "usage.prompt_tokens + completion_tokens per request (requests.json); report configured / occupied, never one for the other"},
        "accounting": {"basis": BASIS, "module": "tools/wildfire/throughput_accounting.py", "analyzer": "tools/wildfire/gridlock_accounting.py --cell <cell dir>",
                       "overlap_min": OVERLAP_MIN, "gate": "decode-overlap: every burst of level >= 2 has overlap >= 0.80; level 1 has no overlap gate"},
        "engine_facts": ENGINE_FACTS,
        "label": "observe-only mechanism and throughput measurement; a cell does not by itself establish the cause of the historical collapse",
    }


def pairs(cells: list[dict]) -> list[dict]:
    """Every pair of cells that differs in exactly one factor, with that factor named."""
    out = []
    for i, a in enumerate(cells):
        for b in cells[i + 1:]:
            diff = [f for f in FACTORS if a["factors"][f] != b["factors"][f]]
            if len(diff) == 1:
                out.append({"a": a["id"], "b": b["id"], "factor": diff[0]})
    return out


def build_plan() -> dict:
    cells = [build_cell(kv, ctx, n) for kv in KVS for ctx in CONTEXTS for n in SESSIONS]
    plan = {
        "schema": "phoenix-gridlock-u7-cells-1", "engine": {"id": "U7", "series": "patches/basalt/series.up07-r0d", "upstream": "a8c99e072946458da9744423202cb2d3795cefa9", "cuda": "13.3"},
        "factors": {"kv": list(KVS), "max_context": list(CONTEXTS), "sessions": list(SESSIONS)}, "cells": cells, "pairs": pairs(cells),
        "order_note": "PHOENIX_QUALIFICATION_PLAN.md section 6 order 1: the 2-session cells first; the 1-session cells give each pair its single-stream reference",
        "mechanism_note": "kv_has_batch_kernels is a mechanism read from source at a8c99e07 (docs/phoenix/IGNITION_GRIDLOCK_U7_PLAN.md), not proof of the cause of the historical 312 -> 81 tok/s collapse.",
        "flightcheck_a3": {"env": A3_ENV, "reader": "read_a3_results", "writes": "never"},
    }
    body = json.dumps(plan, sort_keys=True, separators=(",", ":"))
    plan["plan_sha256"] = hashlib.sha256(body.encode()).hexdigest()
    return plan


def read_a3_results(env: dict | None = None) -> dict:
    """Read-only view of FLIGHTCHECK's A3 results. Unset or missing directory => status 'not yet available'. Never creates, writes or modifies anything there."""
    path = (env if env is not None else os.environ).get(A3_ENV)
    if not path:
        return {"status": "not yet available", "reason": f"{A3_ENV} is not set"}
    p = pathlib.Path(path)
    if not p.is_dir():
        return {"status": "not yet available", "reason": f"{path} is not a directory", "path": path}
    files = sorted(f for f in p.rglob("*") if f.is_file())
    if not files:
        return {"status": "not yet available", "reason": f"{path} has no files", "path": path}
    entries, docs = [], {}
    for f in files:
        rel = str(f.relative_to(p))
        entries.append({"file": rel, "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "bytes": f.stat().st_size})
        if f.suffix == ".json":
            try:
                docs[rel] = json.loads(f.read_text())
            except ValueError:
                docs[rel] = None
    return {"status": "available", "path": path, "files": entries, "json": docs}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    plan = build_plan()
    out = pathlib.Path(a.root) / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(plan, indent=1, sort_keys=True) + "\n")
    a3 = read_a3_results()
    print(f"{len(plan['cells'])} cells, {len(plan['pairs'])} single-factor pairs, plan_sha256 {plan['plan_sha256']}; FLIGHTCHECK A3: {a3['status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

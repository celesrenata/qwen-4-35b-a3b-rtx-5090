#!/usr/bin/env python3
"""OVERDRIVE prefill qualification matrix and NVFP4 allocation points, as data (CPU only; the files are plans and run nothing).
Prefill matrix: chunk sizes 256, 1024, 2048, 4096, 8192 and the engine's automatic choice (no --prefill flag value is invented for `auto`: the cell is
marked unscheduled until the flag spelling is read from `--list-flags` on the host), on prompts of the held-out workloads of prepare_prompts_v2.py
(reasoning, structured, tool_call; coding is the tuning workload of Campaign R). Metrics are the ones the engine report and nsys already provide.
Allocation points: `--max-context` 8192, 32768 and 65536 for NVFP4 KV, with the modelled bytes of tools/quantize/kv_alloc.py next to them. The model
is source-derived; a measurement exists only after Campaign O step kv_* ran and tools/wildfire/kv_measure.py parsed it. The indexer-versus-main split
is NOT measured (the engine log reports main and draft totals only).
    python3 tools/wildfire/prefill_matrix.py [--write]     (writes results/wildfire/overdrive/prefill-matrix.json and nvfp4-allocation-plan.json)"""
from __future__ import annotations
import json
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from quantize import kv_alloc as ka  # noqa: E402
OUT_DIR = ROOT / "results" / "wildfire" / "overdrive"
IDS = "results/wildfire/ids"
CHUNKS = (256, 1024, 2048, 4096, 8192)
HELD_OUT = ("reasoning", "structured", "tool_call")
LENGTHS = {"8K": 8192, "32K": 32768}
CAPACITIES = (8192, 32768, 65536)
METRICS = ["prefill ms and tok/s (engine report)", "time to first token", "peak whole-card GPU MiB (0.5 s samples)", "GPU clocks, power, temperature (baseline_harness)",
           "generated ids versus the c256 cell of the same prompt (first divergence position)", "D2H bytes and copy count (nsys cells only)",
           "prompt-expert path kernel names (nsys cells only; log lines are not evidence)"]
def prompt_tokens(workload: str, length: str) -> int:
    p = ROOT / IDS / f"{workload}_{length}.txt"
    return len(p.read_text().strip().split(",")) if p.exists() else 0
def prefill_matrix() -> dict:
    cells = []
    for w in HELD_OUT:
        for length in LENGTHS:
            n = prompt_tokens(w, length)
            for c in CHUNKS:
                cells.append({"id": f"pq_{w}_{length}_c{c}", "workload": w, "length": length, "prompt_tokens": n, "chunk": c, "min_chunks_ok": n >= 3 * c,
                              "reference_cell": f"pq_{w}_{length}_c256"})
    return {"chunks": list(CHUNKS), "auto": {"scheduled": False, "reason": "the flag spelling for the automatic chunk is not recorded in this repository; read `basalt --list-flags` on the host first"},
            "held_out_workloads": list(HELD_OUT), "metrics": METRICS, "cells": cells,
            "note": "Campaign O O-08 schedules a subset by budget; cells with min_chunks_ok false are not measured (a prompt shorter than three chunks says nothing about chunking)"}
def allocation_plan() -> dict:
    rows = []
    for fmt in ("fp16", "nvfp4"):
        for cap in CAPACITIES:
            a = ka.allocation(fmt, cap, slots=1)
            rows.append({"fmt": fmt, "capacity": cap, "modelled_total_bytes": a.derived_total, "label": "source-derived model, not measured",
                         "step": f"kv_{fmt}_{cap}", "scheduled": fmt == "nvfp4" or cap == 32768})
    return {"points": rows, "measure_with": "python3 tools/wildfire/kv_measure.py RUN_DIR (steps kv_<fmt>_<capacity>.stderr, fl_step layout)",
            "unmeasured": ["indexer keys versus main KV separation (engine log reports one main total)", "fp16 at 8K and 64K (not scheduled)"],
            "risk": "65536 is the first capacity above any measured peak (32K fp16: 22.4 GB of a 31.7 GB limit); an allocation failure ends the window, so the step is the last step of the last plan"}
def main(argv=None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    docs = {"prefill-matrix.json": prefill_matrix(), "nvfp4-allocation-plan.json": allocation_plan()}
    if "--write" in args:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        for name, d in docs.items():
            (OUT_DIR / name).write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    else:
        sys.stdout.write(json.dumps(docs, indent=1, sort_keys=True) + "\n")
    return 0
if __name__ == "__main__":
    sys.exit(main())

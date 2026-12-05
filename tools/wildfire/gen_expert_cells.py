#!/usr/bin/env python3
"""FEAT-008: the routing file and the one GPU cell of the end-to-end expert benchmark (CPU only; nothing here runs the harness).
  gen_expert_cells.py [--check]   writes results/wildfire/overdrive2/expert-routing.txt (+ .json sidecar) and expert-cells.json; --check fails if either differs
The cell is staged by FEAT-009 under its own authorization; est_s and worst_s are assumptions (nothing was run)."""
import hashlib
import json
import pathlib
import subprocess
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from expert_e2e import routing  # noqa: E402
OUT = ROOT / "results" / "wildfire" / "overdrive2"
ROUTING = OUT / "expert-routing.txt"
CELLS = OUT / "expert-cells.json"
PROFILE = "results/firstlight/expert-profile-qwen4exp-40x256.prof"
LAYER, SEED, ZIPF_S = 20, 1, 1.0
def routing_texts():
    """The routing file and sidecar text, generated through the module's own CLI path (so the committed bytes are what `gen-routing` writes)."""
    tmp = OUT / ".expert-routing.tmp"
    subprocess.run([sys.executable, "-m", "expert_e2e", "gen-routing", "--out", str(tmp), "--profile", str(ROOT / PROFILE), "--seed", str(SEED),
                    "--zipf-s", str(ZIPF_S), "--layer", str(LAYER)], cwd=HERE, check=True)
    side = pathlib.Path(str(tmp) + ".json")
    out = tmp.read_text(), side.read_text()
    tmp.unlink()
    side.unlink()
    return out
def build():
    text, side = routing_texts()
    side_doc = json.loads(side)
    side_doc["profile"]["path"] = PROFILE
    side_doc["routing_sha256"] = hashlib.sha256(text.encode()).hexdigest()
    side_doc["note"] = ("uniform and zipf are ASSUMED occupancy distributions; the profile file is a plain index-order ranking (identity_order true), so profile_rank "
                        "adds no information about real routing. A measured source exists only after an engine run with BASALT_QWEN4_ROUTE_OCC=2 (patch 0007); "
                        "regenerate with --occ-log to add an occupancy_log source.")
    cell = {
        "id": "o2-expert-e2e", "feat": "FEAT-008", "engine_key": "E2E", "mode": "bench",
        "argv": ["${FOXFIRE_E2E_BIN}", "--pack", "${FOXFIRE_PACK}", "--routing", "results/wildfire/overdrive2/expert-routing.txt",
                 "--out-json", "${FOXFIRE_RUN_ROOT}/o2-expert-e2e/expert_e2e.json", "--out-dir", "${FOXFIRE_RUN_ROOT}/o2-expert-e2e",
                 "--layer", str(LAYER), "--reps", "100", "--warmup", "20", "--seed", "1", "--graph"],
        "inputs": ["results/wildfire/overdrive2/expert-routing.txt", PROFILE],
        "est_s": 150, "worst_s": 600,
        "limit_derivation": ("assumption, nothing was run: 21 cases x 4 arms x about 175 launches of the whole path (warmup 20, 100 timed, 50 staged, 1 output) at a "
                             "few hundred microseconds to a few milliseconds each is under two minutes, plus reading 453 MB of one layer's blobs from the pack, "
                             "the MMQ tile loads and the graph captures; worst_s allows 4x"),
        "evidence_class": "qualified performance",
        "assertions": [
            "exit 0; the JSON validates against foxfire.expert_e2e.v1 (python -m expert_e2e report, tools/wildfire/expert_e2e/results.py)",
            "every case has a latency_us median for each arm that ran; arm 2 is absent only if mmq_available is false",
            "outputs of arms 1 to 4 are finite and compared with the float64 reference of the NVFP4 format (`report --pack --routing`); a non-finite output fails the arm",
            "the pack file is opened read-only; its SHA-256 before and after is 6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa",
        ],
        "acceptance": [
            "PASS: complete JSON, the crossover table (M versus whole-path latency per arm and per routing source) and per-arm error against float64 are produced",
            "the small-batch candidate (arm 4) is a candidate only if its error against float64 is no worse than arm 3's at the same cases and it is faster than arm 1 at some M of the table",
            "occupancy conclusions use the occupancy_log source only; uniform, zipf and profile_rank cases are assumptions and are reported as such",
        ],
        "evidence_notes": ("latency: qualified performance, a bench of isolated expert launches (not a decode or prefill rate of the engine); error against float64: measured "
                           "numerical correctness; arm paths: engine kernels for arms 1 to 3, harness kernels for arm 4 and for the plan and accumulate steps"),
        "env_notes": "FOXFIRE_E2E_BIN is bin/qwen4exp_expert_e2e_bench of the E2E store path (identities.json engines.E2E); the cell runs on GPU 0 of a window under its own authorization",
    }
    doc = {"schema": 1, "feat": "FEAT-008", "run": "never run by this tool; one independently authorized GPU cell staged by FEAT-009. No GPU use on this host.",
           "routing": {"file": "results/wildfire/overdrive2/expert-routing.txt", "sha256": side_doc["routing_sha256"]}, "cells": [cell]}
    return text, json.dumps(side_doc, indent=1) + "\n", json.dumps(doc, indent=1) + "\n"
def main(argv):
    text, side, cells = build()
    files = {ROUTING: text, pathlib.Path(str(ROUTING) + ".json"): side, CELLS: cells}
    if "--check" in argv:
        bad = [str(p) for p, t in files.items() if not p.exists() or p.read_text() != t]
        if bad:
            print("drift:", ", ".join(bad))
            return 1
        return 0
    for p, t in files.items():
        p.write_text(t)
    return 0
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

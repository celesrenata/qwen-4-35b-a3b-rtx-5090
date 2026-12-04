#!/usr/bin/env python3
"""Generate recipes/foxfire/wildfire/wf-06-cuda133-vs-135.yaml: the controlled toolchain A/B, CUDA 13.3 engine (control, 2a4a5a79) against the CUDA 13.5 build
of the same source (86a4db34). Deterministic; the spec is a plan for its own scoped authorization and is never run by this repository's tests.
Same R0-Basalt pack (6dd4272a), same prompt ids (results/firstlight/ids/greedy_short.txt), profile and flags as FL-01 (gen_specs.COMMON, --max-new 64,
greedy). Arm order ABBA (A=13.3 control, B=13.5), every arm a fresh process, so slow drift in clocks or thermals averages out instead of loading onto one arm.
The generated token ids must be identical across all four runs (tools/wildfire/ab_compare.py checks it); decode tok/s and time to first token per arm come from
the engine's own report lines. The A/B changes the whole toolchain at once (nvcc, cuBLAS, CCCL, nvrtc, cudart; docs/CUDA135_STATIC_AUDIT.md): a difference is a toolchain
difference, never attributed to one component."""
from __future__ import annotations
import pathlib
import sys
import yaml
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "firstlight"))
import gen_specs as gs  # noqa: E402
EID = "wf-06-cuda133-vs-135"
ORDER = (("A1", "A"), ("B1", "B"), ("B2", "B"), ("A2", "A"))
BIN = {"A": "${FOXFIRE_ENGINE_BIN}", "B": "${FOXFIRE_ENGINE_BIN_135}"}
STEP_S = 300
EXTRA_VARIABLES = ["FOXFIRE_ENGINE_BIN_135", "FOXFIRE_ENGINE_ROOT_135", "FOXFIRE_CLOSURE_MANIFEST_135"]
def arm_step(label: str, arm: str) -> dict:
    st = gs.step(f"greedy_{label}", EID, gs.COMMON + ["--max-new", "64"], f"{gs.IDS}/greedy_short.txt", STEP_S)
    if arm == "B":
        st["argv"] = [BIN["B"] if a == BIN["A"] else a for a in st["argv"]]
    return st
def build() -> dict:
    ver = lambda arm: {"id": f"version_{arm}", "argv": [BIN[arm], "--version"], "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True, "timeout_s": 60}
    steps = [ver("A"), ver("B")] + [arm_step(label, arm) for label, arm in ORDER]
    spec = gs.base(EID, "Toolchain A/B: the CUDA 13.3 control engine (A) against the CUDA 13.5 build of the same source (B), same pack, prompt, flags and profile as FL-01, "
                   "order ABBA, fresh process per arm, greedy token ids compared between arms", 0.5, steps,
                   [{"kind": "file", "path": f"{gs.IDS}/greedy_short.txt"}, {"kind": "tree", "path": "${FOXFIRE_ENGINE_ROOT_135}"},
                    {"kind": "file", "path": "${FOXFIRE_CLOSURE_MANIFEST_135}"}, {"kind": "file", "path": "tools/wildfire/ab_compare.py"}],
                   ["every step exits 0 and the 13.5 closure manifest records bin SHA-256 86a4db349a6b9a650c88dc98c7e1a240e949fc3688cb8b2ecd44eafdb9b74c75",
                    "the generated token ids of A1, B1, B2 and A2 are identical (tools/wildfire/ab_compare.py); a difference is a finding, not a pass",
                    "decode tok/s and time to first token are reported per arm run with the ABBA means; the A/B is a toolchain A/B (nvcc, cuBLAS, CCCL, cudart, nvrtc all differ)",
                    "the 13.3 arm is the control; nothing about its engine, pack or flags differs from FL-01"])
    spec["variables"] = list(spec["variables"]) + EXTRA_VARIABLES
    spec["run_dir"] = f"{gs.RUN}/executor"
    spec["ledger"] = "docs/QUANTIZATION_EXECUTION_LEDGER.md"
    return spec
def main() -> None:
    out = ROOT / "recipes" / "foxfire" / "wildfire"
    out.mkdir(parents=True, exist_ok=True)
    head = ("# WILDFIRE experiment (prepared only, never run by tests). Needs its own scoped authorization for its exact frozen plan.\n"
            "# A = CUDA 13.3 control (FOXFIRE_ENGINE_BIN, 2a4a5a79). B = CUDA 13.5 (FOXFIRE_ENGINE_BIN_135, 86a4db34, closure staged from the foxfire/cuda-13.5-candidate output).\n"
            "# Prerequisite: the 13.5 closure must be staged (docs/CUDA135_STATIC_AUDIT.md, section Runtime A/B) before the plan can be frozen.\n")
    (out / f"{EID}.yaml").write_text(head + yaml.safe_dump(build(), sort_keys=False, width=200))
    print("wrote", EID)
if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Generate recipes/foxfire/wildfire/wf-07-fp4-dispatch-candidate.yaml and the prompt-id slices it reads (results/wildfire/ids/).
Deterministic. The spec is a plan for its own scoped authorization; it is never run by this repository's tests.

Experiment: prompt prefill of 512, 1024, 2048 and 4096 tokens (L+1-token prefixes of the FIRST LIGHT ramp prompt: the engine batches n_prompt-1 tokens, load/prefill.cpp:34) with one chunk per prompt
(--prefill L), generating one token, on the FP4 dispatch candidate engine (`.#basalt-fp4-candidate`). Each length runs twice:
policy "default" (BASALT_QWEN4_FP4_PREFILL_MIN_TOKENS unset: 1024, the control rule) and policy "fp4_16" (the variable set to 16).
At L >= 1024 both policies take the native FP4 kernels; at L = 512 only fp4_16 does. FIRST LIGHT's `--prefill 256` never could.
The first generated token of each pair is compared (activation precision changes the numerics), and wall time and GPU samples
come from fl_step.py. The M-sweep kernel microbenchmark is listed in tools/wildfire/fp4_microbench_spec.json (harness built: tools/wildfire/microbench/fp4_microbench.cu, not a step of this plan)."""
from __future__ import annotations
import json
import pathlib
import sys
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "firstlight"))
import gen_specs as gs  # noqa: E402

LENGTHS = (512, 1024, 2048, 4096)
POLICIES = {"default": None, "fp4_16": "16"}
ENVVAR = "BASALT_QWEN4_FP4_PREFILL_MIN_TOKENS"
IDS = "results/wildfire/ids"
SRC_IDS = ROOT / "results/firstlight/ids/ramp_4096.txt"
EID = "wf-07-fp4-dispatch-candidate"
EXPECT = ["fused flat NVFP4", "prompt experts", "NVFP4|nvfp4", "experts live in VRAM", "session is up"]


def gen_ids() -> None:
    ids = SRC_IDS.read_text().strip().split(",")
    d = ROOT / IDS
    d.mkdir(parents=True, exist_ok=True)
    for n in LENGTHS:
        (d / f"ramp_{n}.txt").write_text(",".join(ids[:n + 1]) + "\n")


def prefill_step(length: int, policy: str) -> dict:
    gs.EXP = EXPECT                                           # this spec's dispatch evidence patterns, not FIRST LIGHT's
    name = f"prefill_{length}_{policy}"
    st = gs.step(name, EID, ["--max-context", "8192", "--kv", "fp16", "--spec", "0", "--prefill", str(length), "--greedy", "--gpu", "0",
                             "--vram-reserve-mib", "1024", "--expert-profile", gs.PROFILE, "--eos-ids", "248046,248044", "--max-new", "1"],
                f"{IDS}/ramp_{length}.txt", 420)
    if POLICIES[policy] is not None:
        st["env"][ENVVAR] = POLICIES[policy]
    return st


def build() -> dict:
    steps = [{"id": "version", "argv": ["${FOXFIRE_ENGINE_BIN}", "--version"], "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True, "timeout_s": 60}]
    for n in LENGTHS:
        for p in POLICIES:
            steps.append(prefill_step(n, p))
    spec = gs.base(EID, "Native FP4 prompt-expert dispatch: prefill of 512 to 4096 tokens in one chunk, default threshold (1024) versus "
                   f"{ENVVAR}=16, on the FP4 candidate engine; one generated token per run", 1.0, steps,
                   [{"kind": "file", "path": f"{IDS}/ramp_{n}.txt"} for n in LENGTHS] + [{"kind": "file", "path": "tools/wildfire/fp4_microbench_spec.json"}],
                   ["every step exits 0; the candidate engine's drvPath is recorded by the staged closure manifest",
                    "the first generated token id of prefill_L_default and prefill_L_fp4_16 is reported for every L (numerical effect of NVFP4 activations)",
                    "the stderr of each step shows which prompt-expert path ran (the fused flat NVFP4 line appears only on the FP4 path)",
                    "prefill wall time per length and policy is reported as measured, never as production throughput of a profiled run"])
    spec["run_dir"] = f"{gs.RUN}/executor"
    spec["ledger"] = "docs/QUANTIZATION_EXECUTION_LEDGER.md"
    return spec


def main() -> None:
    gen_ids()
    out = ROOT / "recipes" / "foxfire" / "wildfire"
    out.mkdir(parents=True, exist_ok=True)
    head = ("# WILDFIRE experiment (prepared only, never run by tests). Needs its own scoped authorization for its exact frozen plan.\n"
            "# Engine: .#basalt-fp4-candidate. Control engine (CUDA 13.3, 2a4a5a79) is not touched.\n")
    (out / f"{EID}.yaml").write_text(head + yaml.safe_dump(build(), sort_keys=False, width=200))
    print("wrote", EID)


if __name__ == "__main__":
    main()

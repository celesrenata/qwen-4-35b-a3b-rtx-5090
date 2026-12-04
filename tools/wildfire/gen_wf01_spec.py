#!/usr/bin/env python3
"""Generate recipes/foxfire/wildfire/wf-01-fl04-v2.yaml: FL-04 completed as a NEW identity (the FIRST LIGHT spec fl-04-kv-allocation-rollback is untouched).
Part 1, allocation sweep: for each KV format (fp16, nvfp4) and capacity (4K, 8K, 16K, 32K, 64K) one engine load that generates one token. Prompt: the short
FIRST LIGHT greedy prompt, so only the capacity changes between runs. tools/wildfire/kv_measure.py parses each step's allocation lines and fits
bytes = fixed + marginal * tokens per component and per format. The footprint is the whole-device nvidia-smi delta of fl_step.py's samples (valid while
the maintenance window leaves the engine the only GPU process); "unaccounted" is that delta minus the logged states, verify buffers and expert cache.
Part 2, forced-rejection correctness (tools/wildfire/rollback_check.py): the 4,096-token ramp prompt at 32K nvfp4, 64 greedy tokens, five runs:
  rb_off          --spec 0, speculation off: the reference token ids
  rb_on           --spec 2, clean MTP
  rb_forced_3     --spec 2 --spec-corrupt 3: every 3rd draft token is replaced with a wrong one (load/decode.cpp:271; flags.cpp:63)
  rb_forced_1     --spec 2 --spec-corrupt 1: every draft token wrong, so every window rolls back
  rb_rerun        rb_forced_3 again: a repeat after the rollbacks above must reproduce it
Deterministic. The spec is a plan for its own scoped authorization; this repository's tests only freeze it on the CPU."""
from __future__ import annotations
import pathlib
import sys
import yaml
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "firstlight"))
import gen_specs as gs  # noqa: E402
EID = "wf-01-fl04-v2"
FORMATS = ("fp16", "nvfp4")
CAPACITIES = (4096, 8192, 16384, 32768, 65536)
KV_PROMPT = f"{gs.IDS}/greedy_short.txt"
RB_PROMPT = f"{gs.IDS}/ramp_4096.txt"
RB_CTX = 32768
RUN = "wf-01"
def kv_step(fmt: str, cap: int) -> dict:
    args = ["--max-context", str(cap), "--spec", "2", "--prefill", "256", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--kv", fmt,
            "--expert-profile", gs.PROFILE, "--eos-ids", "248046,248044", "--max-new", "1"]
    return gs.step(f"kv_{fmt}_{cap}", RUN, args, KV_PROMPT, 600)
def rb_step(name: str, spec: int, corrupt: int | None) -> dict:
    args = ["--max-context", str(RB_CTX), "--spec", str(spec), "--prefill", "256", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--kv", "nvfp4",
            "--expert-profile", gs.PROFILE, "--eos-ids", "248046,248044", "--max-new", "64"]
    if corrupt:
        args += ["--spec-corrupt", str(corrupt)]
    return gs.step(name, RUN, args, RB_PROMPT, 1200)
ROLLBACK_STEPS = (("rb_off", 0, None), ("rb_on", 2, None), ("rb_forced_3", 2, 3), ("rb_forced_1", 2, 1), ("rb_rerun", 2, 3))
def build() -> dict:
    version = {"id": "version", "argv": ["${FOXFIRE_ENGINE_BIN}", "--version"], "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True, "timeout_s": 60}
    steps = [version] + [kv_step(f, c) for c in CAPACITIES for f in FORMATS] + [rb_step(*r) for r in ROLLBACK_STEPS]
    extra = [{"kind": "file", "path": p} for p in (KV_PROMPT, RB_PROMPT, "tools/wildfire/kv_measure.py", "tools/wildfire/rollback_check.py", "tools/quantize/kv_alloc.py")]
    spec = gs.base(EID, "FL-04 v2: KV allocation at 4K to 64K capacity for fp16 and nvfp4 (fixed versus marginal bytes by least squares per component), then forced draft rejection "
                   "(--spec-corrupt) against a speculation-off reference and a repeat after rollback", 2.0, steps, extra,
                   ["every engine step exits 0",
                    "kv_measure.py yields a fit with status `fit` (5 capacities) for main_bytes and draft_bytes of both formats, with marginal bytes per position set against docs/KV_ALLOCATION_MODEL.md",
                    "the load-line cell count equals the requested capacity in every sweep step",
                    "expert-cache slots per capacity are reported (KV allocation displaces expert slots)",
                    "rollback_check.py: rb_off, rb_on, rb_forced_3, rb_forced_1 and rb_rerun output ids are compared; the first divergence position is reported for any difference, and the forced runs must show fewer accepted drafts than rb_on",
                    "no number from this run is a production throughput figure"])
    spec["run_dir"] = f"{gs.RUN}/executor"
    spec["ledger"] = "docs/QUANTIZATION_EXECUTION_LEDGER.md"
    return spec
def main() -> None:
    out = ROOT / "recipes" / "foxfire" / "wildfire"
    out.mkdir(parents=True, exist_ok=True)
    head = ("# WILDFIRE experiment (prepared only, never run by tests). Needs its own scoped authorization for its exact frozen plan.\n"
            "# Engine: the control engine (CUDA 13.3, 2a4a5a79). FIRST LIGHT's fl-04-kv-allocation-rollback is not edited.\n")
    (out / f"{EID}.yaml").write_text(head + yaml.safe_dump(build(), sort_keys=False, width=200))
    print("wrote", EID)
if __name__ == "__main__":
    main()

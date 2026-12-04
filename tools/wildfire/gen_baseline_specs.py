#!/usr/bin/env python3
"""Generate recipes/foxfire/wildfire/wf-03-baseline-unprofiled.yaml (WS-D) and results/wildfire/wf03_precheck.json. Deterministic; CPU only.
The spec is a plan for its own scoped authorization; this repository's tests freeze it and never run it. The control engine
(CUDA 13.3, 2a4a5a79) runs it with FIRST LIGHT's flags (--spec 2, --prefill 256, --kv fp16, greedy), so every number is comparable to FL-01.

Steps, in order (every engine step goes through tools/wildfire/baseline_harness.py `run`: fl_step.py plus power, clocks, temperature and host RSS):
  load / cold / warm      one-token loads of the 1K prompt: warm (default; the pack is in the page cache) and cold (posix_fadvise DONTNEED on the pack file only)
  fixed_*                 FIXED LENGTH: no --eos-ids, so the engine does not stop at EOS and every run generates exactly --max-new tokens (flags.cpp: stop_eos is
                          set only by --eos-ids; cli/options.cpp). Performance numbers come from these. coding at every length; the other workloads at 8K and 32K
  natural_*               NATURAL EOS: --eos-ids 248046,248044, up to the reserve in tokens; behaviour (does the answer end, is the output well formed), not throughput
  depth_*                 speculation depth at 8K coding: --spec 2,3,4,6,8 with prompt lookup on (default; the verifier is spec+2 wide, capped at 8) and
                          --suffix-draft 0 (MTP only) at --spec 2,4,6. The engine takes --spec >= 2 in generate mode (load/model.cpp:67); 0 and 1 exist only for the server
  fixed_coding_128K/256K  CONDITIONAL: each runs behind the allocation-safety precheck (tools/wildfire/baseline_harness.py), calibrated on the measured
                          peak of fixed_coding_32K of the same run; a failed precheck prints a `skipped` measurement and the engine never starts
Step timeouts are worst cases: 300 s plus the prompt at 100 tokens/s (FL-01 prefilled 32 tokens at 60 tokens/s including first-use cost; no long-prompt rate has been measured).
"""
from __future__ import annotations
import json
import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "firstlight"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import baseline_harness as bh  # noqa: E402
import gen_specs as gs  # noqa: E402
import prepare_prompts_v2 as pv2  # noqa: E402

EID = "wf-03-baseline-unprofiled"
RUN_DIR = "wf-03"
IDS = "results/wildfire/ids"
EXPECT = ["experts live in VRAM", "R4 hit path ON", "token graph hit path", "session is up", "PCIe probe"]
HARNESS = "tools/wildfire/baseline_harness.py"
FL01_PEAK_MIB, FL01_CONTEXT, FL01_KV = 21700.0, 8192, "fp16"          # docs/FL01_RESULTS.md: whole-card peak of the 8K fp16 steps (21,566 / 21,690 / 21,700 MiB)
BUDGET_MIB, MARGIN_MIB = 31 * 1024, 2048                               # the spec's gpu_memory_gib budget and a margin against the model's uncertainty
EOS = "248046,248044"
CONDITIONAL = ("128K", "256K")
CODE_INPUTS = [HARNESS, "tools/wildfire/spec_counters.py", "tools/quantize/kv_alloc.py"]


def ctx_for(label: str) -> int:
    return max(pv2.CONTEXTS[label], 8192)           # the 1K prompt runs at FL-01's 8192-token context


def timeout_for(label: str) -> int:
    return 300 + pv2.CONTEXTS[label] // 100


def engine_args(label: str, *, natural: bool, spec: int = 2, suffix_draft: int | None = None, max_new: int | None = None) -> list[str]:
    reserve = pv2.reserve(pv2.CONTEXTS[label])
    a = ["--max-context", str(ctx_for(label)), "--kv", "fp16", "--spec", str(spec), "--prefill", "256", "--greedy", "--gpu", "0",
         "--vram-reserve-mib", "1024", "--expert-profile", gs.PROFILE]
    if suffix_draft is not None:
        a += ["--suffix-draft", str(suffix_draft)]
    if natural:
        a += ["--eos-ids", EOS]
    return a + ["--max-new", str(max_new or (reserve if natural else min(128, reserve)))]


def step(name: str, ids: str, args: list[str], timeout: int, *, cold: bool = False, guard: dict | None = None) -> dict:
    run = f"{gs.RUN}/{RUN_DIR}"
    argv = ["${FOXFIRE_PY}", HARNESS, "run"]
    if cold:
        argv += ["--cold", "${FOXFIRE_PACK}"]
    if guard:
        argv += ["--guard-context", str(guard["context"]), "--guard-kv", "fp16", "--guard-calib-gpu-jsonl", guard["calib"],
                 "--guard-calib-context", str(guard["calib_context"]), "--guard-calib-kv", "fp16", "--guard-budget-mib", str(BUDGET_MIB),
                 "--guard-margin-mib", str(MARGIN_MIB)]
    argv += ["--step", name, "--smi-interval", "0.5", "--mkdir", f"{gs.RUN}/home", "--mkdir", f"{gs.RUN}/tmp", "--mkdir", run,
             "--stdout-file", f"{run}/{name}.stdout", "--stderr-file", f"{run}/{name}.stderr"]
    for e in EXPECT:
        argv += ["--expect", e]
    argv += ["--", "${FOXFIRE_ENGINE_BIN}", "--model", "${FOXFIRE_PACK}", "--tokens-file", ids] + args
    return {"id": name, "argv": argv, "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True, "timeout_s": timeout,
            "outputs": [f"{run}/{name}.stdout", f"{run}/{name}.stderr", f"{run}/{name}.stdout.gpu.jsonl"]}


def plan() -> list[dict]:
    """The ordered step table: dicts with the step, its prompt and its class."""
    rows = []
    ids1 = f"{IDS}/coding_1K.txt"
    rows.append({"cls": "start", "step": step("warm_load_1K", ids1, engine_args("1K", natural=False, max_new=1), timeout_for("1K")), "ids": "coding_1K"})
    rows.append({"cls": "start", "step": step("cold_load_1K", ids1, engine_args("1K", natural=False, max_new=1), timeout_for("1K") + 300, cold=True), "ids": "coding_1K"})
    for label in ("1K", "8K", "16K", "32K"):
        rows.append({"cls": "fixed", "label": label, "workload": "coding", "ids": f"coding_{label}",
                     "step": step(f"fixed_coding_{label}", f"{IDS}/coding_{label}.txt", engine_args(label, natural=False), timeout_for(label))})
    for w in ("reasoning", "structured", "tool_call"):
        for label in ("8K", "32K"):
            rows.append({"cls": "fixed", "label": label, "workload": w, "ids": f"{w}_{label}",
                         "step": step(f"fixed_{w}_{label}", f"{IDS}/{w}_{label}.txt", engine_args(label, natural=False), timeout_for(label))})
    for w in pv2.MATRIX:
        for label in ("1K", "8K"):
            rows.append({"cls": "natural", "label": label, "workload": w, "ids": f"{w}_{label}",
                         "step": step(f"natural_{w}_{label}", f"{IDS}/{w}_{label}.txt", engine_args(label, natural=True), timeout_for(label))})
    for spec in (2, 3, 4, 6, 8):
        rows.append({"cls": "depth", "ids": "coding_8K", "spec": spec, "suffix_draft": None,
                     "step": step(f"depth_coding_8K_spec{spec}", f"{IDS}/coding_8K.txt", engine_args("8K", natural=False, spec=spec), timeout_for("8K"))})
    for spec in (2, 4, 6):
        rows.append({"cls": "depth", "ids": "coding_8K", "spec": spec, "suffix_draft": 0,
                     "step": step(f"depth_coding_8K_spec{spec}_nolookup", f"{IDS}/coding_8K.txt", engine_args("8K", natural=False, spec=spec, suffix_draft=0), timeout_for("8K"))})
    for w in ("structured", "tool_call"):
        rows.append({"cls": "depth", "ids": f"{w}_8K", "spec": 2, "suffix_draft": 0,
                     "step": step(f"depth_{w}_8K_spec2_nolookup", f"{IDS}/{w}_8K.txt", engine_args("8K", natural=False, spec=2, suffix_draft=0), timeout_for("8K"))})
    return rows


def static_precheck() -> dict:
    out = {}
    for label in CONDITIONAL:
        ctx = ctx_for(label)
        out[label] = bh.precheck(ctx, "fp16", FL01_PEAK_MIB, FL01_CONTEXT, FL01_KV, BUDGET_MIB, MARGIN_MIB)
        out[label]["calibration"] = "FL-01 measured whole-card peak at 8192 context, fp16 KV (docs/FL01_RESULTS.md); the run itself re-calibrates on fixed_coding_32K"
    return out


def build() -> dict:
    saved, gs.EXP = gs.EXP, EXPECT                  # gen_specs.step reads this module global; put it back for the other generators
    try:
        return _build()
    finally:
        gs.EXP = saved


def _build() -> dict:
    pre = static_precheck()
    steps = [{"id": "version", "argv": ["${FOXFIRE_ENGINE_BIN}", "--version"], "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True, "timeout_s": 60}]
    steps += [r["step"] for r in plan()]
    omitted = []
    for label in CONDITIONAL:
        if not pre[label]["allowed"]:
            omitted.append({"label": label, "reason": pre[label]["reason"]})
            continue
        steps.append(step(f"fixed_coding_{label}", f"{IDS}/coding_{label}.txt", engine_args(label, natural=False), timeout_for(label),
                          guard={"context": ctx_for(label), "calib": f"{gs.RUN}/{RUN_DIR}/fixed_coding_32K.stdout.gpu.jsonl", "calib_context": ctx_for("32K")}))
    hours = round(sum(s["timeout_s"] for s in steps) / 3600, 2)
    inputs = [{"kind": "file", "path": f"{IDS}/{n}.txt"} for n in sorted({r["ids"] for r in plan()} | {f"coding_{x}" for x in CONDITIONAL})]
    inputs += [{"kind": "file", "path": "results/wildfire/prompts_v2.json"}] + [{"kind": "file", "path": p} for p in CODE_INPUTS]
    spec = gs.base(EID, "Unprofiled baseline of the control engine: warm and cold load, fixed-length performance at 1K to 256K context, natural-EOS behaviour of coding, "
                   "reasoning, structured-output and tool-call workloads, speculation depth with and without prompt lookup; GPU power, clocks, temperature, memory and host RSS",
                   hours, steps, inputs,
                   ["every engine step exits 0, or prints a `skipped` measurement when its allocation precheck refuses (only fixed_coding_128K and fixed_coding_256K can)",
                    "fixed_* steps generate exactly --max-new tokens (no --eos-ids); natural_* steps end by EOS or by the token limit, and which one is reported",
                    "decode and prefill throughput, time to first token and end-to-end time per step are reported as measured on an unprofiled run",
                    "tools/wildfire/spec_counters.py reconciles the speculation counters of every step (violations listed, never hidden)",
                    "cold_load_1K records the posix_fadvise of the pack file only; no host-wide cache eviction"])
    spec["run_dir"] = f"{gs.RUN}/executor"
    spec["ledger"] = "docs/QUANTIZATION_EXECUTION_LEDGER.md"
    spec["_omitted_by_precheck"] = omitted if omitted else None
    if spec["_omitted_by_precheck"] is None:
        del spec["_omitted_by_precheck"]
    return spec


def main() -> None:
    out = ROOT / "recipes" / "foxfire" / "wildfire"
    out.mkdir(parents=True, exist_ok=True)
    head = ("# WILDFIRE experiment (prepared only, never run by tests). Needs its own scoped authorization for its exact frozen plan.\n"
            "# Engine: the control (.#basalt, CUDA 13.3). fixed_coding_128K and fixed_coding_256K are guarded by an allocation precheck.\n")
    (out / f"{EID}.yaml").write_text(head + yaml.safe_dump(build(), sort_keys=False, width=200))
    (ROOT / "results" / "wildfire" / "wf03_precheck.json").write_text(json.dumps(static_precheck(), indent=1, sort_keys=True) + "\n")
    print("wrote", EID)


if __name__ == "__main__":
    main()

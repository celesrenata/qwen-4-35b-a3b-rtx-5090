#!/usr/bin/env python3
"""Generate the two X-RAY profiling specs.
wf-05-nsys-stage1.yaml  Nsight Systems on the CONTROL engine (.#basalt, CUDA 13.3), real FIRST LIGHT flags, bounded duration. Frozen like any spec.
wf-08-ncu-stage2.yaml   Nsight Compute TEMPLATE. Its kernel filter comes from the stage-1 result (`report.py select-for-ncu`), so it cannot be frozen
                        until stage 1 has run; `FOXFIRE_NCU_KERNEL_REGEX` is a plan variable the later window fills in. No plan hash exists for it.
Tracing choices (from `nsys profile --help` of the staged 2026.1.3.425): --cuda-graph-trace=node records the kernels inside CUDA graphs (decode runs
as graphs; 'graph' granularity hides them) at higher overhead, so one extra step uses 'graph' to bound that overhead against the node-level trace.
--sample=none --cpuctxsw=none drop CPU sampling; --duration bounds each trace; --export=sqlite writes the file the parsers read.
ncu: --replay-mode kernel (explicit; application replay is not used), --launch-skip/--launch-count bound the profiled launches, --clock-control none
leaves the GPU clocks alone (no driver/GPU state change)."""
from __future__ import annotations
import pathlib
import sys
import yaml
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "firstlight"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire" / "nsight"))
import gen_specs as gs  # noqa: E402
import metrics  # noqa: E402
OUT = ROOT / "recipes" / "foxfire" / "wildfire"
NSYS_ID, NCU_ID = "wf-05-nsys-stage1", "wf-08-ncu-stage2"
def engine_args(spec: int, new: int) -> list[str]:
    return ["--max-context", "8192", "--kv", "fp16", "--spec", str(spec), "--prefill", "256", "--greedy", "--gpu", "0",
            "--vram-reserve-mib", "1024", "--expert-profile", gs.PROFILE, "--eos-ids", "248046,248044", "--max-new", str(new)]
def wrapped(name: str, run: str, ids: str, prof: list[str], eng: list[str], timeout_s: int, ext: str) -> dict:
    """gs.step runs fl_step.py around the engine; the profiler command is spliced between `--` and the engine binary."""
    st = gs.step(name, run, eng, ids, timeout_s)
    a = st["argv"]
    i = a.index("${FOXFIRE_ENGINE_BIN}")
    st["argv"] = a[:i] + prof + ["--"] + a[i:]
    st["outputs"] = st["outputs"] + [f"{gs.RUN}/{run}/{name}.{e}" for e in ext.split(",")]
    return st
def nsys_cmd(name: str, graph: str, duration: int) -> list[str]:
    out = f"{gs.RUN}/{NSYS_ID}/{name}"
    return ["${FOXFIRE_NSYS_BIN}", "profile", "--trace=cuda,nvtx,osrt", f"--cuda-graph-trace={graph}", "--sample=none", "--cpuctxsw=none",
            f"--duration={duration}", "--force-overwrite=true", "--export=sqlite", "-o", out]
def tool_version(step_id: str, var: str) -> dict:
    return {"id": step_id, "argv": [var, "--version"], "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True, "timeout_s": 60}
def build_stage1() -> dict:
    version = tool_version("version", "${FOXFIRE_ENGINE_BIN}")
    ids = gs.IDS
    def nsys(name, ids_file, graph, spec, new):
        return wrapped(name, NSYS_ID, ids_file, nsys_cmd(name, graph, 240), engine_args(spec, new), 600, "nsys-rep,sqlite")
    steps = [version, tool_version("nsys_version", "${FOXFIRE_NSYS_BIN}"),
             nsys("nsys_prefill_1024", f"{ids}/ramp_1024.txt", "node", 2, 1),
             nsys("nsys_decode_spec2", f"{ids}/greedy_short.txt", "node", 2, 64),
             nsys("nsys_decode_spec0", f"{ids}/greedy_short.txt", "node", 0, 64),
             nsys("nsys_decode_spec2_graphmode", f"{ids}/greedy_short.txt", "graph", 2, 64),
             # unprofiled control of the same command: the reference for the profiler's overhead (profiled throughput is not production throughput)
             gs.step("control_decode_spec2_unprofiled", NSYS_ID, engine_args(2, 64), f"{ids}/greedy_short.txt", 600)]
    spec = gs.base(NSYS_ID, "X-RAY stage 1: Nsight Systems timeline of the control engine (CUDA graphs at node and graph granularity, NVTX phases "
                   "prefill/decode windows, CPU synchronization, memcpy) plus one unprofiled control run of the same command", 1.0, steps,
                   [{"kind": "file", "path": f"{ids}/{n}.txt"} for n in ("ramp_1024", "greedy_short")] + [{"kind": "tree", "path": "${FOXFIRE_NSYS_ROOT}"}],
                   ["every step exits 0", "each profiled step leaves a .nsys-rep and a .sqlite that tools/wildfire/nsight/report.py parses",
                    "profiled throughput is reported as 'instrumented, not production'; the unprofiled control run is the comparison",
                    "no kernel durations are summed into wall time: the report gives busy-union and labelled summed time"])
    spec["variables"] = spec["variables"] + ["FOXFIRE_NSYS_BIN", "FOXFIRE_NSYS_ROOT"]
    spec["run_dir"] = f"{gs.RUN}/executor"
    spec["ledger"] = "docs/QUANTIZATION_EXECUTION_LEDGER.md"
    return spec
def ncu_cmd(name: str, skip: int, count: int) -> list[str]:
    return (["${FOXFIRE_NCU_BIN}", "--replay-mode", "kernel", "--clock-control", "none", "--cache-control", "all",
             "--kernel-name", "${FOXFIRE_NCU_KERNEL_REGEX}", "--kernel-name-base", "function", "--launch-skip", str(skip), "--launch-count", str(count),
             "--target-processes", "all", "--force-overwrite", "-o", f"{gs.RUN}/{NCU_ID}/{name}"] + metrics.ncu_args())
def build_stage2() -> dict:
    ids = gs.IDS
    steps = [tool_version("ncu_version", "${FOXFIRE_NCU_BIN}"),
             wrapped("ncu_prefill", NCU_ID, f"{ids}/ramp_1024.txt", ncu_cmd("ncu_prefill", 20, 40), engine_args(2, 1), 900, "ncu-rep"),
             wrapped("ncu_decode", NCU_ID, f"{ids}/greedy_short.txt", ncu_cmd("ncu_decode", 400, 60), engine_args(2, 64), 900, "ncu-rep")]
    spec = gs.base(NCU_ID, "X-RAY stage 2 TEMPLATE: Nsight Compute on the kernels stage 1 ranked highest (kernel filter from report.py select-for-ncu), "
                   "kernel replay with bounded launch counts, clocks left unchanged", 1.0, steps,
                   [{"kind": "file", "path": f"{ids}/{n}.txt"} for n in ("ramp_1024", "greedy_short")] + [{"kind": "tree", "path": "${FOXFIRE_NCU_ROOT}"}],
                   ["every step exits 0", "each profiled step leaves a .ncu-rep that `ncu --csv --page raw -i` exports and report.py ncu parses",
                    "requested metrics are classified present / not_collected / not_applicable per kernel",
                    "ncu durations are instrumented (serialised kernel replay) and are never compared with production timings"])
    spec["variables"] = spec["variables"] + ["FOXFIRE_NCU_BIN", "FOXFIRE_NCU_ROOT", "FOXFIRE_NCU_KERNEL_REGEX"]
    spec["template"] = {"frozen": False, "requires": f"results of {NSYS_ID} (tools/wildfire/nsight/report.py nsys, then select-for-ncu)",
                        "fill": "FOXFIRE_NCU_KERNEL_REGEX = the `regex` field printed by select-for-ncu; re-freeze with executor.freeze, then a scoped authorization for that plan_sha256"}
    spec["run_dir"] = f"{gs.RUN}/executor"
    spec["ledger"] = "docs/QUANTIZATION_EXECUTION_LEDGER.md"
    return spec
def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    head = ("# WILDFIRE experiment (prepared only, never run by tests). Needs its own scoped authorization for its exact frozen plan.\n"
            "# Engine: .#basalt (control, CUDA 13.3, 2a4a5a79). Profilers: .#nsight-closure (pins/nsight.lock).\n")
    tmpl = "# TEMPLATE: not frozen; needs stage-1 output (FOXFIRE_NCU_KERNEL_REGEX).\n"
    for eid, spec, extra in ((NSYS_ID, build_stage1(), ""), (NCU_ID, build_stage2(), tmpl)):
        (OUT / f"{eid}.yaml").write_text(head + extra + yaml.safe_dump(spec, sort_keys=False, width=200))
        print("wrote", eid)
if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""FOXFIRE CONVERGENCE: the compact GPU windows for directive sections 1 to 5 as data (CPU only; starts nothing). Built on breakout_cells.py exactly as that was built on stage1_cells.py: the same
guard (failure-tolerant ordering), the same cell builders (gen_cell, regress_cell, batch_check_cell), the same drivers (breakout_drive.py) plus convergence_drive.py for what BREAKOUT had no cell for,
the same gate and pre steps, the same certified generator path (gen_convergence.py -> gen_breakout.py's pattern -> gen_stage1_reforge).
Everything is DIAGNOSTIC and UNQUALIFIED. BREAKOUT's verdicts are accepted with their limits; S1-09 keeps its SUSPECT classification until evidence justifies another.
Engines (results/phoenix/convergence/engines.json): U7 (UP07-R0D, unchanged control), BA (UP07-BATCH-A), HW (UP07-HAWKEYE2), MW (U7 + 0051, the #1798 repair), XH (U7 + 0008, the expert reference harness),
BK (BATCH-A + the upstream batch check, 0052 to 0054), BF (BK + 0055, PR #1838's commit-settle fix), GT (the HAWKEYE2 source with its two GPU test programs installed). Packs: R0 and the MTP1207 candidate (FOXFIRE_PACK_MTP1207, never overwriting R0/R0D).
Windows (each independently authorizable; none consumes another's output except the stated read of a window's own earlier cell by a memory gate, which skips on its absence):
  W1  MTP1207 old versus new drafter on our assembled pack, and the target-side hc8 verification (first: the owner's priority).
  W2  GRIDLOCK occupied-context scaling, native decode: U7 NVFP4 / BATCH-A NVFP4 / U7 INT8 at occupied 16K and 64K, 1/2/4/6 sessions.
  W3  GRIDLOCK speculation, 128K extension, packed-kernel trace at 2 and 6 sessions, the discriminating batch check (BK against BF).
  W4  S1-09 numerical investigation (expert reference harness, chunk-8192 state, routing evidence).
  W5  HAWKEYE2 pooled memory and FP32-versus-FP8 retrieval (serve mode), the compiled GPU tests, and the bounded MTP cache (#1798)."""
from __future__ import annotations
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import breakout_cells as bc  # noqa: E402
import stage1_cells as sc  # noqa: E402
import profiler_lifecycle as pl  # noqa: E402
OUT = "results/phoenix/convergence"
ENGINES = json.loads((ROOT / OUT / "engines.json").read_text())
bc.ENGINES = ENGINES                      # bc.gate_cell / root_of read the engine table of the module they run in
MTP1207_PACK = {"sha256": "fa593c1366296a09ea2da6ed4e88204ce690db321bc402bf13c95dd6327ed34f", "bytes": 44442524060, "host_path": "/var/lib/foxfire/packs-candidates/qwen4-radixark-nvfp4-text.r0-mtp1207.basalt",
                "label": "R0 with the MTP1207 drafter (tool branch mtp1207-tool e1d8aa6); only mtp/dense, mtp/experts, hc8 and meta differ from R0 by construction, verified target-side by CV-MTP-hc8"}
sc.PACK_VAR["M12"] = "${FOXFIRE_PACK_MTP1207}"
PY, RUN, F0 = bc.PY, bc.RUN, bc.F0
CD = "tools/phoenix/convergence_drive.py"
CV = "tools/phoenix/convergence_validate.py"
OCC = "tools/wildfire/occ_load.py"
FEAT = "FOXFIRE-CONVERGENCE"
GL_WL = bc.GRIDLOCK_WL
OCC_INPUTS = [OCC, "tools/wildfire/agent_load.py", "tools/wildfire/gen_spec_workloads.py", "tools/wildfire/gridlock_accounting.py", "tools/wildfire/throughput_accounting.py",
              f"{GL_WL}/workloads.json", bc.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")]
CTX = {"16k": (16384, 20480), "64k": (65536, 69632), "128k": (129024, 133120)}      # name -> (occupied target of prompt + completion, configured --max-context: the target plus 4,096 for the engine's context reserve)
GL_REPEATS, GL_SEED = 2, bc.GL_SEED
# Output length per context: sessions' prompts are read one after another, so the last session starts decoding about (N-1) prefill times after the first; a burst has a COMMON interval only when the first
# completion comes later than that. 64K prefill takes about 6 s, so six sessions need about 30 s of decode each: 2,048 tokens at the 40 to 60 tok/s a session gets in company.
MAX_NEW = {"16k": 768, "64k": 2048, "128k": 1024}
def _tag(c: dict, extra: dict | None = None) -> dict:
    c["feat"] = FEAT
    c["inputs"] = sorted(set(c["inputs"] + [CV, "tools/phoenix/breakout_validate.py"]))
    c["workload"] = dict(c["workload"], **(extra or {}))
    return c
# ------------------------------------------------------------------------------------------------------------------------ occupied-context cells
def occ_cell(cid: str, layer: str, *, engine: str, kv: str, ctx_name: str, levels: str, spec: int = 0, worst: int, purpose: str, decisive: str, max_running: int = 6, pack: str = "R0",
             flags_extra: list[str] = (), repeats: int = GL_REPEATS, nsys: tuple[int, int] | None = None, requires: list[str] | None = None, max_new: int | None = None) -> dict:
    """occ_load.py `conc` bursts at the given levels against ONE fresh server: every session holds a prompt of about (target - 552) tokens, so the context the engine holds is the occupied
    context (reported from the usage and the done lines, never the configured one). With `nsys` = (delay_s, duration_s) the server runs under the lifecycle-safe node-level profiler."""
    target, ctx = CTX[ctx_name]
    max_new = max_new or MAX_NEW[ctx_name]
    run = sc.cell_dir(cid)
    flags = F0 + ["--spec", str(spec), "--kv", kv, "--max-running", str(max_running)] + list(flags_extra)
    server = bc.server_argv(engine, pack, flags, ctx)
    prof, outs_trace = [], []
    if nsys:
        wrapper, outs_trace = pl.nsys_wrapper(cid, RUN, nsys[0], nsys[1], "node")
        prof = ["--profiled-server-argv0", bc.bin_of(engine), "--capture-delay", str(nsys[0]), "--capture-duration", str(nsys[1]), "--trace-outputs", ",".join(outs_trace)]
        server = wrapper + server
    client = [PY, OCC, "--target-context", str(target), "--max-new", str(max_new), "--base-url", f"http://127.0.0.1:{bc.PORT}", "--out", run, "--burst", "conc", "--levels", levels, "--repeats", str(repeats),
              "--seed", str(GL_SEED), "--workloads", GL_WL, *prof, "--"]
    outs = [f"{run}/requests.json", f"{run}/server.stdout", f"{run}/server.stderr", f"{run}/report.json", f"{run}/outputs.json", f"{run}/target.json"] + outs_trace
    lv = [int(x) for x in levels.split(",")]
    c = bc._cell(cid, layer, kind="occ", engine=engine, mode="serve", argv=client + server, outputs=outs, inputs=OCC_INPUTS + ([ "tools/wildfire/profiler_lifecycle.py", "tools/wildfire/profiling_plan.py"] if nsys else []),
                 worst=worst, purpose=purpose, decisive=decisive, pack=pack, flags=flags,
                 extra={"breakout": {"kv": kv, "ctx": ctx, "target_context": target, "levels": lv, "repeats": repeats, "spec": spec, "max_running": max_running, "max_new": max_new, "nsys": bool(nsys), "sessions": max(lv)}})
    if requires:
        bc._requires(c, requires)
    return _tag(c, {"kv": kv, "max_context": ctx, "target_context": target, "levels": lv, "spec": spec})
def pool_cell(cid: str, layer: str, *, engine: str, indexer: str, worst: int, purpose: str, decisive: str) -> dict:
    """serve-mode allocation probe: a fresh server per `--max-running` N in 1, 2, 4, 6 at one configured context, N sessions each holding a 4K occupied prompt at the same time (the active count is the
    burst's own saturation window: no overlap, no assertion), FP32 or FP8 indexer. The engine's load lines give the fixed and the per-slot allocation; the free-VRAM samples give the rest."""
    run = sc.cell_dir(cid)
    flags = F0 + ["--spec", "0", "--kv", "nvfp4", "--max-running", "1"] + (["--indexer-fp8"] if indexer == "fp8" else [])
    server = bc.server_argv(engine, "R0", flags, 18432)
    arms = ["mr2:set:--max-running=2;levels=2", "mr4:set:--max-running=4;levels=4", "mr6:set:--max-running=6;levels=6"]
    client = [PY, CD, "serve-occ", "--cell-id", cid, "--out", run, "--target-context", "4096", "--max-new", "128", "--levels", "1", "--repeats", "1", "--seed", str(GL_SEED), "--base-url",
              f"http://127.0.0.1:{bc.PORT}"] + sum([["--variant", v] for v in arms], []) + ["--"]
    names = ["base"] + [v.split(":", 1)[0] for v in arms]
    outs = [f"{run}/runs.json"] + [f"{run}/{n}/{f}" for n in names for f in ("requests.json", "server.stdout", "server.stderr", "report.json", "outputs.json")]
    c = bc._cell(cid, layer, kind="pool", engine=engine, mode="serve", argv=client + server, outputs=outs, inputs=OCC_INPUTS + [CD, "tools/phoenix/breakout_drive.py"], worst=worst, purpose=purpose, decisive=decisive,
                 pack="R0", flags=flags, extra={"breakout": {"indexer": indexer, "arms": names, "slots": [1, 2, 4, 6], "ctx": 18432, "target_context": 4096}})
    return _tag(c, {"indexer": indexer, "max_context": 18432})
# ------------------------------------------------------------------------------------------------------------------------ MTP speculation benches (serve-bench: fresh server per arm)
def spec_cell(cid: str, layer: str, *, engine: str, pack: str, items: str, label: str, depths: list[int], ctx: int, kv: str = "nvfp4", extra_flags: list[str] = (), windows: list[int] | None = None,
              worst: int, purpose: str, decisive: str) -> dict:
    """spec_bench_client against a fresh server per arm through breakout_drive serve-bench: the base arm is the first depth/window, a variant changes `--spec` or `--mtp-window` and its own draft log, so every arm
    keeps its own `W` lines (window width, accepted drafts, drafter ms, verify ms, post ms) for the report."""
    run = sc.cell_dir(cid)
    d0 = depths[0]
    flags = F0 + ["--spec", str(d0), "--kv", kv] + list(extra_flags)
    dl = lambda name: f"{run}/{name}.draft.log"    # noqa: E731
    arms: list[tuple[str, str]] = []
    if windows:
        arms = [(f"mw{w}", f"set:--mtp-window={w};set:--draft-log={dl(f'mw{w}')}") for w in windows[1:]]
        names = [f"mw{windows[0]}"] + [a for a, _ in arms]
        flags += ["--mtp-window", str(windows[0])]
    else:
        arms = [(f"s{d}", f"set:--spec={d};set:--draft-log={dl(f's{d}')}") for d in depths[1:]]
        names = [f"s{d0}"] + [a for a, _ in arms]
    base_name = names[0]
    server = bc.server_argv(engine, pack, flags, ctx, ["--draft-log", dl(base_name)])
    client = [PY, bc.DRIVER, "serve-bench", "--cell-id", cid, "--out", run, "--workloads", sc.WORKLOADS, "--label", label, "--items", items, "--base-url", f"http://127.0.0.1:{bc.PORT}"] + \
        sum([["--variant", f"{n}:{o}"] for n, o in arms], []) + ["--"]
    outs = [f"{run}/runs.json", f"{run}/bench.json", f"{run}/bench.server.stdout", dl(base_name)] + sum([[f"{run}/{n}/bench.json", f"{run}/{n}/bench.server.stdout", dl(n)] for n, _ in arms], [])
    ins = ["tools/wildfire/spec_bench_client.py", "tools/wildfire/gen_spec_workloads.py", f"{sc.WORKLOADS}/workloads.json", "tools/wildfire/spec_counters.py", bc.DRIVER, bc.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")]
    c = bc._cell(cid, layer, kind="spec", engine=engine, mode="serve", argv=client + server, outputs=outs, inputs=ins, worst=worst, purpose=purpose, decisive=decisive, pack=pack, flags=flags,
                 extra={"breakout": {"arms": names, "depths": depths, "windows": windows or [], "items": items.split(","), "pack": pack, "base_arm": base_name}})
    return _tag(c, {"items": items.split(","), "arms": names})
def ret_cell(cid: str, layer: str, *, indexer: str, ctx_name: str, worst: int, requires: list[str] | None = None) -> dict:
    """Serve-mode needle retrieval (retrieval_probe.py) on HAWKEYE2 with the FP32 or the FP8 indexer, one fresh server, depths 10/50/90 percent, one session, speculation off."""
    target = {"64k": 65536, "128k": 131072, "256k": 262144}[ctx_name]
    ctx = target + 2048
    run = sc.cell_dir(cid)
    flags = F0 + ["--spec", "0", "--kv", "nvfp4", "--max-running", "1"] + (["--indexer-fp8"] if indexer == "fp8" else [])
    client = [PY, "tools/wildfire/retrieval_probe.py", "--target-context", str(target), "--depths", "10,50,90", "--base-url", f"http://127.0.0.1:{bc.PORT}", "--out", run, "--seed", str(GL_SEED), "--"]
    outs = [f"{run}/retrieval.json", f"{run}/server.stdout", f"{run}/server.stderr"]
    c = bc._cell(cid, layer, kind="retrieval", engine="HW", mode="serve", argv=client + bc.server_argv("HW", "R0", flags, ctx), outputs=outs,
                 inputs=["tools/wildfire/retrieval_probe.py", "tools/wildfire/occ_load.py", "tools/wildfire/spec_bench_client.py", "tools/wildfire/gen_spec_workloads.py", bc.PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")],
                 worst=worst, purpose=f"HAWKEYE2 {indexer.upper()} indexer: retrieval of a needle at depth 10, 50 and 90 percent of an occupied {ctx_name.upper()} prompt (serve mode, one session, greedy)",
                 decisive="does the FP8 indexer retrieve where the FP32 indexer does at this context (#1739 is on hold for FP8 retrieval failures at 512K and about 1M; FP32 passed 6 of 6, FP8 2 of 6)?",
                 pack="R0", flags=flags, extra={"breakout": {"indexer": indexer, "target_context": target, "ctx": ctx, "depths": [10, 50, 90], "levels": {"1": 3}}})
    if requires:
        bc._requires(c, requires)
    return _tag(c, {"indexer": indexer, "max_context": ctx, "target_context": target})
def bench_cell(cid: str, layer: str, *, engine: str, kind: str, argv: list[str], outputs: list[str], inputs: list[str], worst: int, purpose: str, decisive: str, pack: str | None = "R0", extra: dict | None = None) -> dict:
    """One program under the guard whose exit code and files are the evidence (the expert harness, the GPU test programs, the pack comparison)."""
    if kind in ("gputest", "hc8"):
        run = sc.cell_dir(cid)
        argv = [PY, CD, "exec", "--cell-id", cid, "--out", run, "--"] + argv
        outputs = [f"{run}/runs.json", f"{run}/exec.stdout", f"{run}/exec.stderr"] + list(outputs)
        inputs = list(inputs) + [CD]
    c = bc._cell(cid, layer, kind=kind, engine=engine, mode="serve", argv=argv, outputs=outputs, inputs=inputs, worst=worst, purpose=purpose, decisive=decisive, pack=pack, flags=[], extra={"breakout": dict(extra or {})})
    return _tag(c)
# ------------------------------------------------------------------------------------------------------------------------ the campaign
S109_PRE = F0 + bc.NODRAFT + ["--prefill", "8192", "--kv", "fp16"]
def build() -> dict[str, dict]:
    c: dict[str, dict] = {}
    def add(x):
        x = x if x.get("feat") == FEAT else _tag(x)
        c[x["id"]] = x
        return x
    # ======================================================================================================================= W1: GRIDLOCK, native decode, occupied contexts
    cfgs = [("ba", "BA", "nvfp4", "BATCH-A NVFP4"), ("u7", "U7", "nvfp4", "U7 NVFP4 control"), ("u7i", "U7", "int8", "U7 INT8 reference")]
    for tag, eng, kv, nm in cfgs:
        add(occ_cell(f"CV-GL-{tag}-16k", "G1", engine=eng, kv=kv, ctx_name="16k", levels="1,2,4,6", worst=360,
                     purpose=f"{nm}: native decode (--spec 0), occupied 16K context, 1/2/4/6 sessions, two bursts per level, six slots configured",
                     decisive="what are the aggregate, per-session and whole-request decode rates, TTFT and fairness at an occupied 16K context for 1, 2, 4 and 6 simultaneous sessions?"))
    for tag, eng, kv, nm in cfgs:
        add(occ_cell(f"CV-GL-{tag}-64k-lo", "G2", engine=eng, kv=kv, ctx_name="64k", levels="1,2", worst=300,
                     purpose=f"{nm}: native decode, occupied 64K context, 1 and 2 sessions",
                     decisive="does the aggregate rate and TTFT at an occupied 64K context keep the 16K ordering (BATCH-A against U7 against INT8) at 1 and 2 sessions?"))
    for tag, eng, kv, nm in cfgs:
        add(occ_cell(f"CV-GL-{tag}-64k-hi", "G3", engine=eng, kv=kv, ctx_name="64k", levels="4,6", worst=480,
                     purpose=f"{nm}: native decode, occupied 64K context, 4 and 6 sessions (a configuration that does not fit records its failure as the capacity result)",
                     decisive="do 4 and 6 simultaneous 64K sessions fit with the reserve, and what do they deliver?"))
    # ======================================================================================================================= W2: speculation, 128K, packed-kernel trace, discriminating batch check
    for n, cfg in (("ba", cfgs[0]),):
        add(occ_cell(f"CV-GL-spec-{n}-16k", "H1", engine=cfg[1], kv=cfg[2], ctx_name="16k", levels="1,2,4,6", spec=2, worst=420,
                     purpose=f"{cfg[3]} with MTP 2 (--spec 2), occupied 16K, 1/2/4/6 sessions",
                     decisive="does MTP 2 add to the batched NVFP4 rate at an occupied 16K context, and how does it compare with the same arm on U7?"))
    add(occ_cell("CV-GL-spec-ba-64k-hi", "H1", engine="BA", kv="nvfp4", ctx_name="64k", levels="4,6", spec=2, worst=540, purpose="BATCH-A NVFP4 with MTP 2, occupied 64K, 4 and 6 sessions",
                 decisive="does MTP 2 pay at 4 and 6 simultaneous 64K sessions, and how much VRAM is left?"))
    add(occ_cell("CV-GL-nsys-ba-n2", "H2", engine="BA", kv="nvfp4", ctx_name="16k", levels="2", repeats=6, worst=420, nsys=(40, 30),
                 purpose="node-level Nsight trace of BATCH-A NVFP4 decode with 2 simultaneous occupied-16K sessions (the capture window lies inside the bursts)",
                 decisive="do the segment-table (packed) kernels actually run with 2 sessions: which kernel families execute, and does the trace overlap the 2 sessions' decode?"))
    add(occ_cell("CV-GL-nsys-ba-n6", "H2", engine="BA", kv="nvfp4", ctx_name="16k", levels="6", repeats=6, worst=480, nsys=(40, 30),
                 purpose="node-level Nsight trace of BATCH-A NVFP4 decode with 6 simultaneous occupied-16K sessions",
                 decisive="do the packed kernels run with 6 sessions, and does the family set differ from 2 sessions?"))
    for eng, n, kv, nm in (("BK", 2, "nvfp4", "BATCH-A NVFP4 on the upstream check (BK)"), ("BF", 2, "nvfp4", "BATCH-A NVFP4 on the upstream check with the commit-settle fix (BF)"),
                           ("BK", 2, "fp16", "FP16 control on BK"), ("BF", 2, "fp16", "FP16 control on BF"), ("BF", 4, "nvfp4", "BATCH-A NVFP4, 4 sessions, on BF")):
        add(_tag(bc.batch_check_cell(f"CV-GL-chk-{eng.lower()}-{kv}-n{n}", "H3", engine=eng, kv=kv, n=n, worst=120,
                                     purpose=f"the engine's own solo-versus-batch check, {nm}: each session's windows alone from a fresh start against the same windows in company from a fresh start, with the control pass (upstream 55a02423, PR #1838 849cf6fb)",
                                     decisive="do windows differ because the batch kernels differ, because a window is not repeatable alone, or because a pending commit lands after the slot reset (compare BK with BF and the NVFP4 with the FP16 control)?")))
    # 128K: where memory permits (gate reads the 64K 6-session BATCH-A cell of this window)
    add(occ_cell("CV-GL-128k-ba", "H4", engine="BA", kv="nvfp4", ctx_name="128k", levels="1,2", max_running=2, worst=360, requires=["CV-GL-mem128"],
                 purpose="BATCH-A NVFP4 native decode at an occupied 126K context, 1 and 2 sessions (two slots configured at 131,072), only when the 64K 6-session cell left the memory",
                 decisive="does the promising configuration scale to 128K, and what are the rates, TTFT and free VRAM?"))
    # ======================================================================================================================= W3: S1-09 and MTP1207
    routing = f"{OUT}/s109-routing.txt"
    for layer_i in (20,):
        run = sc.cell_dir(f"CV-S109-e2e-L{layer_i:02d}")
        argv = [PY, CD, "e2e", "--cell-id", f"CV-S109-e2e-L{layer_i:02d}", "--out", run, "--bench", f"{bc.root_of('XH')}/bin/qwen4exp_expert_e2e_bench", "--pack", "${FOXFIRE_PACK}", "--routing", routing,
                "--layer", str(layer_i), "--reps", "10", "--warmup", "3", "--seed", "1"]
        add(bench_cell(f"CV-S109-e2e-L{layer_i:02d}", "S1", engine="XH", kind="e2e", argv=argv, worst=300, pack="R0",
                       outputs=[f"{run}/runs.json", f"{run}/expert_e2e.json"], inputs=[CD, "tools/phoenix/breakout_drive.py", routing, "tools/wildfire/expert_e2e/routing.py", "tools/wildfire/expert_e2e/__init__.py"],
                       purpose=f"expert-matmul reference at layer {layer_i}: the engine's own DP4A, INT8 MMQ and native NVFP4 expert paths on the pack's real blobs, one set of activations and routed ids, against the float64 reference over the same dequantized weights, M = 64 to 4096 tokens",
                       decisive="which path is closer to the float64 reference (MMQ or native FP4), by how much, and does the error of a path depend on the token count M (the chunk size) when the kernel family is held fixed?",
                       extra={"layer": layer_i}))
    ids8 = sc.ids_path("ramp_1024")
    pre = [1049, 1050, 1051, 1052]
    add(bc.gen_cell("CV-S109-state", "S2", ids=ids8, flags=S109_PRE, max_new=4, runs=1, dumps=["--dump-residual", "--dump-mixed"], worst=240,
                    variants=["c256:set:--prefill=256", "c1024:set:--prefill=1024", "c8192:set:--prefill=8192", "c256fx:set:--prefill=256;add:--diag-fixed-experts", "c8192fx:add:--diag-fixed-experts"],
                    purpose="S1-09 state at the failing prompt (1,052 tokens): final residual and head input of chunk 256 (MMQ only), 1024 and 8192 (native FP4), and the fixed-expert arms of 256 and 8192; spec off, same KV",
                    decisive="is the state at the end of the prompt chunk-size dependent, and does it split by kernel family (256 against 1024 and 8192) or by chunk size within the native family (1024 against 8192)?"))
    add(bc.dx_cell("CV-S109-dx-c8192-a", "S2", chunk="8192", ppl_t=1, purpose="teacher-forced scores of the S1-09 forced stream at chunk 8192 (the preferred diagnostic prefill), no drafting, repeat a",
                   decisive="how far is chunk 8192 from chunk 256 and from chunk 1024, row by row, and is it bitwise repeatable?"))
    add(bc.dx_cell("CV-S109-dx-c8192-b", "S2", chunk="8192", ppl_t=1, purpose="the same at chunk 8192, repeat b", decisive="is the chunk-8192 forced-stream score bitwise repeatable?"))
    # the routing arm: the doorbell trace is written only when the CPU expert pool is dispatched (src/models/qwen4exp/load/engine_local.cpp drive_pool), so a resident-experts run writes nothing; --expert-cache 0 sends every expert through the pool
    add(bc.gen_cell("CV-S109-routing", "S2", ids=ids8, flags=S109_PRE[:S109_PRE.index("--prefill") + 1] + ["1024"] + S109_PRE[S109_PRE.index("--prefill") + 2:] + ["--expert-cache", "0"], max_new=4, dumps=["--dump-routing"],
                    variants=["c256:set:--prefill=256", "c8192:set:--prefill=8192"], worst=600,
                    purpose="routing evidence by a working path: every expert through the CPU pool (--expert-cache 0, whose doorbell the trace reads) at chunk 1024, 256 and 8192; a different arithmetic condition from the GPU-resident runs, used for ROUTING only",
                    decisive="are the routed expert ids of the prompt identical across chunk sizes (routing divergence ruled in or out), and is the dump non-empty on this path?"))
    for cid, pack, label in (("CV-MTP-old", "R0", "the R0 drafter (the old MTP)"), ("CV-MTP-new", "M12", "the MTP1207 drafter (new MTP)")):
        add(spec_cell(cid, "S3", engine="U7", pack=pack, items="novel_code-8K-0,debugging-8K-0,reasoning-8K-0,tool_selection-8K-0", label="8K", depths=[2, 4, 8], ctx=12288, worst=420,
                      purpose=f"MTP at spec depths 2, 4 and 8 with {label}: same U7 engine, flags, prompts and sampling; natural acceptance, committed tokens per window, drafter latency and committed tokens per window millisecond from the draft log",
                      decisive="does the MTP1207 drafter accept more, commit more tokens per verification window, and cost less per committed token than R0's, at depth 2, 4 and 8?"))
    # hc8: the candidate pack against R0 (CPU, read-only on both packs)
    hc8 = [PY, "tools/mtp1207/hc8_verify.py", "--base", "${FOXFIRE_PACK}", "--new", "${FOXFIRE_PACK_MTP1207}", "--out", f"{sc.cell_dir('CV-MTP-hc8')}/hc8_verify.json"]
    add(bench_cell("CV-MTP-hc8", "S0", engine="U7", kind="hc8", argv=hc8, outputs=[f"{sc.cell_dir('CV-MTP-hc8')}/hc8_verify.json"], inputs=["tools/mtp1207/hc8_verify.py"], worst=180, pack="R0",
                   purpose="the regenerated hc8 section of the MTP1207 pack against R0's, byte for byte on the host, and every other section by its header digest", decisive="is MTP1207 a drafter-only change of R0 (is hc8 identical in every target-layer block)?"))
    # ======================================================================================================================= W4: HAWKEYE2 pooled memory and bounded MTP
    gt = lambda t, extra=(): [f"{bc.root_of('GT')}/bin/{t}", *extra]    # noqa: E731
    for t, args in (("conversation_snapshot_test", ()), ("qsa_scores_parity", ("20",))):
        cid = f"CV-HW-{t.replace('_', '-')}"
        add(bench_cell(cid, "P1", engine="GT", kind="gputest", argv=gt(t, args), outputs=[], inputs=[], worst=120, pack=None, extra={"test": t, "args": list(args)},
                       purpose=f"the compiled GPU test {t} of the HAWKEYE2 source (pooled indexer ownership and conversation snapshot save/restore with the FP8 indexer; scoring parity with the FP32 reference)" if t.startswith("conv") else
                       "the compiled GPU test qsa_scores_parity (FP8 scoring against the FP32 reference over the same pooled keys)",
                       decisive="does the test pass on the 5090 (exit 0; exit 77 is a skip and is recorded as not run)?"))
    add(pool_cell("CV-HW-pool-fp32", "P2", engine="HW", indexer="fp32", worst=240, purpose="HAWKEYE2, FP32 indexer: serve mode, a fresh server for 1, 2, 4 and 6 configured slots, the same number of sessions active at once (4K occupied each)",
                  decisive="what does the engine allocate for the first slot and for each further slot, with the FP32 indexer?"))
    add(pool_cell("CV-HW-pool-fp8", "P2", engine="HW", indexer="fp8", worst=240, purpose="HAWKEYE2, FP8 indexer: the same arms as CV-HW-pool-fp32 (same engine binary)",
                  decisive="how much of the per-slot allocation does the FP8 indexer save in serve mode (the pooled allocation of patch 0040)?"))
    for ctx_name, w in (("64k", 180), ("128k", 210)):
        for ix in ("fp32", "fp8"):
            add(ret_cell(f"CV-HW-ret-{ix}-{ctx_name}", "R1", indexer=ix, ctx_name=ctx_name, worst=w))
    for ix in ("fp32", "fp8"):
        add(ret_cell(f"CV-HW-ret-{ix}-256k", "R2", indexer=ix, ctx_name="256k", worst=240, requires=["CV-HW-mem256"]))
    for ix in ("fp32", "fp8"):
        fl = ["--indexer-fp8"] if ix == "fp8" else []
        add(occ_cell(f"CV-HW-occ-{ix}-64k", "P4", engine="HW", kv="nvfp4", ctx_name="64k", levels="1,2,4,6", repeats=1, worst=360, flags_extra=fl,
                     purpose=f"HAWKEYE2 {ix.upper()} indexer, serve mode, occupied 64K, 1/2/4/6 sessions simultaneously active", decisive="how many simultaneous 64K sessions fit with this indexer, and what does the FP8 saving buy?"))
    s_snap = F0 + ["--spec", "2", "--kv", "nvfp4", "--max-running", "2", "--prompt-cache", "6", "--prompt-cache-root", "2048", "--indexer-fp8"]
    add(_tag(bc.regress_cell("CV-HW-snapshot", "P5", engine="HW", pack="R0", flags=s_snap, scenarios="prefix-reuse-4k,prefix-reuse-8k,six-sessions", ctx=16384, worst=360,
                             purpose="HAWKEYE2 FP8 indexer: shared-prefix reuse, parked conversation restoration and six simultaneous sessions against their solo runs",
                             decisive="is a restored or shared state with the FP8 indexer bitwise the state of the solo run (snapshot restoration and session isolation)?")))
    # bounded MTP (#1798): allocation, acceptance and output correctness, rollback
    MS = F0 + ["--spec", "2", "--prefill", "1024", "--kv", "nvfp4"]
    gs = f"{sc.FIRSTLIGHT}/greedy_short.txt"
    variants = []
    for ctx_k, ctx in (("64k", 65536), ("128k", 131072)):
        for w in (0, 2048, 4096, 8192):
            variants.append(f"x{ctx_k}-mw{w}:set:--max-context={ctx};set:--mtp-window={w}")
    variants.insert(0, "x32k-mw0:set:--max-context=32768;set:--mtp-window=0")
    add(bc.gen_cell("CV-MW-mem", "M1", engine="MW", ids=gs, flags=MS + ["--mtp-window", "0"], max_new=2, max_context=8192, variants=variants, worst=240,
                    purpose="#1798 repair (--mtp-window with no --kv-resident): the engine's allocation at 64K and 128K allocated context for draft windows 0 (unbounded), 2048, 4096 and 8192",
                    decisive="does the repaired engine bound the drafter KV (bytes per window) without streaming, and how large is the saving at 64K and 128K?"))
    add(bc.gen_cell("CV-MS-u7-c133", "M1", engine="U7", ids=gs, flags=MS + ["--mtp-window", "0"], max_new=2, max_context=8192,
                    variants=[f"x{k}:set:--max-context={v}" for k, v in (("32k", 32768), ("64k", 65536), ("128k", 131072))], worst=180,
                    purpose="memory control on the CUDA 13.3 U7 engine: the same allocation points (32K, 64K, 128K allocated context, NVFP4, MTP, unbounded drafter) as the 13.5 repaired engine's window-0 arms of CV-MW-mem",
                    decisive="is the 13.5 build's allocation at 64K and 128K byte-identical to 13.3's (the memory line the CUDA comparison could not evaluate)?"))
    add(spec_cell("CV-MW-accept", "M2", engine="MW", pack="R0", items="novel_code-32K-0,repo_copy-32K-0", label="32K", depths=[2], windows=[0, 2048, 4096, 8192], ctx=40960, worst=360,
                  purpose="#1798: speculation at an occupied 32K context with draft windows 0 (unbounded), 2K, 4K and 8K on the repaired engine: acceptance, committed tokens per window and the generated text of every arm",
                  decisive="does a bounded draft window change the committed output (it must not) and what does it cost in acceptance?"))
    add(_tag(bc.regress_cell("CV-MW-rollback", "M3", engine="MW", pack="R0", flags=F0 + ["--spec", "2", "--kv", "nvfp4", "--max-running", "2", "--mtp-window", "2048"],
                             scenarios="spec-rejection,prefix-reuse-8k,ple-reused-slot", ctx=16384, worst=300,
                             purpose="#1798: natural draft rejection (rollback), shared-prefix reuse and slot reuse with a 2K draft ring on an 8K prompt, each against its solo run",
                             decisive="does a rejected draft or a reused slot change any output when the drafter holds only a 2K ring?")))
    return c
WINDOWS = {1: ["S0", "S3"], 2: ["G1", "G2", "G3"], 3: ["H1", "H2", "H3", "H4"], 4: ["S1", "S2"], 5: ["P1", "P2", "P4", "P5", "M1", "M2", "M3", "R1", "R2"]}
NAMES = {1: "MTP1207 old versus new drafter (first)", 2: "GRIDLOCK occupied-context scaling (native decode)", 3: "GRIDLOCK speculation, 128K, packed-kernel trace, discriminating batch check",
         4: "S1-09 numerical investigation", 5: "HAWKEYE2 pooled memory and retrieval, GPU tests, bounded MTP cache (#1798)"}
# window -> {layer: (gate id, cell whose verdict is read, min free MiB, sessions)}: a CPU step after that layer's gate decides whether the conditional cells run
MEMGATES = {3: {"H1": ("CV-GL-mem128", "CV-GL-spec-ba-64k-hi", 2048, 6)}, 5: {"R1": ("CV-HW-mem256", "CV-HW-ret-fp32-128k", 3584, 1)}}
_CACHE: dict = {}
def cells() -> dict[str, dict]:
    if "c" not in _CACHE:
        _CACHE["c"] = build()
    return _CACHE["c"]
def gate_cell(layer: str, plan_id: str, targets: list[str]) -> dict:
    cs = cells()
    used = sorted({cs[t]["engine_key"] for t in targets})
    argv = [PY, CV, "gate", "--record-only", "--run-root", RUN, "--plan-id", plan_id, "--layer", layer, "--cells", ",".join(targets)]
    for k in used:
        argv += ["--engine", f"{k}={bc.root_of(k)}={ENGINES[k]['bin_sha256']}"]
    x = bc._bv_cpu(f"gate-{layer}", argv, [f"{RUN}/gates/{t}.verdict.json" for t in targets], f"records one verdict per target ({', '.join(targets)}); exit 0 whatever the verdicts",
                   bc.GATE_NSYS_S if layer == "H2" else bc.GATE_S)
    x["feat"] = FEAT
    x["inputs"] = sorted(set(x["inputs"] + [CV, "tools/phoenix/breakout_validate.py"]))
    return x
def mem_gate_cell(plan_id: str, gate_id: str, cell: str, min_free: int, sessions: int) -> dict:
    """CPU step after the layer that holds `cell`: `pass` only when that cell recorded its sessions and kept at least `min_free` MiB free at its minimum, else `not_promising`, which the guards of the dependent
    cells read as a failed dependency and skip. (CV-GL-mem128: the 128K cell holds fewer cells than six 64K slots. CV-HW-mem256: a 256K prompt needs about the KV of two 128K ones.)"""
    argv = [PY, CV, "memgate", "--run-root", RUN, "--plan-id", plan_id, "--gate-id", gate_id, "--cell", cell, "--min-free-mib", str(min_free), "--sessions", str(sessions)]
    x = bc._bv_cpu(gate_id, argv, [f"{RUN}/gates/{gate_id}.verdict.json"], f"pass when {cell} recorded {sessions} session(s) and its minimum free VRAM stays at least {min_free:,} MiB", bc.SMALL_S)
    x["feat"] = FEAT
    x["inputs"] = sorted(set(x["inputs"] + [CV, "tools/phoenix/breakout_validate.py"]))
    return x

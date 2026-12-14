#!/usr/bin/env python3
"""FOXFIRE BREAKOUT: the compact GPU campaign as data (CPU only; starts nothing). Cells are built exactly like stage1_cells.py's: the same guard (stage1_validate.py guard, failure-tolerant
ordering), the same drivers (breakout_drive.py, the stage1_drive.py copy with `add:` and per-run dumps; server_regress_breakout.py; agent_load), the same gate/pre steps and the same certified generator path (gen_breakout.py ->
gen_stage1_reforge). No new framework: one cell table, one validator kind (`record`, breakout_validate.py), three engines.
Everything here is DIAGNOSTIC and UNQUALIFIED: no verdict is a qualification pass. Original Stage 1 verdicts (S1-06 fail, S1-09 fail, S1-11 fail) are retained and the corrected
cells are appended under their own ids (BO-*).
Engines: U7 = UP07-R0D (8ca94396, baseline, never changed); BA = UP07-BATCH-A rebuilt from its renamed drv (new bin hash, see ENGINES); HW = UP07-HAWKEYE2 (dda21214; replaces UP07-HAWKEYE d6c2bf3f, which already carried the four #1739 follow-up commits).
Windows: W1 (U7: S1-09 isolation with S1-06 corrected scoring, then the prefill sweep; executed, its plan is regenerated only because its bound validator changed) and W2 (memory slopes on U7 and
HW2 with FP32 and FP8 indexer arms and a pooled-allocation probe, S1-11 corrected, prompt plumbing, GRIDLOCK on U7 and BA, and the 128K prefill that W1's gate-B timeout prevented)."""
from __future__ import annotations
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import stage1_cells as sc  # noqa: E402
import stage1_engine_grammar as eg  # noqa: E402
import preflight  # noqa: E402
OUT = "results/phoenix/breakout"
ENGINES_FILE = ROOT / OUT / "engines.json"
ENGINES = json.loads(ENGINES_FILE.read_text())          # key -> bin_sha256, store_path, closure_manifest, drv, label
PY, RUN, PROFILE = sc.PY, sc.RUN, sc.PROFILE
DRIVER = "tools/phoenix/breakout_drive.py"      # stage1_drive.py is a bound input of the Stage 1 plans and stays unchanged
PACK_VAR = sc.PACK_VAR
F0 = ["--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--eos-ids", "248046,248044"]
IDS_DIR = f"{OUT}/ids"
NSYS = ["${FOXFIRE_NSYS_BIN}", "profile", "--trace=cuda,nvtx,osrt", "--cuda-graph-trace=node", "--sample=none", "--cpuctxsw=none", "--duration=150", "--force-overwrite=true", "--export=sqlite"]
PORT = sc.PORT
GL_MAX_RUNNING, GL_SEED, GL_REPEATS = 6, 20260101, 3          # gen_gridlock_u7_cells: the agent_load `conc` pattern, seed and --max-running, unchanged
GRIDLOCK_WL = "results/wildfire/firebreak/workloads"
def bin_of(key: str) -> str:
    return "${FOXFIRE_ENGINE_BIN_" + key + "}"
def root_of(key: str) -> str:
    return "${FOXFIRE_ENGINE_ROOT_" + key + "}"
# ------------------------------------------------------------------------------------------------------------------------ derived inputs (deterministic; hashed by the generator)
DERIVED = {  # name -> (source ids file under results/wildfire/ids, leading ids kept); the cold unique 32K prompts of the prefill sweep are two different workloads
    "pf32k/coding_32K": ("coding_32K", None), "pf32k/reasoning_32K": ("reasoning_32K", None)}
def derived_ids() -> dict[str, str]:
    import re
    out = {}
    for name, (src, n) in DERIVED.items():
        toks = re.findall(r"-?\d+", (ROOT / sc.WILDFIRE_IDS / f"{src}.txt").read_text())
        out[f"{IDS_DIR}/{name}.txt"] = ",".join(toks[:n] if n else toks) + "\n"
    return out
# ------------------------------------------------------------------------------------------------------------------------ cell builders
def _cell(cid: str, layer: str, *, kind: str, engine: str, mode: str, argv: list, outputs: list, inputs: list, worst: int, purpose: str, decisive: str, pack: str | None,
          wrapper: list | None = None, flags: list | None = None, evidence_class: str = "runtime dispatch", extra: dict | None = None) -> dict:
    c = {"id": cid, "feat": "FOXFIRE-BREAKOUT", "kind": f"breakout-{kind}", "engine_key": engine, "mode": mode, "argv": argv, "wrapper": wrapper, "outputs": outputs,
         "inputs": sorted(set(inputs + ["tools/phoenix/breakout_validate.py", sc.VALIDATOR])), "est_s": max(1, worst // 3), "worst_s": worst, "evidence_class": evidence_class,
         "assertions": [f"DIAGNOSTIC AND UNQUALIFIED: {purpose}", f"decisive question: {decisive}",
                        f"gate-{layer} runs `breakout_validate.py` over this cell and writes gates/{cid}.verdict.json (verdict recorded; missing or malformed evidence fails, a measurement never does)"],
         "acceptance": ["evidence files exist, the guard recorded return code 0 and every declared quantity parses; the measured values are the result"],
         "workload": {"pack": pack, "flags": flags or [], "depends_on": [], "layer": layer, "purpose": purpose, "decisive_question": decisive}}
    c.update(extra or {})
    if mode == "generate":
        c["wrapper"] = sc.guard(cid, worst) + list(wrapper)
    elif mode == "serve":
        c["argv"] = sc.guard(cid, worst) + list(argv)
    return c
def _requires(c: dict, cells: list[str]) -> dict:
    """Re-guard with in-plan dependencies (stage1_validate guard --requires)."""
    key = "wrapper" if c["mode"] == "generate" else "argv"
    g = c[key]
    i = g.index("--cell")
    t = g.index("--timeout")
    if "--requires" in g:
        j = g.index("--requires")
        g[j + 1] = ",".join(cells)
    else:
        g[t:t] = ["--requires", ",".join(cells)]
    c["workload"]["depends_on"] = cells
    return c
def ids_info(path_or_dir: str) -> tuple[list[str], list[str]]:
    """(ids source files, driver ids options) of an ids file or directory under the repo (derived files are generated, so they need not exist yet)."""
    d = derived_ids()
    if path_or_dir.endswith(".txt"):
        return [path_or_dir], ["--ids-file", path_or_dir]
    files = sorted(p for p in d if p.startswith(path_or_dir + "/"))
    return files, ["--ids-dir", path_or_dir]
def n_ids(path: str) -> int:
    import re
    d = derived_ids()
    text = d[path] if path in d else (ROOT / path).read_text()
    return len(re.findall(r"-?\d+", text))
def _ctx(files: list[str], max_new: int, slack: int = 0) -> int:
    need = max(n_ids(p) for p in files) + max_new + preflight.ctx_slack(sc.ENGINE_KEY) + slack
    return -(-need // 1024) * 1024
def gen_cell(cid: str, layer: str, *, engine: str = "U7", pack: str = "R0", ids: str, flags: list[str], max_new: int, variants: list[str] = (), runs: int = 1, worst: int, purpose: str,
             decisive: str, dumps: list[str] = (), nsys_out: str | None = None, extra_outputs: list[str] = (), max_context: int | None = None) -> dict:
    """A generate-mode cell: breakout_drive.py generate over an ids file or directory, variants as `name:ops`, engine flags explicit (no hidden --prefill)."""
    files, ids_opt = ids_info(ids)
    fl = list(flags) + ["--max-new", str(max_new)]
    for d in dumps:
        fl += [d, f"{RUN}/{cid}/{d[2:]}.bin"]
    fl += ["--max-context", str(max_context or _ctx(files, max_new))]
    first = files[0]
    argv = eg.bind_inputs(fl, PACK_VAR[pack], first)            # generate-mode argv is the flag list: the generator prepends wrapper and engine binary (gen_campaign_f.cell_command)
    wrapper = [PY, DRIVER, "generate", "--cell-id", cid, "--out", sc.cell_dir(cid), *ids_opt, "--runs", str(runs)] + sum([["--variant", v] for v in variants], []) + ["--"]
    if nsys_out:
        wrapper += NSYS + ["-o", f"{RUN}/{cid}/{nsys_out}", "--"]
    names = ["base"] + [v.split(":", 1)[0] for v in variants]
    n_files = len(files)
    stems = [f"{pathlib.Path(f).stem}.{n}.r{k}" for f in files for n in names for k in range(1, runs + 1)]
    outs = [f"{sc.cell_dir(cid)}/runs.json"] + [f"{sc.cell_dir(cid)}/{s}.{e}" for s in stems for e in ("stdout", "stderr")]
    outs += [f"{sc.cell_dir(cid)}/{s}.{d[2:]}.bin" for s in stems for d in dumps]
    if nsys_out:
        outs += [f"{sc.cell_dir(cid)}/{nsys_out}.nsys-rep", f"{sc.cell_dir(cid)}/{nsys_out}.sqlite"]
    outs += list(extra_outputs)
    return _cell(cid, layer, kind="generate", engine=engine, mode="generate", argv=argv, wrapper=wrapper, outputs=outs, inputs=[DRIVER] + files, worst=worst, purpose=purpose, decisive=decisive,
                 pack=pack, flags=fl, extra={"breakout": {"ids": ids, "variants": names, "runs": runs, "n_ids_files": n_files, "nsys": bool(nsys_out), "dumps": list(dumps)}})
def dx_cell(cid: str, layer: str, *, chunk: str, ppl_t: int, purpose: str, decisive: str, worst: int = 180) -> dict:
    """Teacher-forced scoring of the S1-09 forced stream through the engine's supported no-drafting scorer (--serve stdin `GEN 1 score=N score_top=K ppl_t=T`, rows to --ppl-out):
    the supported path for S1-06 and for the S1-09 forced-continuation A/B, with speculation OFF (--spec 0)."""
    fl = F0 + ["--spec", "0", "--prefill", chunk, "--kv", "fp16", "--max-new", "64"]
    tsv = f"{sc.cell_dir(cid)}/score.tsv"
    eng = [bin_of("U7"), "--serve", "--model", PACK_VAR["R0"], *fl, "--max-context", "2048", "--expert-profile", PROFILE, "--ppl-out", tsv]
    feed = [PY, "tools/wildfire/serve_stdin.py", "--gen", f"GEN 1 temperature=0 score={sc.DX_SCORE_FROM} score_top={sc.DX_TOP} ppl_t={ppl_t}", "--ids-file", sc.DX_IDS, "--out-dir", sc.cell_dir(cid),
            "--timeout", str(worst - sc.GUARD_SLACK_S - 10), "--require-done", "--require-file", tsv, "--"]
    return _cell(cid, layer, kind="score", engine="U7", mode="serve", argv=feed + eng, outputs=[tsv], inputs=[sc.DX_IDS, "tools/wildfire/serve_stdin.py", "tools/wildfire/agreement_parse.py",
                 PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")], worst=worst, purpose=purpose, decisive=decisive, pack="R0", flags=fl, evidence_class="measured numerical correctness",
                 extra={"mkdirs": [sc.cell_dir(cid)], "breakout": {"chunk": chunk, "ppl_t": ppl_t, "spec": 0}})
def server_argv(engine: str, pack: str, flags: list[str], ctx: int, extra: list[str] = ()) -> list[str]:
    return [bin_of(engine), "serve", PACK_VAR[pack], "--python", "${FOXFIRE_SERVE_PY}/bin/python3", "--port", str(PORT), "--max-context", str(ctx), *flags, "--expert-profile", PROFILE, *extra]
def regress_cell(cid: str, layer: str, *, engine: str, pack: str, flags: list[str], scenarios: str, ctx: int, worst: int, purpose: str, decisive: str, extra_server: list[str] = (),
                 settle: bool = False) -> dict:
    run = sc.cell_dir(cid)
    client = [PY, DRIVER, "serve-regress", "--cell-id", cid, "--out", run, "--scenarios", scenarios, "--base-url", f"http://127.0.0.1:{PORT}"]
    ins = [DRIVER] + [f"tools/wildfire/{n}" for n in ("server_regress_breakout.py", "server_regress/runner_breakout.py", "server_regress/breakout.py", "server_regress/scenarios.py", "server_regress/client.py",
                                                     "server_regress/compare.py", "server_regress/workload.py", "spec_counters.py")]
    outs = [f"{run}/runs.json", f"{run}/ref/reference.json", f"{run}/run/run.json"] + [f"{run}/run/{s}.json" for s in scenarios.split(",")]
    c = _cell(cid, layer, kind="regress", engine=engine, mode="serve", argv=client + ["--"] + server_argv(engine, pack, flags, ctx, extra_server), outputs=outs,
              inputs=ins + [PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")], worst=worst, purpose=purpose, decisive=decisive, pack=pack, flags=flags, evidence_class="measured numerical correctness",
              extra={"breakout": {"scenarios": scenarios.split(",")}})
    return c
def gridlock_cell(cid: str, layer: str, *, engine: str, kv: str, ctx: int, n: int, purpose: str, decisive: str, worst: int = 420, pack: str = "R0") -> dict:
    """agent_load `conc` burst at level n against a fresh server (gen_gridlock_u7_cells.build_cell, without --prefill: the engine default chunk), speculation off, six slots configured."""
    run = sc.cell_dir(cid)
    flags = F0 + ["--spec", "0", "--kv", kv, "--max-running", str(GL_MAX_RUNNING)]
    client = [PY, "tools/wildfire/agent_load.py", "--base-url", f"http://127.0.0.1:{PORT}", "--out", run, "--burst", "conc", "--levels", str(n), "--repeats", str(GL_REPEATS), "--seed", str(GL_SEED),
              "--workloads", GRIDLOCK_WL, "--"]
    outs = [f"{run}/requests.json", f"{run}/server.stdout", f"{run}/report.json"]
    return _cell(cid, layer, kind="gridlock", engine=engine, mode="serve", argv=client + server_argv(engine, pack, flags, ctx), outputs=outs,
                 inputs=["tools/wildfire/agent_load.py", "tools/wildfire/gridlock_accounting.py", "tools/wildfire/throughput_accounting.py", f"{GRIDLOCK_WL}/workloads.json",
                         PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")], worst=worst, purpose=purpose, decisive=decisive, pack=pack, flags=flags,
                 extra={"workload": {"pack": pack, "flags": flags, "depends_on": [], "layer": layer, "purpose": purpose, "decisive_question": decisive, "kv": kv, "max_context": ctx, "sessions": n,
                                     "seed": GL_SEED, "repeats": GL_REPEATS, "max_running": GL_MAX_RUNNING}, "breakout": {"kv": kv, "ctx": ctx, "sessions": n}})
def batch_check_cell(cid: str, layer: str, *, engine: str, kv: str, n: int, purpose: str, decisive: str, worst: int = 300) -> dict:
    """The engine's own bitwise solo-versus-company parity check (`--diag-batch-check`, N sessions, windows of --spec 4): the segmented batch attention parity on the real model."""
    fl = F0 + ["--spec", "4", "--kv", kv, "--max-running", str(n), "--diag-batch-check", "--max-new", "32"]
    ids = f"{sc.FIRSTLIGHT}/greedy_short.txt"
    fl += ["--max-context", str(_ctx([ids], 32))]
    argv = eg.bind_inputs(fl, PACK_VAR["R0"], ids)
    wrapper = [PY, DRIVER, "generate", "--cell-id", cid, "--out", sc.cell_dir(cid), "--ids-file", ids, "--runs", "1", "--"]
    outs = [f"{sc.cell_dir(cid)}/runs.json", f"{sc.cell_dir(cid)}/greedy_short.base.r1.stdout", f"{sc.cell_dir(cid)}/greedy_short.base.r1.stderr"]
    return _cell(cid, layer, kind="parity", engine=engine, mode="generate", argv=argv, wrapper=wrapper, outputs=outs, inputs=[DRIVER, ids], worst=worst, purpose=purpose, decisive=decisive,
                 pack="R0", flags=fl, evidence_class="measured numerical correctness", extra={"breakout": {"kv": kv, "sessions": n}})
def cut_cell(cid: str, layer: str, *, worst: int = 180) -> dict:
    """Generate-mode prompt plumbing evidence through the supported serve-stdin path: the engine's log must show the prompt it was given (`cut=`)."""
    fl = F0 + ["--spec", "2", "--kv", "fp16", "--max-new", "16"]
    ids = f"{sc.FIRSTLIGHT}/greedy_short.txt"
    eng = [bin_of("U7"), "--serve", "--model", PACK_VAR["R0"], *fl, "--max-context", "1024", "--expert-profile", PROFILE]
    feed = [PY, "tools/wildfire/serve_stdin.py", "--gen", "GEN 16 temperature=0", "--ids-file", ids, "--out-dir", sc.cell_dir(cid), "--timeout", str(worst - sc.GUARD_SLACK_S - 10), "--require-done", "--require-ids", "16", "--"]
    return _cell(cid, layer, kind="plumbing", engine="U7", mode="serve", argv=feed + eng, outputs=[f"{sc.cell_dir(cid)}/serve_stdin.json"], inputs=[ids, "tools/wildfire/serve_stdin.py"],
                 worst=worst, purpose="S1-04 `cut=` evidence through the supported serve-stdin path instead of generate mode",
                 decisive="does the current engine report `cut=` for a plain ids prompt (missing instrumentation is recorded, never a numerical failure)?", pack="R0", flags=fl,
                 evidence_class="engine-log claim", extra={"mkdirs": [sc.cell_dir(cid)], "breakout": {"ids": ids}})
# ------------------------------------------------------------------------------------------------------------------------ the campaign
S109_IDS = sc.ids_path("ramp_1024")
# generate mode refuses --spec < 2 (cli_conformance, stage1_cells READING d/e): drafting is disabled there by --mtp-max-t 1 (windows of one row, no draft tokens); the --serve scorers use --spec 0
NODRAFT = ["--spec", "2", "--mtp-max-t", "1"]
S109 = F0 + NODRAFT + ["--prefill", "1024", "--kv", "fp16"]
PF = F0 + NODRAFT + ["--prefill", "256", "--kv", "nvfp4"]
def build() -> dict[str, dict]:
    c: dict[str, dict] = {}
    def add(x):
        c[x["id"]] = x
        return x
    # ---- A. S1-09 isolation (spec off, fp16 KV on both arms, same prompt tokens, forced stream, repeats, fixed-experts arms, stage dumps, real kernel families)
    add(gen_cell("BO-09-ab", "A", ids=S109_IDS, flags=S109, max_new=64, runs=2, variants=["c256:set:--prefill=256", "fx1024:add:--diag-fixed-experts", "fx256:set:--prefill=256;add:--diag-fixed-experts"],
                 dumps=["--dump-routing", "--dump-residual", "--dump-mixed"], worst=600,
                 purpose="S1-09 earliest divergent stage: chunk 1024 vs 256, spec off, same KV, same ids, two repeats per arm, free and fixed expert placement, routing / final residual / head-input dumps",
                 decisive="at which stage (routed expert ids, final residual, head input, tokens) do chunk 1024 and 256 first differ, and does fixed expert placement remove the difference?"))
    for ch in ("1024", "256"):
        for rep in ("a", "b"):
            add(dx_cell(f"BO-09-dx-c{ch}-{rep}", "A", chunk=ch, ppl_t=1, purpose=f"teacher-forced scores of the S1-09 forced stream at chunk {ch}, no drafting (S1-06 scoring path), repeat {rep}",
                        decisive="is the forced-stream score bitwise repeatable at one chunk size, and how far apart are chunk 1024 and 256 row by row?"))
    add(dx_cell("BO-06-w3", "A", chunk="1024", ppl_t=3, purpose="the same scores at verification width 3 (speculative-window arithmetic) against width 1",
                decisive="does the width-3 verification arithmetic score the same stream differently from the supported width-1 scorer (S1-06 corrected: scoring vs verification correctness)?"))
    for ch in ("1024", "256"):
        add(gen_cell(f"BO-09-nsys-c{ch}", "A", ids=S109_IDS, flags=S109[:S109.index("--prefill") + 1] + [ch] + S109[S109.index("--prefill") + 2:], max_new=1, nsys_out="trace", worst=300,
                     purpose=f"node-level Nsight Systems trace of the 1,052-token prefill at chunk {ch} (real kernel families, not the startup label)",
                     decisive="which kernel families (MMQ, cuBLASLt algorithms, GDN chunk, hc, QSA) actually run, and do the two chunk sizes dispatch different families?"))
    # ---- B. prefill sweep: cold unique prompts, no hardcoded chunk
    chunks = ["1024", "2048", "4096", "8192", "16384"]
    add(gen_cell("BO-PF-32K", "B", ids=f"{IDS_DIR}/pf32k", flags=PF, max_new=16, variants=[f"c{x}:set:--prefill={x}" for x in chunks], worst=900,
                 purpose="prefill chunk sweep 256/1024/2048/4096/8192/16384 on two different cold 32K prompts (fresh process per run: no prefix reuse), NVFP4 KV, speculation off",
                 decisive="which chunk is fastest at 32K, does native FP4 prefill engage on UP07-R0D, and do the generated ids stay equal to the chunk-256 control?"))
    for ch in ("256", "4096"):
        add(gen_cell(f"BO-PF-nsys-c{ch}", "B", ids=f"{IDS_DIR}/pf32k/coding_32K.txt", flags=PF[:PF.index("--prefill") + 1] + [ch] + PF[PF.index("--prefill") + 2:], max_new=1, nsys_out="trace", worst=360,
                     purpose=f"node-level trace of the 32K prefill at chunk {ch}", decisive="which prefill kernel families run (MMQ, tensor-core dense, FP4 MMA), and where does chunk 4096 spend its time?"))
    add(gen_cell("BO-PF-rep", "B", ids=f"{IDS_DIR}/pf32k", flags=PF[:PF.index("--prefill") + 1] + ["4096"] + PF[PF.index("--prefill") + 2:], max_new=16, runs=2,
                 variants=["c8192:set:--prefill=8192", "c256:set:--prefill=256"], worst=900,
                 purpose="repeat of the promising chunks (4096 and 8192, FLIGHTCHECK E-A) with the 256 control, two runs each on both prompts",
                 decisive="are the chunk-4096/8192 rates reproducible within run-to-run noise and numerically stable (ids equal across repeats)?"))
    add(_requires(gen_cell("BO-PF-128K", "B2", ids=f"{sc.WILDFIRE_IDS}/coding_128K.txt", flags=PF[:PF.index("--prefill") + 1] + ["4096"] + PF[PF.index("--prefill") + 2:], max_new=8,
                           variants=[f"c{x}:set:--prefill={x}" for x in ("1024", "8192", "16384")], worst=360,
                           purpose="128K cold prefill at chunks 1024/4096/8192/16384 where memory and the 32K result permit (min free VRAM recorded)",
                           decisive="does 128K fit in 32 GiB with NVFP4 KV and resident experts, and does the best 32K chunk scale?"), ["BO-PF-32K"]))
    # ---- C. memory slopes (two or more allocated contexts, NVFP4, FP32 vs FP8 indexer) and the #1798 draft KV
    MS = F0 + ["--spec", "2", "--prefill", "1024", "--kv", "nvfp4"]
    gs = f"{sc.FIRSTLIGHT}/greedy_short.txt"
    ctxs = ["32768", "65536", "131072"]
    add(gen_cell("BO-MS-u7", "C", ids=gs, flags=MS, max_new=2, max_context=8192, variants=[f"x{int(x) // 1024}k:set:--max-context={x}" for x in ctxs] +
                 ["x64k-mw8k:set:--max-context=65536;set:--mtp-window=8192", "x128k-mw8k:set:--max-context=131072;set:--mtp-window=8192"], worst=400,
                 purpose="NVFP4 + FP32 indexer allocation at 8K/32K/64K/128K allocated context, plus --mtp-window 8192 (issue 1798) at 64K and 128K, UP07-R0D, MTP loaded",
                 decisive="what are the measured NVFP4 KV and drafter-KV slopes in bytes per position, and does --mtp-window bound the drafter KV without --kv-resident?"))
    add(gen_cell("BO-MS-hw", "C", engine="HW", ids=gs, flags=MS + ["--indexer-fp8"], max_new=2, max_context=8192, variants=[f"x{int(x) // 1024}k:set:--max-context={x}" for x in ctxs], worst=300,
                 purpose="NVFP4 + FP8 indexer (--indexer-fp8, UP07-HAWKEYE) allocation at 8K/32K/64K/128K allocated context",
                 decisive="how many bytes per position does the FP8 indexer save at NVFP4, measured, and what six-agent context does the card hold?"))
    add(gen_cell("BO-MS-hw-fp32", "C", engine="HW", ids=gs, flags=MS, max_new=2, max_context=8192, variants=[f"x{int(x) // 1024}k:set:--max-context={x}" for x in ctxs], worst=300,
                 purpose="NVFP4 + FP32 indexer (no --indexer-fp8) allocation on the SAME HAWKEYE2 binary as BO-MS-hw, at 8K/32K/64K/128K allocated context",
                 decisive="how much of the indexer saving is the FP8 representation and how much is the newer engine (compare BO-MS-hw-fp32 with BO-MS-u7 and with BO-MS-hw)?"))
    add(gen_cell("BO-MS-hw-pool", "C", engine="HW", ids=gs, flags=MS + ["--max-running", "1"], max_new=2, max_context=16384, worst=150,
                 variants=["mr2:set:--max-running=2", "mr4:set:--max-running=4", "fp8-mr1:add:--indexer-fp8", "fp8-mr4:add:--indexer-fp8;set:--max-running=4"],
                 purpose="actual multi-session pooled allocation probe on HAWKEYE2: 1, 2 and 4 slots at 16K allocated context, FP32 indexer (base arms) and FP8 indexer (1 and 4 slots; `add:` because `del:` would also remove the next token of a switch) (allocation only, sessions are not decoded concurrently)",
                 decisive="what does the engine allocate per extra slot (main KV, drafter KV, verify window, expert cache) and how does the FP8 indexer change the pooled allocation?"))
    c["BO-MS-hw"]["breakout"]["indexer"] = "fp8"
    c["BO-MS-hw-fp32"]["breakout"]["indexer"] = "fp32"
    c["BO-MS-hw-pool"]["breakout"]["pool_probe"] = True
    # ---- D. corrected retests of S1-11 and prompt plumbing (original failed verdicts retained)
    s11 = F0 + ["--spec", "2", "--kv", "fp16", "--max-running", "2", "--prompt-cache", "6", "--prompt-cache-root", "2048"]
    add(regress_cell("BO-11-prefix", "D", engine="U7", pack="R0", flags=s11, scenarios="prefix-reuse-4k,prefix-reuse-8k", ctx=16384, worst=600,
                     purpose="S1-11 corrected: identical 4K and 8K system prefixes, different questions, chat API, fixed reasoning_effort none, prompt-cache-root 2048",
                     decisive="are same-conversation continuation, cross-conversation shared-prefix reuse (>= 1,024-token head), parked restoration and API cached_tokens reporting each healthy?"))
    add(cut_cell("BO-04-cut", "D"))
    # ---- E. GRIDLOCK on the existing compiled candidate (U7 control vs BATCH-A), no competing implementation stacked
    add(gridlock_cell("BO-GL-u7-nvfp4-n1", "E", engine="U7", kv="nvfp4", ctx=16384, n=1, purpose="1-session NVFP4 control (U7)", decisive="what is the single-stream NVFP4 server decode rate at this context?"))
    add(gridlock_cell("BO-GL-u7-nvfp4-n2", "E", engine="U7", kv="nvfp4", ctx=16384, n=2, purpose="2-session unpatched NVFP4 (U7, slots take turns)", decisive="does aggregate decode collapse with two NVFP4 sessions on the baseline?"))
    add(gridlock_cell("BO-GL-ba-nvfp4-n2", "E", engine="BA", kv="nvfp4", ctx=16384, n=2, purpose="2-session patched NVFP4 (UP07-BATCH-A, PR 1554 rotated 4-bit batch windows)",
                      decisive="does BATCH-A recover the 2-session aggregate rate, with the same prompts, seed and --max-running?"))
    add(gridlock_cell("BO-GL-u7-int8-n2", "E", engine="U7", kv="int8", ctx=16384, n=2, purpose="2-session INT8 packed control (U7: int8 has batch kernels at the baseline)",
                      decisive="what does packed 2-session decode give without any patch, as the ceiling BATCH-A should approach?"))
    add(batch_check_cell("BO-GL-parity-ba-n2", "E", engine="BA", kv="nvfp4", n=2, purpose="segmented batch attention parity on the real model: every session's windows alone vs in company, bitwise (BATCH-A, NVFP4, 2 sessions, spec windows 4)",
                         decisive="is BATCH-A's NVFP4 batch window bitwise equal to the same windows run alone?"))
    add(batch_check_cell("BO-GL-parity-u7-fp16-n2", "E", engine="U7", kv="fp16", n=2, purpose="the same check on the baseline's own packed path (FP16 resident), as the control that the check detects a packed path",
                         decisive="does the engine's own check pass on a packed baseline path (so a BATCH-A pass is not vacuous)?"))
    add(regress_cell("BO-GL-iso-ba", "E", engine="BA", pack="R0", flags=F0 + ["--spec", "2", "--kv", "nvfp4", "--max-running", "6"], scenarios="six-sessions,ple-reused-slot,spec-rejection", ctx=16384, worst=600,
                     purpose="sequence isolation and speculative rollback on BATCH-A: six simultaneous sessions, slot reuse after a solo decode, natural draft rejection, each against its solo run",
                     decisive="does any session's output change when it shares a batch window with others, or after a rejected draft?"))
    # conditional 4 and 6 sessions: run only when the 2-session BATCH-A result is promising (BO-GL-promise verdict, written by the gate)
    for n in (4, 6):
        add(_requires(gridlock_cell(f"BO-GL-ba-nvfp4-n{n}", "F", engine="BA", kv="nvfp4", ctx=16384, n=n, worst=480, purpose=f"{n}-session patched NVFP4 (conditional: BO-GL-promise)",
                                    decisive=f"does the BATCH-A aggregate rate keep scaling at {n} sessions?"), ["BO-GL-promise"]))
    return c
BV = "tools/phoenix/breakout_validate.py"
# CPU gate timeouts. W1's gate-B (10 s, the Stage 1 constant) was killed: it parses the 206 MB nsys export of BO-PF-nsys-c256 and needs about 42 s on esnixi (17 s locally). Layers that carry nsys
# evidence get 180 s (4.3x the measured 42 s); the other layers only read JSON and engine logs, kilobytes to a few MB (45 s, at least 9x their expected 5 s); decision, summary and import steps read a handful of small files.
GATE_NSYS_S, GATE_S, SMALL_S = 180, 45, 30
NSYS_LAYERS = ("A", "B")
PRIOR_SRC = "results/phoenix/breakout/prior/w1-BO-PF-32K.verdict.json"
PRIOR_SHA256 = "cf953ad55e7082986c265a1f217fb651fd6121e6320da132202e233d2e58c919"
PRIOR_RUN_ROOT = "/var/lib/foxfire/runs/breakout-w1-r1"
PRIOR_PLAN_ID = "foxfire-breakout-w1-v1"
def _bv_cpu(cid: str, argv: list[str], outputs: list[str], what: str, worst: int = GATE_S) -> dict:
    c = sc._cpu(cid, argv, [BV], outputs, [what], "exit 0; evidence of the named verdict exists")
    c["feat"] = "FOXFIRE-BREAKOUT"
    c["worst_s"] = worst
    return c
def promise_cell(plan_id: str) -> dict:
    """CPU step after the 2-session cells: writes gates/BO-GL-promise.verdict.json (`pass` when BATCH-A's 2-session aggregate rate is promising, else `not_promising`, which the guards of the
    4- and 6-session cells read as a failed dependency and skip)."""
    argv = [PY, BV, "promise", "--run-root", RUN, "--plan-id", plan_id, "--ratio", str(PROMISE_RATIO)]
    return _bv_cpu("BO-GL-promise", argv, [f"{RUN}/gates/BO-GL-promise.verdict.json"],
                   f"promising when BO-GL-ba-nvfp4-n2 reaches {PROMISE_RATIO:.0%} of the packed INT8 ceiling BO-GL-u7-int8-n2 and exceeds the unpatched BO-GL-u7-nvfp4-n2 (aggregate server decode rate)", SMALL_S)
def import_cell(plan_id: str) -> dict:
    """CPU step of W2 (right after pre-w2): W1 recorded BO-PF-32K and was then stopped by its gate-B timeout, so BO-PF-128K's dependency is satisfied by W1's recorded verdict, copied with provenance."""
    argv = [PY, BV, "import-prior", "--run-root", RUN, "--plan-id", plan_id, "--cell", "BO-PF-32K", "--source", PRIOR_SRC, "--source-sha256", PRIOR_SHA256, "--prior-run-root", PRIOR_RUN_ROOT,
            "--prior-plan-id", PRIOR_PLAN_ID, "--engine-sha256", ENGINES["U7"]["bin_sha256"]]
    c = _bv_cpu("import-BO-PF-32K", argv, [f"{RUN}/gates/BO-PF-32K.verdict.json"], f"copies W1's recorded BO-PF-32K verdict ({PRIOR_RUN_ROOT}, file sha256 {PRIOR_SHA256[:8]}) into this run root with an imported_from record; "
                "a source that differs in any identity writes a fail verdict and BO-PF-128K is skipped", SMALL_S)
    c["inputs"] = sorted(set(c["inputs"] + [PRIOR_SRC]))
    return c
def gate_cell(layer: str, plan_id: str, targets: list[str]) -> dict:
    argv = [PY, BV, "gate", "--record-only", "--run-root", RUN, "--plan-id", plan_id, "--layer", layer, "--cells", ",".join(targets)]
    used = sorted({build()[t]["engine_key"] for t in targets})
    for k in used:                                          # engine identity of every cell of the layer: the validator hashes bin/basalt under the root
        argv += ["--engine", f"{k}={root_of(k)}={ENGINES[k]['bin_sha256']}"]
    c = _bv_cpu(f"gate-{layer}", argv, [f"{RUN}/gates/{t}.verdict.json" for t in targets], f"records one verdict per target ({', '.join(targets)}); exit 0 whatever the verdicts",
                GATE_NSYS_S if layer in NSYS_LAYERS else GATE_S)
    return c
def final_cell(plan_id: str, targets: list[str]) -> dict:
    argv = [PY, sc.VALIDATOR, "summary", "--run-root", RUN, "--plan-id", plan_id, "--cells", ",".join(targets)]
    c = sc._cpu("gate-final", argv, ["tools/wildfire/runtime_context.py"], [f"{RUN}/gates/summary.json"], [f"reads the verdicts of {', '.join(targets)}; exit 1 if any is fail or missing"], "exit 0 when no verdict is fail")
    c["feat"] = "FOXFIRE-BREAKOUT"
    c["worst_s"] = SMALL_S
    return c
def window_layers() -> dict[str, list[str]]:
    """Layer -> cell ids, in decisiveness order within each window."""
    cells = build()
    out: dict[str, list[str]] = {}
    for cid, cell in cells.items():
        out.setdefault(cell["workload"]["layer"], []).append(cid)
    return out
# BO-PF-128K sits in its own layer B2: the guard of a dependent reads the verdict its dependency gets from the gate of the EARLIER layer
# W2 no longer carries layer F (the conditional BATCH-A 4- and 6-session cells, 2 x 480 s plus their gate) nor the promise step that only gated it: with the HAWKEYE2 additions (FP32 arm, pooled probe,
# BO-PF-128K with its import and gate, larger gate timeouts) the plan would exceed the unchanged 6,000 s cap. The owner's directive orders them dropped first. The cells stay defined above.
WINDOWS = {1: ["A", "B", "B2"], 2: ["C", "D", "E", "B2"]}
# observation of the conditional rule (CPU step written in W2): promising when BO-GL-ba-nvfp4-n2 reaches at least PROMISE_RATIO of BO-GL-u7-int8-n2 (the packed ceiling) and
# exceeds BO-GL-u7-nvfp4-n2 (the unpatched baseline); numbers are the aggregate server decode rate of breakout_validate.gridlock_rate
PROMISE_RATIO = 0.6
if __name__ == "__main__":
    cs = build()
    print(len(cs), "cells;", sum(c["worst_s"] for c in cs.values()), "s of step timeouts")

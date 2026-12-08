#!/usr/bin/env python3
"""FOXFIRE CUDA 13.5 consolidation: the one compact matched GPU comparison of the current engine (UP07-R0D) built with CUDA 13.3 (U7, the BREAKOUT baseline, bin 8ca94396) and
CUDA 13.5 (C5, same drv inputs, only the toolchain differs), as data (CPU only; starts nothing). It is built from BREAKOUT's cell builders (breakout_cells.py: gen_cell, the guard,
the validator kinds) with two engine keys and ONE window; nothing in breakout_cells.py or the BREAKOUT frozen plans changes.
Order is ABBA per cell family (13.3, 13.5, 13.5, 13.3) so a first-run or thermal effect is not read as a toolchain effect. Every cell is DIAGNOSTIC; the pass rule (PASS_RULE below, fixed
before the window, evaluated by `cuda135_validate.py compare`) decides whether 13.5 becomes the default. A cell never changes a default by itself.
Large-chunk prefill reads its chunk at window time from BREAKOUT's own result (BO-PF-32K verdict) through the CX-chunk step; the plan carries only a default (CHUNK_DEFAULT)."""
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
import stage1_engine_grammar as eg  # noqa: E402
OUT = "results/phoenix/cuda135"
ENGINES_FILE = ROOT / OUT / "engines.json"
ENGINES = json.loads(ENGINES_FILE.read_text()) if ENGINES_FILE.exists() else {}       # key -> bin_sha256, store_path, closure_manifest, drv, label (U7 = CUDA 13.3, C5 = CUDA 13.5)
PY, RUN, PROFILE, PACK_VAR, F0 = sc.PY, sc.RUN, sc.PROFILE, sc.PACK_VAR, bc.F0
DRIVER = "tools/phoenix/cuda135_drive.py"
VALIDATOR = "tools/phoenix/cuda135_validate.py"
IDS_DIR = bc.IDS_DIR
sc = sc
n_ids = bc.n_ids
derived_ids = lambda: {}                                    # noqa: E731 - no derived ids files (the 32K prompt is BREAKOUT's results/phoenix/breakout/ids/pf32k/coding_32K.txt)
CHUNK_FILE = f"{RUN}/CX-chunk/chunk.json"
CHUNK_DEFAULT = "4096"                                       # used only when BREAKOUT has no usable result; the CX-chunk verdict says which source was used
CHUNK_CHOICES = ("1024", "2048", "4096", "8192", "16384")
BREAKOUT_RUN_ROOT_VAR = "${FOXFIRE_BREAKOUT_W1_ROOT}"        # host variable: /var/lib/foxfire/runs/breakout-w1-r1 (BREAKOUT window 1 run root; read only)
TAG = {"U7": "33", "C5": "35"}
ABBA = [("U7", "a"), ("C5", "a"), ("C5", "b"), ("U7", "b")]  # 13.3, 13.5, 13.5, 13.3
PF32K = f"{bc.OUT}/ids/pf32k/coding_32K.txt"
NODRAFT = bc.NODRAFT                                         # --spec 2 --mtp-max-t 1: generate mode's way of "no drafting"
# ---- pre-registered pass rule (evaluated by cuda135_validate.py compare; thresholds are numbers, not judgements made after the window)
PASS_RULE = {
    "ids": "greedy generated ids identical between toolchains for every paired run of the native-decode, MTP and prefill cells (a difference is a numerical finding, never averaged away)",
    "teacher_forced": "forced-stream scores 13.5 vs 13.3 at the same chunk and width: max |dNLL| <= 0.05 nats, mean |dNLL| <= 0.005 nats, and every top-1 flip has a 13.3 top1-top2 margin below 0.05 nats; the 13.3 repeat (bitwise expected) is the noise floor",
    "decode": "median decode tok/s of 13.5 >= 0.98 x 13.3 (native decode and MTP separately), over the ABBA cells; the ABBA order effect is reported",
    "prefill": "median prefill tok/s of 13.5 >= 0.98 x 13.3 at the chunk read from BREAKOUT",
    "memory": "13.5 peak used VRAM <= 13.3 + 256 MiB, minimum free VRAM >= 1,024 MiB in every cell, allocation-report bytes (kv, workspace) within 1% of 13.3",
    "pdl": "the PDL-affected kernel families (gr_down_staged*, hc_fused) summed kernel time in the decode trace: 13.5 <= 1.05 x 13.3; reported per family, a larger value is a finding that blocks the default switch until explained",
    "verdict": "13.5 passes when every line above holds; otherwise the 13.3 defaults stay and the failing line is the finding"}
def _cell_engine(c: dict, key: str) -> dict:
    c["engine_key"] = key
    return c
def _extra_inputs(c: dict, extra: list[str]) -> dict:
    c["inputs"] = sorted(set(c["inputs"]) | set(extra))
    return c
def _bind_validator(c: dict) -> dict:
    """Cells are validated by cuda135_validate.py (breakout_validate.py's checks over this cell table); it, the driver and BREAKOUT's validator are bound inputs."""
    return _extra_inputs(c, [VALIDATOR, "tools/phoenix/breakout_validate.py", "tools/phoenix/breakout_drive.py", DRIVER])
def _chunk_wrap(c: dict) -> dict:
    """Large-chunk cells run the engine through cuda135_drive.py, which rewrites the --prefill value from CX-chunk's file before the engine starts."""
    g = c["wrapper"]
    i = next(k for k, a in enumerate(g) if a == bc.DRIVER)
    g[i] = DRIVER
    g[i + 2:i + 2] = ["--chunk-file", CHUNK_FILE, "--chunk-default", CHUNK_DEFAULT]
    bc._requires(c, ["CX-chunk"])                          # the guard skips the cell when CX-chunk did not record a verdict
    c["workload"]["chunk_source"] = "CX-chunk (BREAKOUT BO-PF-32K result at window time)"
    return c
def dx_cell(cid: str, layer: str, *, engine: str, ppl_t: int, purpose: str, decisive: str, worst: int = 180) -> dict:
    """bc.dx_cell for an engine key: teacher-forced scores of the S1-09 forced stream, chunk 1024, no drafting (the supported --serve scorer), width ppl_t."""
    fl = F0 + ["--spec", "0", "--prefill", "1024", "--kv", "fp16", "--max-new", "64"]
    tsv = f"{sc.cell_dir(cid)}/score.tsv"
    eng = [bc.bin_of(engine), "--serve", "--model", PACK_VAR["R0"], *fl, "--max-context", "2048", "--expert-profile", PROFILE, "--ppl-out", tsv]
    feed = [PY, "tools/wildfire/serve_stdin.py", "--gen", f"GEN 1 temperature=0 score={sc.DX_SCORE_FROM} score_top={sc.DX_TOP} ppl_t={ppl_t}", "--ids-file", sc.DX_IDS, "--out-dir", sc.cell_dir(cid),
            "--timeout", str(worst - sc.GUARD_SLACK_S - 10), "--require-done", "--require-file", tsv, "--"]
    return bc._cell(cid, layer, kind="score", engine=engine, mode="serve", argv=feed + eng, outputs=[tsv], inputs=[sc.DX_IDS, "tools/wildfire/serve_stdin.py", "tools/wildfire/agreement_parse.py",
                    PROFILE.replace("${FOXFIRE_REPO_ROOT}/", "")], worst=worst, purpose=purpose, decisive=decisive, pack="R0", flags=fl, evidence_class="measured numerical correctness",
                    extra={"mkdirs": [sc.cell_dir(cid)], "breakout": {"chunk": "1024", "ppl_t": ppl_t, "spec": 0}})
def chunk_cell(plan_id: str) -> dict:
    """CPU step: choose the large-chunk size from BREAKOUT's BO-PF-32K (and BO-PF-rep) verdicts and write CX-chunk/chunk.json and gates/CX-chunk.verdict.json (read only on BREAKOUT's run root)."""
    argv = [PY, VALIDATOR, "chunk", "--run-root", RUN, "--plan-id", plan_id, "--breakout-root", BREAKOUT_RUN_ROOT_VAR, "--out", CHUNK_FILE, "--default", CHUNK_DEFAULT]
    c = sc._cpu("CX-chunk", argv, [VALIDATOR], [CHUNK_FILE, f"{RUN}/gates/CX-chunk.verdict.json"],
                ["reads BREAKOUT's BO-PF-32K and BO-PF-rep verdicts (read only) and picks the fastest chunk >= 1024 whose 32K ids matched BREAKOUT's control; falls back to the default and says so"],
                "exit 0 writes chunk.json and the verdict")
    c["feat"] = "FOXFIRE-CUDA135"
    return c
def build() -> dict[str, dict]:
    c: dict[str, dict] = {}
    def add(x):
        c[x["id"]] = _bind_validator(x)
        return x
    gs = f"{sc.FIRSTLIGHT}/greedy_short.txt"
    coding8k = f"{sc.WILDFIRE_IDS}/coding_8K.txt"
    # ---- A. numerical agreement between toolchains (teacher-forced, same stream, same chunk): width 1 and the speculative width 3, and the 13.3 repeat as the noise floor
    for key, rep in (("U7", "a"), ("C5", "a")):
        add(dx_cell(f"CX-TF-{TAG[key]}-w1-{rep}", "A", engine=key, ppl_t=1, purpose=f"teacher-forced scores of the S1-09 forced stream, chunk 1024, no drafting, {'CUDA 13.3' if key == 'U7' else 'CUDA 13.5'}",
                    decisive="how far apart are the toolchains row by row on the same stream (max/mean |dNLL|, top-1 flips and their margins)?"))
    add(dx_cell("CX-TF-33-w1-b", "A", engine="U7", ppl_t=1, purpose="repeat of the CUDA 13.3 scores (bitwise identical expected: the noise floor of the comparison)", decisive="is the 13.3 score repeatable bitwise on this card?"))
    for key in ("U7", "C5"):
        add(dx_cell(f"CX-TF-{TAG[key]}-w3-a", "A", engine=key, ppl_t=3, purpose=f"the same scores at verification width 3 (speculative-window arithmetic), {'CUDA 13.3' if key == 'U7' else 'CUDA 13.5'}",
                    decisive="does the width-3 arithmetic differ between toolchains by more than width 1 does?"))
    # ---- B. native decode and MTP speculation, ABBA, variants in one cell (engine load per run dominates the cost): dec = no drafting, mtp = --spec 2 as production
    DEC = F0 + NODRAFT + ["--prefill", "1024", "--kv", "nvfp4"]
    for key, rep in ABBA:
        add(_cell_engine(bc.gen_cell(f"CX-DM-{TAG[key]}-{rep}", "B", engine=key, ids=coding8k, flags=DEC, max_new=256, runs=2, variants=["mtp:set:--mtp-max-t=4;set:--spec=2"], worst=360,
                                     purpose=f"native decode (variant base: no drafting) and MTP speculation (variant mtp: --spec 2, MTP windows of 4) on the 8K coding prompt, NVFP4 KV, {'CUDA 13.3' if key == 'U7' else 'CUDA 13.5'}, ABBA position {rep}",
                                     decisive="decode tok/s and generated ids of 13.5 against 13.3, with and without speculation"), key))
    # ---- C. large-chunk prefill at the chunk BREAKOUT measured best, cold unique 32K prompt, ABBA
    PF = F0 + NODRAFT + ["--prefill", CHUNK_DEFAULT, "--kv", "nvfp4"]
    for key, rep in ABBA:
        add(_chunk_wrap(_cell_engine(bc.gen_cell(f"CX-PF-{TAG[key]}-{rep}", "C", engine=key, ids=PF32K, flags=PF, max_new=16, runs=2, worst=240,
                                                 purpose=f"cold 32K prefill at the chunk read from BREAKOUT (CX-chunk), NVFP4 KV, speculation off, {'CUDA 13.3' if key == 'U7' else 'CUDA 13.5'}, ABBA position {rep}",
                                                 decisive="prefill tok/s and generated ids of 13.5 against 13.3 at the measured best chunk"), key)))
    # ---- D. memory: allocation reports at three allocated contexts (fixed allocations and per-position slopes), min free VRAM from the whole-cell sampler
    MS = F0 + ["--spec", "2", "--prefill", "1024", "--kv", "nvfp4"]
    for key in ("U7", "C5"):
        add(_cell_engine(bc.gen_cell(f"CX-MEM-{TAG[key]}", "D", engine=key, ids=gs, flags=MS, max_new=2, max_context=8192,
                                     variants=[f"x{int(x) // 1024}k:set:--max-context={x}" for x in ("32768", "131072")], worst=300,
                                     purpose=f"allocation report at 8K/32K/128K allocated context, NVFP4, MTP loaded, {'CUDA 13.3' if key == 'U7' else 'CUDA 13.5'}",
                                     decisive="do the fixed allocations (weights residency, workspaces, KV bytes per position) and the minimum free VRAM differ between toolchains?"), key))
    # ---- E. node-level traces of the PDL-affected kernel families: MTP decode (graph nodes: gr_down_staged*, hc_fused, dm_*) and the large-chunk prefill
    for key in ("U7", "C5"):
        add(_cell_engine(bc.gen_cell(f"CX-NSYS-DEC-{TAG[key]}", "E", engine=key, ids=coding8k, flags=MS, max_new=128, nsys_out="trace", worst=240,
                                     purpose=f"node-level Nsight Systems trace of 8K MTP decode (128 new tokens), {'CUDA 13.3' if key == 'U7' else 'CUDA 13.5'}",
                                     decisive="summed kernel time per family (gr_down_staged*, hc_fused, dm_gu, dm_peer, native_down_sub8, q80p_rows) and the kernel inventory, 13.5 against 13.3"), key))
        add(_chunk_wrap(_cell_engine(bc.gen_cell(f"CX-NSYS-PF-{TAG[key]}", "E", engine=key, ids=PF32K, flags=PF, max_new=1, nsys_out="trace", worst=240,
                                                 purpose=f"node-level trace of the 32K prefill at the BREAKOUT chunk, {'CUDA 13.3' if key == 'U7' else 'CUDA 13.5'}",
                                                 decisive="which prefill kernel families run and where the toolchains differ in time"), key)))
    return c
def promise_cell(plan_id: str) -> dict:
    raise NotImplementedError("the CUDA 13.5 comparison has no conditional cells")
def compare_cell(plan_id: str, targets: list[str]) -> dict:
    """CPU step after the last gate: the matched comparison and the pre-registered pass rule (gates/CX-compare.verdict.json, compare.json)."""
    argv = [PY, VALIDATOR, "compare", "--run-root", RUN, "--plan-id", plan_id]
    c = sc._cpu("CX-compare", argv, [VALIDATOR, "tools/wildfire/agreement_parse.py"], [f"{RUN}/gates/CX-compare.verdict.json", f"{RUN}/CX-compare/compare.json"],
                [f"reads the recorded verdicts and raw evidence of {', '.join(targets)} and evaluates PASS_RULE: ids, teacher-forced agreement, decode, prefill, memory, PDL-family kernel time; records `recorded` (the rule result is inside); never edits a default"],
                "exit 0; compare.json holds every number and each rule line's result")
    c["feat"] = "FOXFIRE-CUDA135"
    return c
def gate_cell(layer: str, plan_id: str, targets: list[str]) -> dict:
    argv = [PY, VALIDATOR, "gate", "--record-only", "--run-root", RUN, "--plan-id", plan_id, "--layer", layer, "--cells", ",".join(targets)]
    for k in sorted({build()[t]["engine_key"] for t in targets}):
        argv += ["--engine", f"{k}={bc.root_of(k)}={ENGINES[k]['bin_sha256']}"]
    c = sc._cpu(f"gate-{layer}", argv, [VALIDATOR], [f"{RUN}/gates/{t}.verdict.json" for t in targets], [f"records one verdict per target ({', '.join(targets)}); exit 0 whatever the verdicts"],
                "exit 0 and one verdict file per target")
    c["feat"] = "FOXFIRE-CUDA135"
    return c
def final_cell(plan_id: str, targets: list[str]) -> dict:
    argv = [PY, sc.VALIDATOR, "summary", "--run-root", RUN, "--plan-id", plan_id, "--cells", ",".join(targets)]
    c = sc._cpu("gate-final", argv, ["tools/wildfire/runtime_context.py"], [f"{RUN}/gates/summary.json"], [f"reads the verdicts of {', '.join(targets)}; exit 1 if any is fail or missing"], "exit 0 when no verdict is fail")
    c["feat"] = "FOXFIRE-CUDA135"
    return c
# One window. Layers in order; CX-chunk runs first (CPU), its verdict gates the prefill layers. `gate-A` etc. follow each layer; CX-compare and gate-final close the plan.
WINDOWS = {1: ["A", "B", "C", "E", "D"]}
if __name__ == "__main__":
    cs = build()
    print(len(cs), "cells;", sum(x["worst_s"] for x in cs.values()), "s of step timeouts")

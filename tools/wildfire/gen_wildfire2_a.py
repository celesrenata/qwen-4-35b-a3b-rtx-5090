#!/usr/bin/env python3
"""Plan A (WILDFIRE II section 3): the controlled Campaign G versus H concurrency reproduction matrix. Data only: nothing here starts an engine or a server.
  gen_wildfire2_a.py [--check]      writes results/wildfire/wildfire2/plan-a-cells.json (cells, stages, eliminations, pre-registered decision rules); --check exits 1 on a difference
Axes: workload {G decode bursts, H conc bursts} x engine {UP 91d60ed1, UPGL 19c488ac with every instrumentation variable unset}, held constant in every cell of the crossed matrix:
  speculation off, --prefill 256, --max-running 6, residency (the 10,240-slot expert profile), fp16 KV, --max-context 8192 (the Campaign H configuration), seed, output budget 512,
  accounting (throughput_accounting.py, server committed tokens over the server's decode interval), request boundaries (synchronized barrier bursts, 2 s gap).
Why this shape (tools/wildfire/wildfire2_matrix.py output, docs/WILDFIRE2_REPRO_MATRIX.md):
  - the Campaign G plateau (GL-A s0: 312 / 81 / 82 / 82 tok/s at 1 / 2 / 4 / 6) survives the corrected accounting, and G and H prompts are identical in token terms (50 prompt tokens, 512 generated, finish
    `length`), so accounting and workload composition are eliminated offline;
  - the frozen G and H cells differ in exactly three values: the engine binary (UP vs UPGL, which is UP plus env-gated observability patches), `--kv` (nvfp4 vs fp16) and `--max-context` (16384 vs 8192).
    Engine, KV precision and context are perfectly confounded in the existing evidence, so the 2 x 2 is run at ONE configuration and the existing G x UP cell (nvfp4, 16384) is the anchor that
    isolates the configuration step by comparison with the new G x UP cell.
Cells: M0 (H x UPGL-off, existing H-04 off arm) and the G x UP anchor are NOT rerun. New: M3 G x UP, M2 H x UP, M4 G x UPGL-off, at concurrency 1 and 2 first (stage A1). Concurrency 4 and 6 (A2) and
the KV-versus-context split (A3) run only when the pre-registered rules say so."""
from __future__ import annotations
import argparse
import json
import math
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import gen_f_cells as gf  # noqa: E402
import gen_gridlock_cells_h as ggh  # noqa: E402
OUT = ROOT / "results" / "wildfire" / "wildfire2" / "plan-a-cells.json"
OUT_V2 = ROOT / "results" / "wildfire" / "wildfire2" / "plan-a-cells-v2.json"
REVISIONS = ("v1", "v2")
A3_PLAN_ID = {"v1": "wf2-a3-repro-config-v1", "v2": "wf2-a3-repro-config-v2"}
A3_GEOMETRY = "wf2a-a3-geometry"
KV, CTX = "fp16", 8192                       # the held configuration of the crossed matrix (Campaign H's)
ANCHOR_KV, ANCHOR_CTX = "nvfp4", 16384       # Campaign G's, used only by the A3 cells
REPEATS = 3
PATTERN = {"G": "decode", "H": "conc"}
ENGINE_BIN = {"UP": "${FOXFIRE_ENGINE_BIN_UP}", "UPGL": "${FOXFIRE_ENGINE_BIN_UPGL}"}
EXISTING = {
    "G x UP (nvfp4, 16384)": {"source": "results/campaign-g-cg-w1-r1 gl-a-s0-up, replay correction-2", "output_tok_s": {"1": 312.3, "2": 81.4, "4": 82.0, "6": 82.1},
                              "role": "anchor: the original plateau at the original configuration; not rerun"},
    "H x UPGL-off (fp16, 8192)": {"source": "results/campaign-h-ch-w1-r1 h04-conc-s0-off-upgl, replay correction-1 (H-08 for level 6)", "output_tok_s": {"1": 302.2, "2": 461.2, "4": 685.3},
                                  "role": "M0: the scaling reference of the crossed matrix; not rerun (H-01 host-versus-off ratio 1.0004 is the instrumentation control)"},
}
def budget_s(est_s: float, fixed: int = 600) -> int:
    """Plan rule (plan.md): measured-analog estimate x 1.5 plus a 600 s fixed allowance, rounded up to 300 s."""
    return int(math.ceil((est_s * 1.5 + fixed) / 300.0) * 300)
def set_flag(argv: list[str], flag: str, value: str) -> list[str]:
    out = list(argv)
    i = out.index(flag)
    out[i + 1] = value
    return out
def cell(workload: str, engine: str, levels: list[int], stage: str, *, kv: str = KV, ctx: int = CTX, repeats: int = REPEATS, cid: str | None = None) -> dict:
    """One matrix cell, built from the Campaign H `conc` off cell (same server flags, accounting, request boundaries) with the workload pattern, engine, KV and context set explicitly."""
    cid = cid or f"wf2a-{workload.lower()}-{engine.lower()}-{kv}{ctx // 1024}k-l{'_'.join(map(str, levels))}"
    c = json.loads(json.dumps(ggh.conc_cell("WF2-A", "s0", "off", levels, repeats, cid)))
    pat = PATTERN[workload]
    argv = c["argv"]
    argv[argv.index("--burst") + 1] = pat
    j = argv.index("--")
    srv = argv[j + 1:]
    srv[0] = ENGINE_BIN[engine]
    srv = set_flag(set_flag(srv, "--kv", kv), "--max-context", str(ctx))
    c["argv"] = argv[:j + 1] + srv
    reqs = [ggh.ggc.al.burst_requests(pat, L, r, ggh.SEED, ROOT / gf.WL) for L in levels for r in range(repeats)]
    inline = {i: {"id": i, "messages": m, "max_new": x} for rq in reqs for i, m, x in rq}
    c["workload"] = dict(c["workload"], pattern=pat, kv=kv, max_context=ctx, inline_requests=list(inline.values()))
    c.update(kv=kv, engine_key=engine, plan="WF2-A", feat="FOXFIRE-WILDFIRE2", stage=stage, env={}, instrumentation={"instrumentation": "off", "note": "BASALT_QWEN4_* unset"})
    c["matrix"] = {"workload": workload, "engine": engine + ("-off" if engine == "UPGL" else ""), "kv": kv, "max_context": ctx, "levels": levels, "repeats": repeats,
                   "held_constant": {"speculation": "off (--spec 0)", "prefill_chunk": 256, "max_running": 6, "residency": "10,240-slot expert profile, --vram-reserve-mib 1024", "seed": ggh.SEED,
                                     "output_budget": 512, "accounting": "throughput_accounting.py, server committed tokens, saturation window with the 0.80 overlap gate",
                                     "request_boundaries": "synchronized barrier bursts, 2 s gap, fresh server per cell"}}
    c["controls"] = dict(c["controls"], engine_identity=f"{'UP 91d60ed1' if engine == 'UP' else 'UPGL 19c488ac, every BASALT_QWEN4_SCHED_*/REASONS variable unset (the H-01 off arm)'}",
                         matched_per_sequence=f"sequence i sends the {pat} pattern prompt and a 512-token budget; {kv} KV, --max-context {ctx}")
    c["assertions"] = [x for x in c["assertions"] if "decode-overlap" not in x] + [
        f"gate decode-overlap: every burst of level >= 2 has overlap >= {ggh.OVERLAP_MIN} and wildfire2_matrix.py `mean_active_decodes` >= 0.95 x level (actual overlapping decode, not nominal sessions)",
        "no instrumentation variable is set in the server environment (`env` is empty; the server banner lists no scheduler-event path)"]
    c["acceptance"] = ["per level: absolute output tok/s (saturation window), input tok/s, validated tokens, latency (end to end, server TTFT, per-session decode tok/s), mean active decodes, from "
                       "tools/wildfire/wildfire2_matrix.py; the figures are read against the pre-registered rules in the plan, not against the other campaign's reports"]
    c["est_s"] = c["worst_s"] // 2
    return c
def a3_record(c: dict, role: str) -> dict:
    """Revision v2: what every A3 cell records, so a result is read against the geometry it ran at (configured context capacity is not occupied context)."""
    c["a3"] = {"role": role, "records": {"configured": "kv, --max-context, --max-running, --prefill, the KV pool allocation and the slot span (server banner)",
                                         "occupied": "actual prompt tokens (client usage and server done lines), generated tokens, largest occupied position and its share of the configured context",
                                         "active_sequences": "the largest session count of the server's own `live |` lines, against --max-running", "scheduler_geometry": "--max-running 6 (fixed), --prefill 256 (fixed), slots x span"},
               "analysis": "tools/wildfire/a3_geometry.py report (step wf2a-a3-geometry)"}
    c["assertions"] = c["assertions"] + ["the server banner names kv, ctx, max-running and the KV pool allocation; the cell's requests.json and done lines give the actual prompt lengths (the geometry step reads both)"]
    return c
def geometry_cell(cell_ids: list[str]) -> dict:
    argv = ["${FOXFIRE_PY}", "tools/wildfire/a3_geometry.py", "report", "--run-root", ggh.RUNROOT, "--cells", ",".join(cell_ids), "--plan-id", A3_PLAN_ID["v2"],
            "--out", f"{ggh.RUNROOT}/{A3_GEOMETRY}/geometry.json"]
    c = ggh.cpu_h(A3_GEOMETRY, "FOXFIRE-WILDFIRE2", "WF2-A", argv,
                        ["exit 0 once geometry.json is written from every cell's own evidence (exit 1 when a cell has no requests.json or server.stdout)",
                         "geometry.json holds per cell: configured (kv, context, slots, KV pool), occupied (prompt tokens, largest position and its share of the configured context, active sequences), R21 with the unchanged "
                         "thresholds (scales >= 1.30, collapses < 0.60) and the 0.95 x level overlap rule, the comparison with the A1 FP16/8K control and Campaign G NVFP4/16K, and the R4 reading",
                         "no outcome declares NVFP4 defective; B2 is never authorized by this step"],
                        ["tools/wildfire/a3_geometry.py", "tools/wildfire/wildfire2_matrix.py", "tools/wildfire/throughput_accounting.py"], [f"{ggh.RUNROOT}/{A3_GEOMETRY}/geometry.json"])
    c["engine_key"], c["plan"], c["stage"] = "UP", "WF2-A", "A3"
    return c
def stage_cells(revision: str = "v1") -> dict[str, list[dict]]:
    a1 = [cell("G", "UP", [1, 2], "A1"),                         # priority 1: the original workload and engine at Campaign H's configuration
          cell("H", "UP", [1, 2], "A1"),                         # priority 2: the engine axis on the H workload
          cell("G", "UPGL", [1, 2], "A1")]                       # priority 2: the workload axis on the H engine
    a2 = [cell(w, e, [1, 4, 6], "A2", repeats=2) for w, e in (("G", "UP"), ("H", "UP"), ("G", "UPGL"))]      # level 1 is the in-cell warm anchor
    a3 = [cell("G", "UP", [1, 2], "A3", kv=ANCHOR_KV, ctx=CTX, cid="wf2a-g-up-nvfp48k-l1_2"),
          cell("G", "UP", [1, 2], "A3", kv=KV, ctx=ANCHOR_CTX, cid="wf2a-g-up-fp1616k-l1_2")]
    if revision != "v1":
        # the fresh reproduction of the original collapse (NVFP4 KV, 16,384): without it two non-collapsing cells cannot be told from drift of host, driver or engine since Campaign G. One more A1-sized cell
        # (about 50 to 70 s at A1's measured rates). Same engine, workload, --max-running 6, --prefill 256, 3 repeats: only KV and context vary across the three cells.
        a3.append(cell("G", "UP", [1, 2], "A3", kv=ANCHOR_KV, ctx=ANCHOR_CTX, cid="wf2a-g-up-nvfp416k-l1_2"))
        roles = ["split_kv: nvfp4 KV at the held context", "split_context: fp16 KV at the anchor context", "reproduction: the original configuration (nvfp4, 16,384)"]
        a3 = [a3_record(c, r) for c, r in zip(a3, roles)] + [geometry_cell([c["id"] for c in a3])]
    return {"A1": a1, "A2": a2, "A3": a3}
def doc(revision: str = "v1") -> dict:
    st = stage_cells(revision)
    stages = {}
    for k, cs in st.items():
        est = sum(c["est_s"] for c in cs)
        stages[k] = {"cells": [c["id"] for c in cs], "est_s": est, "budget_s": budget_s(est), "mandatory": k == "A1"}
    extra = {} if revision == "v1" else {"revision": revision, "a3_plan_id": A3_PLAN_ID[revision]}
    return {
        **extra, "schema": 1, "plan": "WF2-A", "campaign": "FOXFIRE WILDFIRE II section 3", "run": "never run by this tool; frozen by campaign.py after preflight, authorized separately. No GPU use on this host.",
        "axes": {"workload": {"G": "agent_load --burst decode (prompt (rep*level+i) mod 8, 512 new)", "H": "agent_load --burst conc (prompt i, 512 new)"},
                 "engine": {"UP": "UP 91d60ed1", "UPGL": "UPGL 19c488ac, instrumentation unset"}, "levels": [1, 2, 4, 6], "priority_levels": [1, 2]},
        "held_configuration": {"kv": KV, "max_context": CTX, "speculation": "off", "prefill": 256, "max_running": 6},
        "eliminated_or_reused": EXISTING,
        "cells_not_run_and_why": {
            "G x UP at fp16/8192 is NEW, not eliminated": "the existing G x UP cell is nvfp4/16384: reusing it would change KV and context between rows of the matrix",
            "H x UPGL-off at nvfp4/16384": "not run: it would add a third engine/configuration product; A3 splits the configuration step on the G x UP row instead, and only if needed",
            "MTP2 and MTP4 arms": "the plateau is present with speculation off (G GL-A s0 flat at 82 tok/s); speculation is held constant (off) as the directive requires",
            "levels 4 and 6 of the crossed cells": "A2, conditional (rule R3)"},
        "rules": {
            "metric": "R21 = output tok/s at 2 sessions / output tok/s at 1 session (server-basis saturation window, valid bursts only); H x UPGL-off gives 1.53, G x UP at nvfp4/16384 gives 0.26",
            "scales": "R21 >= 1.30", "collapses": "R21 < 0.60", "between": "0.60 <= R21 < 1.30 is reported as unresolved, not assigned to a cause",
            "R1": "M3 (G x UP at fp16/8192) scales: engine and workload are not the cause of the G plateau; the cause is the configuration step (KV precision and/or context). Run A3 to split KV from context. "
                  "M2 and M4 are then expected to scale and are read only as confirmation.",
            "R2": "M3 collapses: the configuration is not the cause. Read M4 (G x UPGL) and M2 (H x UP): M4 collapses and M2 scales -> workload; M2 collapses and M4 scales -> engine; both scale -> the G "
                  "workload on UP only (interaction); both collapse -> inspect run-to-run state (fresh server, GPU state); anything else is `unresolved`.",
            "R3": "A2 (levels 4 and 6) runs only if A1 leaves any cell `between`, or if M3 scales and level-6 behaviour of the configuration step matters for the next plan (R(6/4) of H s0 was 1.29)",
            "R4": "A3 runs only after R1; `nvfp4/8192` collapses and `fp16/16384` scales -> KV precision; the reverse -> context; both collapse -> both; neither -> an interaction, reported unresolved"
                  + ("" if revision == "v1" else
                     ". Revision v2: the fresh NVFP4/16384 reproduction cell runs with the split; if it does not collapse the split is not attributed (host, driver or engine drift since Campaign G). Configured context "
                     "capacity is not occupied context: every request occupies about 560 positions, so a context effect can only act through the allocation made for the configured context. A result that tracks "
                     "batch geometry (2 active sequences of 6 slots) or allocation is reported as an interaction, not as an NVFP4 defect; the thresholds (R21 >= 1.30 scales, < 0.60 collapses) and the 0.95 x level "
                     "overlap rule are unchanged. Whether B2's problematic-configuration trace is justified is a recorded recommendation (a3_geometry.py `b2_trace`), never an authorization."),
            "actual_overlap": "every level >= 2 burst must show mean active decodes >= 0.95 x level from the server done-line decode intervals AND the server's own `live |` session count at that level; "
                              "a burst that fails is excluded from the rate and listed",
            "stop": "a cell that fails the done-line gate, the overlap gate or its clean shutdown is `diagnostic_only` and the plan continues with the next cell (cells are independent servers)"},
        "stages": stages, "dependencies": {"B": "independent (traces run on the configuration chosen after A1 only for plan B2; B1 does not depend on A)", "profiler_lifecycle": "not used: these cells are unprofiled"},
        "cells": [c for cs in st.values() for c in cs]}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--revision", choices=REVISIONS, default="v1", help="v1 (default) reproduces the frozen WILDFIRE II plan data; v2 is the FLIGHTCHECK A3")
    a = ap.parse_args(argv)
    text = json.dumps(doc(a.revision), indent=1, sort_keys=True) + "\n"
    out = OUT if a.revision == "v1" else OUT_V2
    if a.check:
        return 0 if out.exists() and out.read_text() == text else 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    d = json.loads(text)
    for k, s in d["stages"].items():
        print(f"stage {k}: {len(s['cells'])} cells, est {s['est_s']} s, budget {s['budget_s']} s")
    return 0
if __name__ == "__main__":
    sys.exit(main())

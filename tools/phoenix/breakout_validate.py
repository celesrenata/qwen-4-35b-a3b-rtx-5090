#!/usr/bin/env python3
"""FOXFIRE BREAKOUT evidence recorder (CPU only; reads the files a cell produced, runs nothing). One validator kind, `record`, for every BO-* cell. It reuses stage1_validate.py's context,
guard, summary and precondition unchanged and its parsers (divergence.parse_stdout, agreement_parse, kv_measure, vram_measure, gridlock_accounting, dispatch_families).
  breakout_validate.py gate --record-only --run-root R --plan-id P --layer L --cells A,B --engine KEY=ROOT=SHA256 ...
  breakout_validate.py promise --run-root R --plan-id P --ratio X       writes gates/BO-GL-promise.verdict.json (`pass` or `not_promising`)
  breakout_validate.py capacity --run-root R --plan-id P [--sessions 6]  six-agent context from the measured slopes of BO-MS-u7 / BO-MS-hw (CPU, after the window)
  breakout_validate.py import-prior --run-root R --plan-id P --cell C --source F --source-sha256 H --prior-run-root R0 --prior-plan-id P0 --engine-sha256 E
                                       copies a verdict recorded by an earlier, executed plan into this run root with provenance (W2 uses W1's BO-PF-32K)
  breakout_validate.py guard|summary|precondition ...                   stage1_validate.py's
Verdicts: `recorded` (evidence complete: the measurement is the result, never a pass or a qualification), `fail` (evidence missing, malformed, from another cell or engine, or the engine
exited non-zero where the cell requires a clean exit), `dependency_failed`. A numerical difference between two arms is a MEASUREMENT of the cell, not a fail: the original verdicts of S1-06,
S1-09 and S1-11 stay in force and S1-09 keeps its SUSPECT classification until the measured stage evidence justifies another."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import pathlib
import re
import statistics
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire" / "nsight"))
import agreement_parse as ap_  # noqa: E402
import breakout_cells as bc  # noqa: E402
import dispatch_families as dfam  # noqa: E402
import divergence  # noqa: E402
import gridlock_accounting as ga  # noqa: E402
import kv_measure  # noqa: E402
import memory_slopes as ms  # noqa: E402
import nsys_breakdown as nb  # noqa: E402
import parse_nsys as pn  # noqa: E402
import runtime_context as rctx  # noqa: E402
import stage1_validate as sv  # noqa: E402
import vram_measure  # noqa: E402
SCHEMA = sv.SCHEMA
Evidence = sv.Evidence
CELLS = None
def cells() -> dict:
    global CELLS
    if CELLS is None:
        CELLS = bc.build()
        CELLS["BO-GL-promise"] = {"id": "BO-GL-promise", "kind": "breakout-promise", "workload": {"layer": "E"}, "outputs": []}
    return CELLS
PREFILL_PATH_RE = re.compile(r"prefill (MMQ|native[^,;\n]*|FP4[^,;\n]*|dp4a[^,;\n]*|dense_tc[^,;\n]*|cublas[^,;\n]*)", re.I)
LOAN_RE = re.compile(r"(loan|lent|borrow|expert cache|resident|would take experts out of VRAM|shrink|slots take turns|kv pool|pool:)", re.I)
RESIDENCY_RE = re.compile(r"(VRAM resident|zero-doorbell|device-planned|experts? (?:resident|in VRAM))", re.I)
ALLOC_RE = re.compile(r"(basalt load:|indexer|stride|kv pool|pool:|\bidx\b|fp8)", re.I)         # engine log lines that carry the allocation facts the fixed regexes of kv_measure do not (raw, for the record)
CUT_RE = re.compile(r"\bcut=(\d+)")
STAGES = ("dump-routing", "dump-residual", "dump-mixed", "output_ids")
def run_path(run_root: str, p: str) -> str:
    return p.replace("${FOXFIRE_RUN_ROOT}", run_root)
# ---------------------------------------------------------------------------------------------------------------------------- shared evidence
def engine_identity(args, cell: dict, problems: list[str], measured: dict) -> None:
    key = cell.get("engine_key")
    want = {e.split("=", 2)[0]: e.split("=", 2) for e in (getattr(args, "engine", None) or [])}
    if key not in want:
        problems.append(f"gate step names no engine identity for {key}")
        return
    _, root, sha = want[key]
    f = pathlib.Path(root) / "bin" / "basalt"
    try:
        got = sv.sha256_file(f)
    except OSError as e:
        problems.append(f"engine {key}: {f}: {e.strerror}")
        return
    measured["engine"] = {"key": key, "bin_sha256": got, "expected": sha}
    if got != sha:
        problems.append(f"engine {key}: bin/basalt sha256 {got[:12]} is not the frozen {sha[:12]}")
def vram_record(c: sv.Ctx, measured: dict, problems: list[str]) -> None:
    try:
        rows = sv.gpu_rows(c.hashed(c.rt.gpu_jsonl))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return
    free = min(r["total_mib"] - r["used_mib"] for r in rows)
    measured["vram"] = {"baseline_used_mib": rows[0]["used_mib"], "peak_used_mib": max(r["used_mib"] for r in rows), "min_free_mib": free, "samples": len(rows),
                        "scope": "whole cell (every run of the cell, one sample file)"}
    if free < bc.sc.MIN_FREE_MIB:
        problems.append(f"minimum free VRAM {free:.0f} MiB is below the {bc.sc.MIN_FREE_MIB} MiB reserve")
def declared_outputs(c: sv.Ctx, cell: dict, problems: list[str]) -> None:
    for o in cell.get("outputs", []):
        p = run_path(c.run_root, o)
        try:
            if not pathlib.Path(p).is_file() or pathlib.Path(p).stat().st_size == 0 and not p.endswith((".stdout", ".stderr", ".log")):
                problems.append(f"declared evidence {os.path.relpath(p, c.run_root)} is missing or empty")
            else:
                c.hashed(p)
        except (Evidence, rctx.ContextError) as e:
            problems.append(str(e))
# ---------------------------------------------------------------------------------------------------------------------------- generate cells
def read_runs(c: sv.Ctx, problems: list[str]) -> dict | None:
    try:
        doc = sv.read_json(c.hashed(c.path("runs.json")))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return None
    if doc.get("cell") != c.cell or doc.get("mode") != "generate" or not isinstance(doc.get("runs"), list):
        problems.append("runs.json is not this cell's generate record")
        return None
    return doc
def run_record(c: sv.Ctx, r: dict, problems: list[str]) -> dict:
    name = r.get("stem", "?")
    rec = {"stem": name, "ids": r.get("ids"), "variant": r.get("variant"), "run": r.get("run"), "returncode": r.get("returncode"), "wall_s": r.get("wall_s"), "n_ids": r.get("n_ids")}
    if r.get("returncode") != 0:
        problems.append(f"{name}: engine exit {r.get('returncode')}")
    argv = r.get("argv") or []
    rec["effective_flags"] = {f: (argv[argv.index(f) + 1] if f in argv and argv.index(f) + 1 < len(argv) and not argv[argv.index(f) + 1].startswith("--") else True)
                              for f in ("--prefill", "--max-context", "--kv", "--spec", "--indexer-fp8", "--mtp-window", "--diag-fixed-experts", "--max-new") if f in argv}
    try:
        out = sv.read_text(c.hashed(c.path(r["stdout"])))
        err = sv.read_text(c.hashed(c.path(r["stderr"])))
    except (Evidence, KeyError, rctx.ContextError) as e:
        problems.append(f"{name}: {e}")
        return rec
    p = divergence.parse_stdout(out)
    rec["prompt_tokens"], rec["output_ids"] = len(p.get("prompt_ids") or []), p.get("output_ids")
    if p.get("prompt_ids") is not None and r.get("n_ids") is not None and len(p["prompt_ids"]) != r["n_ids"]:
        problems.append(f"{name}: engine reports {len(p['prompt_ids'])} prompt ids, the ids file has {r['n_ids']}")
    if not p.get("output_ids"):
        problems.append(f"{name}: no generated ids on stdout")
    for k in ("decode_tok_s", "decode_ms", "decode_tokens", "prefill_tokens", "prefill_ms"):
        rec[k] = p.get(k)
    if p.get("prefill_ms"):
        rec["prefill_tok_s"] = round(p["prefill_tokens"] / (p["prefill_ms"] / 1000.0), 1)
    rec["prefill_kernel_path_logged"] = sorted({m.group(0) for m in PREFILL_PATH_RE.finditer(err + out)}) or "not logged"
    rec["effective_chunk_reported"] = sorted(set(re.findall(r"\bprefill[= ](\d+)\b", err + out)))[:4]
    rec["residency_lines"] = sorted({m.group(0) for m in RESIDENCY_RE.finditer(err)})[:6]
    rec["expert_loan_lines"] = [ln.strip()[:200] for ln in err.splitlines() if LOAN_RE.search(ln)][:12]
    rec["kv_alloc"] = kv_measure.parse_alloc_log(err)
    rec["alloc_lines"] = [ln.strip()[:220] for ln in err.splitlines() if ALLOC_RE.search(ln)][:30]
    if "--max-running" in argv:
        rec["effective_flags"]["--max-running"] = argv[argv.index("--max-running") + 1]
    rec["indexer"] = "fp8" if "--indexer-fp8" in argv else "fp32"
    rec["dumps"] = {}
    for k, name_ in (r.get("dumps") or {}).items():
        try:
            f = c.hashed(c.path(name_))
            rec["dumps"][k] = {"file": name_, "bytes": pathlib.Path(f).stat().st_size, "sha256": sv.sha256_file(f)}
        except (Evidence, rctx.ContextError, OSError) as e:
            problems.append(f"{name}: dump {k}: {e}")
    return rec
def first_diff(a: list | None, b: list | None) -> int | None:
    if a is None or b is None:
        return -1
    n = min(len(a), len(b))
    return next((i for i in range(n) if a[i] != b[i]), None if len(a) == len(b) else n)
def dump_diff(c: sv.Ctx, a: dict, b: dict) -> dict:
    if a["sha256"] == b["sha256"]:
        return {"identical": True, "bytes": a["bytes"]}
    out = {"identical": False, "bytes": [a["bytes"], b["bytes"]]}
    if a["bytes"] == b["bytes"]:
        da, db = pathlib.Path(c.path(a["file"])).read_bytes(), pathlib.Path(c.path(b["file"])).read_bytes()
        off = next(i for i in range(len(da)) if da[i] != db[i])
        words = sum(1 for i in range(0, len(da) - 3, 4) if da[i:i + 4] != db[i:i + 4])
        out.update(first_differing_byte=off, differing_4byte_words=words, of_words=len(da) // 4)
    return out
def pair_row(c: sv.Ctx, a: dict, b: dict) -> dict:
    row = {"a": a["stem"], "b": b["stem"], "ids_identical": a.get("output_ids") == b.get("output_ids"), "ids_first_difference": first_diff(a.get("output_ids"), b.get("output_ids")), "n": [len(a.get("output_ids") or []), len(b.get("output_ids") or [])]}
    dumps = {}
    for k in sorted(set(a["dumps"]) & set(b["dumps"])):
        dumps[k] = dump_diff(c, a["dumps"][k], b["dumps"][k])
    if dumps:
        row["dumps"] = dumps
        order = [s for s in STAGES if (s == "output_ids" and not row["ids_identical"]) or (s in dumps and not dumps[s]["identical"])]
        row["earliest_divergent_stage"] = order[0] if order else "none (all dumps and ids identical)"
    return row
def nsys_record(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    f = c.path("trace.sqlite")
    try:
        c.hashed(f)
        measured["kernel_families"] = dfam.enumerate_trace(pn.load(f))
    except (Evidence, rctx.ContextError, Exception) as e:                      # noqa: BLE001 - a malformed export is missing evidence, never a pass
        problems.append(f"nsys export {os.path.basename(f)}: {e}")
        return
    fams = measured["kernel_families"]
    measured["native_fp4_prefill_kernels_seen"] = sorted(k for fam in fams["families"].values() for k in fam["kernels"] if re.search(r"e2m1|fp4|nvfp4|omma", k, re.I))[:12]
    if not fams["kernels_total"]:
        problems.append("the trace holds no kernel launches")
    try:                                    # time shares per category (Campaign R analyzer); best effort: the launch counts above are the required evidence
        out = pathlib.Path(c.path("breakdown.json"))
        nb.main(f, str(out))
        rep = json.loads(out.read_text())
        measured["runtime_breakdown"] = {ph: {k: rep[ph].get(k) for k in ("busy_ns", "idle_ns", "categories") if k in rep[ph]} for ph in ("prefill", "decode") if ph in rep}
    except Exception as e:                  # noqa: BLE001
        measured["runtime_breakdown"] = f"unavailable: {type(e).__name__}: {str(e)[:120]}"
def check_generate(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    doc = read_runs(c, problems)
    if doc is None:
        return
    bo = cell["breakout"]
    want = len(bo["variants"]) * bo["runs"] * max(1, bo["n_ids_files"])
    if len(doc["runs"]) != want:
        problems.append(f"runs.json holds {len(doc['runs'])} runs, the cell declares {want}")
    recs = [run_record(c, r, problems) for r in doc["runs"]]
    measured["runs"] = [{k: v for k, v in r.items() if k not in ("output_ids",)} | {"output_ids_n": len(r.get("output_ids") or []), "output_ids_head": (r.get("output_ids") or [])[:8]} for r in recs]
    by = {(r["ids"], r["variant"], r["run"]): r for r in recs}
    ids_files = sorted({r["ids"] for r in recs})
    pairs = []
    for f in ids_files:
        for v in bo["variants"]:
            if bo["runs"] > 1 and (f, v, 1) in by and (f, v, 2) in by:
                pairs.append(dict(pair_row(c, by[(f, v, 1)], by[(f, v, 2)]), kind="repeat", ids=f))
            if v != "base" and (f, "base", 1) in by and (f, v, 1) in by:
                pairs.append(dict(pair_row(c, by[(f, "base", 1)], by[(f, v, 1)]), kind="arm_vs_base", ids=f))
        if cell["id"] == "BO-09-ab":
            for x, y in (("fx1024", "fx256"),):
                if (f, x, 1) in by and (f, y, 1) in by:
                    pairs.append(dict(pair_row(c, by[(f, x, 1)], by[(f, y, 1)]), kind="fixed_experts_c1024_vs_c256", ids=f))
    measured["pairs"] = pairs
    if cell["id"] == "BO-09-ab":
        arm = next((p for p in pairs if p["kind"] == "arm_vs_base" and p["b"].split(".")[1] == "c256"), None)
        rep = [p for p in pairs if p["kind"] == "repeat"]
        measured["s1_09_reading"] = {"chunk1024_vs_256_earliest_divergent_stage": arm and arm.get("earliest_divergent_stage"), "repeat_pairs_identical": [p["ids_identical"] and all(d["identical"] for d in p.get("dumps", {}).values()) for p in rep],
                                     "fixed_experts_pair_earliest_stage": next((p.get("earliest_divergent_stage") for p in pairs if p["kind"] == "fixed_experts_c1024_vs_c256"), None),
                                     "classification": "SUSPECT retained (S1-09 numerical classification is not changed by this cell)"}
    groups: dict = {}
    for r in recs:
        if r.get("prefill_tok_s"):
            groups.setdefault((r["ids"], r["variant"]), []).append(r["prefill_tok_s"])
    by_variant: dict = {}
    for (f, v), xs in groups.items():
        by_variant.setdefault(v, []).extend(xs)
    measured["prefill_tok_s_by_variant"] = {v: {"median": round(statistics.median(xs), 1), "min": min(xs), "max": max(xs), "n": len(xs)} for v, xs in sorted(by_variant.items())}
    ctx_of = {}
    for r in recs:
        ctx = r["effective_flags"].get("--max-context")
        if ctx and r["kv_alloc"].get("main_bytes") is not None:
            ctx_of[(r["variant"], int(ctx))] = kv_measure.make_run(r["effective_flags"].get("--kv", "?"), int(ctx), "", None) | {k: v for k, v in r["kv_alloc"].items() if v is not None}
    if len({k[1] for k in ctx_of}) >= 2:
        runs_ = [dict(v, fmt="nvfp4" + ("+fp8idx" if (cell.get("breakout") or {}).get("indexer", "fp8" if cell.get("engine_key") == "HW" else "fp32") == "fp8" else "+fp32idx"), capacity=k[1]) for k, v in ctx_of.items() if "mw8k" not in k[0]]
        measured["allocation_fit"] = kv_measure.fit_runs(runs_)
        measured["allocation_points"] = [{"variant": k[0], "max_context": k[1], "main_bytes": v.get("main_bytes"), "draft_bytes": v.get("draft_bytes"), "expert_cache_slots": v.get("expert_cache_slots")}
                                         for k, v in sorted(ctx_of.items(), key=lambda kv: (kv[0][1], kv[0][0]))]
    if bo.get("pool_probe"):
        pool_record(recs, measured)
    if bo["nsys"]:
        nsys_record(c, cell, measured, problems)
def pool_record(recs: list[dict], measured: dict) -> None:
    """Actual multi-session pooled allocation probe (generate mode, `--max-running` N at one allocated context): per run the allocation the engine reported, and per indexer mode the
    per-slot overhead = (bytes at N slots - bytes at 1 slot) / (N - 1), for the main KV, the drafter KV, the verify window and the expert cache separately. A run whose log lacks the
    allocation line stays None: nothing is inferred. This is an allocation measurement: sessions are not decoded concurrently, so it is not demonstrated simultaneous context occupancy."""
    pts = []
    for r in recs:
        a = r["kv_alloc"]
        pts.append({"variant": r["variant"], "indexer": r["indexer"], "max_running": int(r["effective_flags"].get("--max-running", 0) or 0) or None, "max_context": r["effective_flags"].get("--max-context"),
                    "main_bytes": a.get("main_bytes"), "draft_bytes": a.get("draft_bytes"), "verify_bytes": a.get("verify_bytes"), "expert_cache_slots": a.get("expert_cache_slots"),
                    "expert_cache_bytes": a.get("expert_cache_bytes"), "alloc_lines": r.get("alloc_lines")})
    measured["pool_points"] = pts
    per_slot = {}
    for mode in sorted({p["indexer"] for p in pts}):
        one = next((p for p in pts if p["indexer"] == mode and p["max_running"] == 1), None)
        row = {}
        for p in pts:
            if p["indexer"] != mode or not p["max_running"] or p["max_running"] <= 1 or one is None:
                continue
            row[f"slots{p['max_running']}"] = {k: (None if p[k] is None or one[k] is None else (p[k] - one[k]) / (p["max_running"] - 1)) for k in ("main_bytes", "draft_bytes", "verify_bytes", "expert_cache_bytes")}
        per_slot[mode] = row or "no run with more than one slot, or the 1-slot run is missing"
    measured["per_slot_overhead_bytes"] = per_slot
    measured["reading"] = "allocation only: sessions were not decoded concurrently; projected capacity is not demonstrated simultaneous context occupancy"
# ---------------------------------------------------------------------------------------------------------------------------- score cells (S1-06 corrected, S1-09 forced stream)
SCORE_REF = {"BO-09-dx-c1024-b": "BO-09-dx-c1024-a", "BO-09-dx-c256-b": "BO-09-dx-c256-a", "BO-09-dx-c256-a": "BO-09-dx-c1024-a", "BO-06-w3": "BO-09-dx-c1024-a"}
def score_rows(run_root: str, plan_id: str, cell: str) -> tuple[dict, sv.Ctx]:
    c = sv.Ctx(run_root, plan_id, cell)
    return ap_.parse_score_tsv(sv.read_text(c.hashed(c.path("score.tsv")))), c
def check_score(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    measured["diagnostic_only"] = True
    try:
        rows = ap_.parse_score_tsv(sv.read_text(c.hashed(c.path("score.tsv"))))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return
    if not rows:
        problems.append("score.tsv holds no rows")
        return
    pos = bc.sc.DX_SCORE_FROM + bc.sc.DX_DIVERGE_AT
    measured["rows"] = len(rows)
    measured["at_divergence"] = sv.dx_row(rows, pos)
    measured["min_margin_rows"] = sorted((sv.dx_row(rows, p) for p in rows), key=lambda r: r.get("top1_top2_margin_nats", 99))[:3]
    if measured["at_divergence"] is None:
        problems.append(f"no row at stream position {pos}")
    ref = SCORE_REF.get(c.cell)
    if ref:
        try:
            ref_rows, _ = score_rows(c.run_root, c.plan_id, ref)
            cmp_ = ap_.forced_score_compare(ref_rows, rows)
            bitwise = ref_rows == rows
            measured["vs_" + ref] = {k: cmp_[k] for k in cmp_} | {"bitwise_identical_rows": bitwise}
            measured["reading"] = ("repeat of the same configuration: bitwise identical" if bitwise else "NOT bitwise identical to the compared run: " + cmp_["verdict"] + f" (max |dNLL| {cmp_['max_dnll']:.4f} at {cmp_['at_position']})")
        except (Evidence, rctx.ContextError, ValueError, OSError) as e:
            problems.append(f"comparison with {ref}: {e}")
# ---------------------------------------------------------------------------------------------------------------------------- serve cells
def check_regress(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    try:
        doc = sv.read_json(c.hashed(c.path("runs.json")))
        run = sv.read_json(c.hashed(c.path("run", "run.json")))
        c.hashed(c.path("ref", "reference.json"))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return
    measured["commands"] = {k: {kk: v.get(kk) for kk in ("returncode", "wall_s")} for k, v in (doc.get("commands") or {}).items()}
    measured["scenarios"] = run.get("scenarios")
    for s in cell["breakout"]["scenarios"]:
        try:
            r = sv.read_json(c.hashed(c.path("run", f"{s}.json")))
        except (Evidence, rctx.ContextError) as e:
            problems.append(str(e))
            continue
        measured[s] = {"status": r.get("status"), "requests": r.get("requests"), "failed_assertions": [x["name"] + ": " + x.get("detail", "") for x in r.get("failed_assertions", [])],
                       "assertions": {x["name"]: [x["ok"], x.get("detail", "")] for x in r.get("assertions", [])}, "mismatches": r.get("mismatches", []),
                       "informational_mismatches": r.get("informational_mismatches"), "notes": r.get("notes"),
                       "cached_tokens": {x["name"]: [x.get("cached_tokens"), x.get("prompt_tokens")] for x in r.get("records", [])}}
        bad = [x for x in r.get("records", []) if x.get("status") != 200]
        if bad:
            problems.append(f"{s}: {len(bad)} request(s) failed to complete (status {bad[0].get('status')}): evidence incomplete")
    measured["reading"] = ("prefix-reuse: below-threshold behaviour is not a cache defect; a failed assertion here names the quantity that did not reach the 1,024-token shared-head threshold"
                           if cell["id"] == "BO-11-prefix" else "isolation and rollback: mismatches against the solo run are the measurement; nothing is qualified")
def gridlock_doc(run_root: str, plan_id: str, cell: str, problems: list[str] | None = None) -> dict | None:
    c = sv.Ctx(run_root, plan_id, cell)
    try:
        reqs = sv.read_json(c.hashed(c.path("requests.json")))
        server = sv.read_text(c.hashed(c.path("server.stdout")))
    except (Evidence, rctx.ContextError) as e:
        if problems is not None:
            problems.append(str(e))
        return None
    return {"analysis": ga.analyze_cell(reqs, server), "server_text": server, "requests": reqs}
def gridlock_rates(doc: dict, level: int) -> dict:
    """Every aggregate rate of the cell's burst level with its basis, never one for the other (gridlock_accounting.analyze_cell): `canonical` (committed tokens inside the saturation window
    of bursts whose sessions overlapped >= 80%), `server_decode_union` (server-reported tokens over the union of the sessions' decode intervals, warmed bursts else all) and
    `whole_request_wall` (completion tokens over the burst's wall time). Sessions that take turns do not overlap: the canonical figure is then absent by construction and the other two
    still describe what was delivered. `primary` is the first available in that order and `primary_basis` names it."""
    pat = doc["analysis"]["patterns"].get("conc") or next(iter(doc["analysis"]["patterns"].values()), {})
    lv = pat.get(level) or pat.get(str(level)) or {}
    can = lv.get("canonical") or {}
    warm, allb = lv.get("warmed") or {}, lv.get("all") or {}
    rates = {"canonical": can.get("aggregate_tok_s_median"), "server_decode_union": ((warm.get("server_decode_union") or allb.get("server_decode_union")) or {}).get("tok_s"),
             "whole_request_wall": (allb.get("whole_request_wall") or {}).get("tok_s")}
    basis = next((k for k in ("canonical", "server_decode_union", "whole_request_wall") if rates[k] is not None), None)
    bursts = can.get("bursts") or []
    return {"rates": rates, "primary": rates[basis] if basis else None, "primary_basis": basis, "overlap_ok_bursts": [sum(1 for b in bursts if b.get("overlap_ok")), len(bursts)]}
def gridlock_rate(doc: dict, level: int) -> float | None:
    return gridlock_rates(doc, level)["primary"]
def check_gridlock(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    d = gridlock_doc(c.run_root, c.plan_id, c.cell, problems)
    if d is None:
        return
    a, n = d["analysis"], cell["breakout"]["sessions"]
    measured["requests"], measured["completed"], measured["matched_server_lines"], measured["flag_counts"] = a["requests"], a["completed"], a["server_lines"], a["flag_counts"]
    gr = gridlock_rates(d, n)
    measured["aggregate_server_decode_tok_s"], measured["rate_basis"], measured["rates_by_basis"], measured["bursts_with_valid_overlap"] = gr["primary"], gr["primary_basis"], gr["rates"], gr["overlap_ok_bursts"]
    measured["configured_context"], measured["kv"], measured["sessions"] = cell["breakout"]["ctx"], cell["breakout"]["kv"], n
    occ = [r["prompt_tokens"] + r["completion_tokens"] for r in d["requests"] if r.get("ok") and r.get("prompt_tokens") is not None and r.get("completion_tokens") is not None]
    measured["occupied_context_tokens_max"] = max(occ) if occ else None
    measured["engine_residency_lines"] = [ln.strip()[:200] for ln in d["server_text"].splitlines() if LOAN_RE.search(ln) or RESIDENCY_RE.search(ln)][:16]
    if a["completed"] < n:
        problems.append(f"{a['completed']} of {n} sessions completed a request")
    if measured["aggregate_server_decode_tok_s"] is None:
        problems.append("no aggregate rate on any basis: no matched server done lines and no completed burst (evidence incomplete, not a rate of zero)")
    measured["reading"] = "KV residency and expert residency are different properties: the residency lines above come from the server log, the kv column is the cell's --kv"
def check_parity(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    doc = read_runs(c, problems)
    if doc is None:
        return
    r = doc["runs"][0]
    try:
        out = sv.read_text(c.hashed(c.path(r["stdout"])))
        err = sv.read_text(c.hashed(c.path(r["stderr"])))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return
    text = out + "\n" + err
    lines = [ln.strip()[:220] for ln in text.splitlines() if re.search(r"batch|bitwise|alone|company|identical|differ|mismatch|fail|ok\b|unsupported|take turns", ln, re.I)]
    bad = [ln for ln in lines if re.search(r"differ|mismatch|fail", ln, re.I) and not re.search(r"0 (differ|mismatch|fail)", ln, re.I)]
    measured.update(returncode=r.get("returncode"), check_lines=lines[:20], contradicting_lines=bad[:8])
    measured["classification"] = ("engine exit 0 and no contradicting line: the check ran clean (the engine's own comparison is bitwise)" if r.get("returncode") == 0 and not bad else
                                  "the check reported a difference or the engine refused it: see the lines" if r.get("returncode") == 0 else f"engine exit {r.get('returncode')}: the check did not complete")
    if not lines:
        problems.append("the engine printed no batch-check line: the check cannot be read (missing instrumentation, not a numerical result)")
def check_plumbing(c: sv.Ctx, cell: dict, measured: dict, problems: list[str]) -> None:
    try:
        d = sv.read_json(c.hashed(c.path("serve_stdin.json")))
        err = sv.read_text(c.hashed(c.path("serve.stderr")))
        out = sv.read_text(c.hashed(c.path("serve.stdout")))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return
    cuts = sorted(set(CUT_RE.findall(err + out)))
    measured.update(serve_stdin_returncode=d.get("returncode"), reported_cut=cuts or "not reported", done_line=d.get("done"))
    n = bc.n_ids(cell["breakout"]["ids"])
    measured["adapter_prompt_ids"] = n
    measured["reading"] = ("the engine reports cut= equal to the prompt length: S1-04's cut half is recoverable through the serve-stdin path" if cuts == [str(n)] else
                           "the engine reports no cut= on this path: missing instrumentation, recorded as blocked evidence, not a numerical failure" if not cuts else
                           f"cut= {cuts} differs from the {n}-id prompt: a plumbing difference to investigate")
# ---------------------------------------------------------------------------------------------------------------------------- one cell
CHECKS = {"breakout-generate": check_generate, "breakout-score": check_score, "breakout-regress": check_regress, "breakout-gridlock": check_gridlock, "breakout-parity": check_parity,
          "breakout-plumbing": check_plumbing}
def validate_cell(run_root: str, plan_id: str, cell_id: str, args) -> dict:
    cell = cells()[cell_id]
    c = sv.Ctx(run_root, plan_id, cell_id)
    problems: list[str] = []
    measured: dict = {}
    base = {"schema": SCHEMA, "cell": cell_id, "plan_id": plan_id, "run_root": str(run_root), "kind": "record", "threshold": None,
            "qualification": {"status": "UNQUALIFIED", "reason": "FOXFIRE BREAKOUT is a diagnostic campaign: a recorded measurement is not a qualification pass"}}
    skip = pathlib.Path(run_root) / cell_id / "dependency_failed.json"
    if skip.is_file():
        try:
            d = json.loads(skip.read_text())
        except ValueError:
            d = {"malformed": True}
        base.update(verdict="dependency_failed", dependency=d, problems=[] if d.get("cell") == cell_id else ["dependency_failed.json of another cell"], measured={}, evidence_sha256={f"{cell_id}/dependency_failed.json": sv.sha256_file(skip)})
        if base["problems"]:
            base["verdict"] = "fail"
        return base
    g = pathlib.Path(run_root) / cell_id / "guard.json"
    if g.is_file():
        try:
            gd = json.loads(g.read_text())
            measured["guard"] = gd
            if gd.get("cell") != cell_id:
                problems.append("guard.json of another cell")
            elif gd.get("returncode") != 0:
                problems.append(f"the cell's command exited {gd.get('returncode')}{' (killed at the guard timeout)' if gd.get('timed_out') else ''}")
        except ValueError:
            problems.append("guard.json malformed")
    else:
        problems.append("no guard.json: the cell did not run")
    try:
        engine_identity(args, cell, problems, measured)
        declared_outputs(c, cell, problems)
        vram_record(c, measured, problems)
        CHECKS[cell["kind"]](c, cell, measured, problems)
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
    except (KeyError, ValueError, TypeError, IndexError, OSError) as e:
        problems.append(f"evidence of another cell or malformed: {type(e).__name__}: {e}")
    base.update(engine_sha256=(measured.get("engine") or {}).get("bin_sha256"), measured=measured, problems=problems, evidence_sha256=dict(sorted(c.evidence.items())),
                purpose=cell["workload"].get("purpose"), decisive_question=cell["workload"].get("decisive_question"))
    base["verdict"] = "fail" if problems else "recorded"
    return base
def capacity(run_root: str, plan_id: str, sessions: int = 6) -> dict:
    """Feasible six-agent context from the MEASURED allocation slopes of BO-MS-u7 (FP32 indexer) and BO-MS-hw (FP8 indexer), both NVFP4, with the Stage 1 measured card constants
    (memory_slopes.STAGE1_MEASURED: 10,042 MiB free after the 1,024 MiB reserve with every expert resident at a 1,024-position context; 66,186,752 B of fixed state per extra session) and
    memory_slopes' batch-window and granule bounds (still unmeasured upper bounds, named as such). positions = (free - (sessions - 1) x extra-session fixed - batch - granule) / (main + draft
    marginal bytes per position); per-agent context = positions / sessions. Nothing is inferred from FP16."""
    m = ms.STAGE1_MEASURED
    free = (m["min_free_mib_zero_context"] - m["reserve_mib"]) * ms.MIB
    fixed = (sessions - 1) * m["extra_session_fixed_bytes"] + ms.BATCH_WINDOWS_MIB * ms.MIB + ms.GRANULE_BOUND_MIB * ms.MIB
    out = {"free_after_reserve_bytes": free, "fixed_terms_bytes": fixed, "sessions": sessions, "terms": "free = S1-01 whole-device minimum free 11,066 MiB - 1,024 MiB reserve (experts resident, 1,024 context); fixed = (sessions - 1) x 66,186,752 B + 360 MiB batch windows (upper bound) + 120 MiB granule (upper bound)", "by_indexer": {}}
    for cid, name in (("BO-MS-u7", "fp32_indexer_u7"), ("BO-MS-hw-fp32", "fp32_indexer_hawkeye2"), ("BO-MS-hw", "fp8_indexer_hawkeye2")):
        try:
            d = sv.read_json(pathlib.Path(run_root) / "gates" / f"{cid}.verdict.json")
            fit = (d["measured"].get("allocation_fit") or {})
            comp = next(iter(fit.values()))
            main, draft = comp["main_bytes"]["marginal"], (comp["draft_bytes"]["marginal"] or 0.0)
            if main is None:
                raise KeyError("main slope not identifiable")
        except (Evidence, KeyError, StopIteration, TypeError) as e:
            out["by_indexer"][name] = {"status": "unavailable", "reason": f"{cid}: {type(e).__name__}: {e}"}
            continue
        slope = main + draft
        pool = int((free - fixed) // slope)
        out["by_indexer"][name] = {"status": "computed", "main_bytes_per_position": main, "draft_bytes_per_position": draft, "total_bytes_per_position": slope, "pool_positions": pool,
                                   "per_agent_context_positions": pool // sessions, "fit_status": comp["main_bytes"]["status"]}
    out["basis"] = ("PROJECTED from single-session allocation slopes (one process per context), not demonstrated simultaneous occupancy. The pooled-allocation probe BO-MS-hw-pool reports measured per-slot "
                    "overhead; six agents are not derived from the single-session slope alone, and six fully occupied 256K sessions are never forced")
    try:
        d = sv.read_json(pathlib.Path(run_root) / "gates" / "BO-MS-hw-pool.verdict.json")
        out["pool_probe"] = {"per_slot_overhead_bytes": d["measured"].get("per_slot_overhead_bytes"), "verdict": d.get("verdict")}
    except (Evidence, KeyError, TypeError) as e:
        out["pool_probe"] = {"status": "unavailable", "reason": f"{type(e).__name__}: {e}"}
    return out
def import_prior(a) -> int:
    """Copy one verdict of an earlier, executed plan into this run root so a dependent cell's guard (which reads `gates/<cell>.verdict.json` of its own run root) can see it. Nothing is
    invented: the source file's sha256, cell, plan id, run root, engine, verdict and empty problem list are all checked first, the verdict is carried unchanged, and the new document names
    where it came from (`imported_from`, with the original run root, plan id and file sha256). Any mismatch writes a `fail` verdict, so the dependent cell is skipped."""
    why: list[str] = []
    doc: dict = {}
    try:
        raw = pathlib.Path(a.source).read_bytes()
        got = hashlib.sha256(raw).hexdigest()
        if got != a.source_sha256:
            why.append(f"source sha256 {got} differs from the pinned {a.source_sha256}")
        doc = json.loads(raw)
    except (OSError, ValueError) as e:
        why.append(f"source unreadable: {type(e).__name__}: {e}")
    if doc:
        for k, want in (("cell", a.cell), ("plan_id", a.prior_plan_id), ("run_root", a.prior_run_root), ("engine_sha256", a.engine_sha256)):
            if doc.get(k) != want:
                why.append(f"source {k} is {doc.get(k)!r}, expected {want!r}")
        if doc.get("verdict") not in sv.OK_VERDICTS or doc.get("problems"):
            why.append(f"source verdict {doc.get('verdict')!r} with problems {doc.get('problems')}")
    out = dict(doc) if doc else {"schema": SCHEMA, "cell": a.cell, "kind": "record", "threshold": None}
    orig = {"run_root": doc.get("run_root"), "plan_id": doc.get("plan_id"), "verdict": doc.get("verdict"), "source_file": str(a.source), "source_sha256": a.source_sha256}
    out.update(cell=a.cell, plan_id=a.plan_id, run_root=str(a.run_root), imported_from=orig)
    if why:
        out.update(verdict="fail", problems=why)
    sv.write_verdict(a.run_root, out)
    print(json.dumps({"cell": a.cell, "verdict": out.get("verdict"), "imported_from": orig["run_root"], "problems": why[:3]}, sort_keys=True))
    return 0
def promise(a) -> int:
    probs: list[str] = []
    rate, basis = {}, {}
    for cid, n in (("BO-GL-ba-nvfp4-n2", 2), ("BO-GL-u7-int8-n2", 2), ("BO-GL-u7-nvfp4-n2", 2)):
        d = gridlock_doc(a.run_root, a.plan_id, cid, probs)
        g_ = gridlock_rates(d, n) if d else None
        rate[cid] = g_["primary"] if g_ else None
        basis[cid] = g_["primary_basis"] if g_ else None
    why = []
    ba, ceil, base = rate["BO-GL-ba-nvfp4-n2"], rate["BO-GL-u7-int8-n2"], rate["BO-GL-u7-nvfp4-n2"]
    if None in (ba, ceil, base):
        why.append(f"a 2-session rate is missing: {rate}")
    else:
        if ba < a.ratio * ceil:
            why.append(f"BATCH-A 2-session {ba:.1f} tok/s is below {a.ratio:.0%} of the packed INT8 ceiling {ceil:.1f}")
        if ba <= base:
            why.append(f"BATCH-A 2-session {ba:.1f} tok/s does not exceed the unpatched NVFP4 {base:.1f}")
    doc = {"schema": SCHEMA, "cell": "BO-GL-promise", "plan_id": a.plan_id, "run_root": str(a.run_root), "kind": "decision", "verdict": "pass" if not why else "not_promising",
           "measured": {"aggregate_server_decode_tok_s": rate, "rate_basis": basis, "ratio_threshold": a.ratio, "rule": "promising = BATCH-A n2 >= ratio x INT8 n2 and BATCH-A n2 > unpatched NVFP4 n2"}, "problems": [], "reasons": why + probs,
           "evidence_sha256": {}}
    sv.write_verdict(a.run_root, doc)
    print(json.dumps({"cell": "BO-GL-promise", "verdict": doc["verdict"], "reasons": doc["reasons"][:3]}, sort_keys=True))
    return 0
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("gate", "promise", "capacity", "import-prior"):
        return sv.main(argv)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gate")
    g.add_argument("--run-root", required=True)
    g.add_argument("--plan-id", required=True)
    g.add_argument("--layer", required=True)
    g.add_argument("--cells", required=True)
    g.add_argument("--record-only", action="store_true")
    g.add_argument("--engine", action="append", help="KEY=ENGINE_ROOT=SHA256 (repeat)")
    cp_ = sub.add_parser("capacity")
    cp_.add_argument("--run-root", required=True)
    cp_.add_argument("--plan-id", required=True)
    cp_.add_argument("--sessions", type=int, default=6)
    ip = sub.add_parser("import-prior")
    for f in ("run-root", "plan-id", "cell", "source", "source-sha256", "prior-run-root", "prior-plan-id", "engine-sha256"):
        ip.add_argument("--" + f, required=True)
    p = sub.add_parser("promise")
    p.add_argument("--run-root", required=True)
    p.add_argument("--plan-id", required=True)
    p.add_argument("--ratio", type=float, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "promise":
        return promise(a)
    if a.cmd == "import-prior":
        return import_prior(a)
    if a.cmd == "capacity":
        print(json.dumps(capacity(a.run_root, a.plan_id, a.sessions), indent=1, sort_keys=True))
        return 0
    bad = 0
    for cell in a.cells.split(","):
        doc = validate_cell(a.run_root, a.plan_id, cell, a)
        doc["layer"] = a.layer
        sv.write_verdict(a.run_root, doc)
        print(json.dumps({"cell": cell, "verdict": doc["verdict"], "problems": doc["problems"][:3]}, sort_keys=True))
        bad += doc["verdict"] == "fail"
    return 0 if a.record_only else (1 if bad else 0)
if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""A3 configuration isolation (FOXFIRE FLIGHTCHECK, directive section 4): the offline half of plan wf2-a3-repro-config-v2. CPU only; reads the cells' own evidence, writes one JSON.
  a3_geometry.py report --run-root DIR --cells ID[,ID...] [--plan-id ID] --out FILE
Per cell (`<run root>/<cell>/server.stdout`, `requests.json`; the server banner is the only source of the configured values):
  configured   what the server was told and allocated: KV precision, `--max-context`, `--max-running`, `--prefill`, the KV pool (`kv  used/total GiB ... slots=N`) and the slot geometry (`slots N x up to C ctx`)
  occupied     what the requests used: actual prompt tokens (client usage and server done lines), generated tokens, the largest occupied position (prompt + generated) and its share of the
               configured context; the largest session count of the server's own `live |` lines (active sequences) against `--max-running`
  scaling      R21 = output tok/s at 2 sessions / output tok/s at 1 session, saturation window of valid bursts only (wildfire2_matrix.level_rows); thresholds unchanged: scales >= 1.30,
               collapses < 0.60, between = unresolved; a level >= 2 whose valid bursts show mean active decodes < 0.95 x level is `overlap_invalid` and gives no R21
References (existing evidence, never rerun): the A1 FP16/8K control (M3, G workload on UP) and the historical Campaign G NVFP4/16K cell.
Interpretation (rule R4 of plan A v2): configured context capacity is not occupied context. Every request of the G workload occupies about 560 positions, so a context that is only configured
cannot act through occupancy; a difference between cells can act through KV precision, the allocation made for the configured context (pool size, per-slot span) or the interaction of those with
the batch geometry (2 active sequences of 6 slots). The report states which of these the evidence separates and which it does not; it never declares NVFP4 itself defective, and it never authorizes
B2: `b2_trace` is a recommendation record for the owner (`authorized` is always false).
Exit 0 when the report was written, 1 when a cell has no evidence at all, 2 on bad usage."""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import statistics
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import throughput_accounting as ta  # noqa: E402
import wildfire2_matrix as wm  # noqa: E402
SCALES, COLLAPSES, ACTIVE_MIN = 1.30, 0.60, 0.95          # the pre-registered thresholds and the overlap-validity rule of plan A, unchanged
# Configured and occupied figures of the two references were read from their own evidence by this tool (`report` over results/wildfire2-a1-r1/raw/run and results/campaign-g-cg-w1-r1/raw/cg-w1-r1).
# Both cells occupy at most 562 positions (50 prompt + 512 generated) of 6 slots; the NVFP4/16384 pool is the SMALLER allocation (0.4 of 1.4 GiB against 0.5 of 1.7 GiB), so neither the configured context
# nor the pool size is occupied by the workload: a dependency on them acts through the allocation's layout or the batch geometry, not through occupancy.
REFERENCES = {
    "A1 control: G x UP, fp16 KV, 8192": {"kv": "fp16", "max_context": 8192, "output_tok_s": {"1": 296.3, "2": 461.6}, "r21": 1.56, "source": "results/wildfire2-a1-r1 (wf2a-g-up-fp168k-l1_2), docs/WILDFIRE2_RESULTS.md section 3, corrected burst accounting",
                                          "configured": {"kv_allocated_gib": 0.5, "kv_capacity_gib": 1.7, "slots": 6, "slot_span_ctx": 8192, "max_running": 6, "prefill": 256},
                                          "occupied": {"prompt_tokens": 50, "generated_tokens": 512, "max_occupied_positions": 562, "share_of_configured_context": 0.0686, "max_active_sequences": 2}},
    "Campaign G: G x UP, nvfp4 KV, 16384": {"kv": "nvfp4", "max_context": 16384, "output_tok_s": {"1": 312.3, "2": 81.4}, "r21": 0.26, "source": "results/campaign-g-cg-w1-r1 gl-a-s0-up, replay correction-2 (historical, not rerun)",
                                            "configured": {"kv_allocated_gib": 0.4, "kv_capacity_gib": 1.4, "slots": 6, "slot_span_ctx": 16384, "max_running": 6, "prefill": 256},
                                            "occupied": {"prompt_tokens": 50, "generated_tokens": 512, "max_occupied_positions": 562, "share_of_configured_context": 0.0343, "max_active_sequences": 6}},
}
HEADER_RE = re.compile(r"^\[server\] \S+\s+ctx=(\d+) prefill=(\d+) reserve=(\d+)MiB.*?\bkv=(\w+) max-running=(\d+) spec=(\d+)", re.M)
KV_RE = re.compile(r"^\[server\] kv\s+([\d.]+)/([\d.]+)GiB (\S+) (\S+) slots=(\d+)", re.M)
SLOTS_RE = re.compile(r"^\[server\] slots\s+slots (\d+) [x\u00d7] up to (\d+) ctx", re.M)
def cell_geometry(server: str) -> dict:
    h, k, s = HEADER_RE.search(server), KV_RE.search(server), SLOTS_RE.search(server)
    out: dict = {"banner_found": bool(h and k and s)}
    if h:
        out.update(max_context=int(h.group(1)), prefill=int(h.group(2)), vram_reserve_mib=int(h.group(3)), kv=h.group(4), max_running=int(h.group(5)), spec=int(h.group(6)))
    if k:
        out.update(kv_allocated_gib=float(k.group(1)), kv_capacity_gib=float(k.group(2)), kv_device=k.group(3), kv_mode=k.group(4), kv_slots=int(k.group(5)))
    if s:
        out.update(slot_count=int(s.group(1)), slot_span_ctx=int(s.group(2)))
    return out
def occupancy(recs: list[dict], server: str, ctx: int | None) -> dict:
    ok = [r for r in recs if r.get("ok") and r.get("completion_tokens") is not None]
    done = ta.parse_done_lines(server)
    live = ta.live_totals(server)
    prompts = sorted({r["prompt_tokens"] for r in ok if r.get("prompt_tokens") is not None})
    top = max(((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in ok), default=0)
    out = {"requests": len(recs), "requests_ok": len(ok), "done_lines": len(done), "prompt_tokens_client": prompts, "prompt_tokens_server": sorted({d["prompt"] for d in done}),
           "generated_tokens": sorted({r["completion_tokens"] for r in ok}), "max_occupied_positions": top,
           "occupied_share_of_configured_context": round(top / ctx, 4) if ctx and top else None,
           "max_active_sequences": max((x["sessions"] for x in live), default=0), "live_lines": len(live)}
    out["prompt_tokens_agree"] = prompts == out["prompt_tokens_server"] if prompts and out["prompt_tokens_server"] else None
    return out
def scaling(recs: list[dict], server: str) -> dict:
    levels = wm.level_rows(recs, server) if recs else {}
    rows: dict = {}
    for lv, r in sorted(levels.items(), key=lambda kv: int(kv[0])):
        n = int(lv)
        active_ok = n < 2 or (r.get("mean_active_decodes") is not None and r["mean_active_decodes"] >= ACTIVE_MIN * n)
        valid = r["valid_bursts"] > 0 and active_ok
        rows[lv] = {"output_tok_s": r["output_tok_s_saturation"] if valid else None, "output_tok_s_descriptive": r["output_tok_s_saturation"], "bursts": r["bursts"], "valid_bursts": r["valid_bursts"],
                    "mean_active_decodes": r["mean_active_decodes"], "overlap": r["overlap"], "valid": valid, "per_session_decode_tok_s_median": r["per_session_decode_tok_s_median"]}
    o1, o2 = (rows.get("1") or {}).get("output_tok_s"), (rows.get("2") or {}).get("output_tok_s")
    r21 = o2 / o1 if o1 and o2 else None
    if r21 is None:
        verdict = "overlap_invalid" if rows.get("2") and not rows["2"]["valid"] else "no_data"
    else:
        verdict = "scales" if r21 >= SCALES else ("collapses" if r21 < COLLAPSES else "unresolved")
    return {"levels": rows, "r21": r21, "verdict": verdict}
def analyze_cell(root: pathlib.Path, cid: str) -> dict:
    d = root / cid
    if not (d / "requests.json").is_file() or not (d / "server.stdout").is_file():
        return {"cell": cid, "evidence": "missing", "reason": f"{d}/requests.json or server.stdout is absent"}
    recs = json.loads((d / "requests.json").read_text())
    server = (d / "server.stdout").read_text(errors="replace")
    g = cell_geometry(server)
    out = {"cell": cid, "evidence": "present", "configured": g, "occupied": occupancy(recs, server, g.get("max_context")), "scaling": scaling(recs, server)}
    if g.get("kv_slots") is not None and g.get("max_running") is not None and g["kv_slots"] != g["max_running"]:
        out["notes"] = [f"the KV pool lists {g['kv_slots']} slots, --max-running is {g['max_running']}"]
    return out
def interpret(cells: dict[str, dict]) -> dict:
    """Rule R4 of plan A v2 on the cells that ran. Keys of `cells` are the cell ids ending in the configuration name."""
    def find(kv: str, ctx: int) -> dict | None:
        for c in cells.values():
            g = c.get("configured") or {}
            if c.get("evidence") == "present" and g.get("kv") == kv and g.get("max_context") == ctx:
                return c
        return None
    split_kv, split_ctx, repro = find("nvfp4", 8192), find("fp16", 16384), find("nvfp4", 16384)
    v = lambda c: c["scaling"]["verdict"] if c else "not_run"                     # noqa: E731
    notes: list[str] = []
    present = [c for c in (split_kv, split_ctx, repro) if c]
    if any(c["scaling"]["verdict"] in ("overlap_invalid", "no_data") for c in present):
        notes.append("a cell failed the overlap-validity rule or has no rate: it is diagnostic_only and decides nothing")
    occ = sorted({c["occupied"]["max_occupied_positions"] for c in present})
    if len(occ) > 1:
        notes.append(f"occupied positions differ between cells {occ}: the workloads were not matched")
    if repro is not None and v(repro) != "collapses":
        outcome, reading = "collapse_not_reproduced", ("the fresh NVFP4/16K cell does not collapse: the Campaign G plateau is not reproduced on this host, driver and engine state, so the two split cells cannot "
                                                        "be attributed to a cause; the historical collapse stays an unreproduced observation")
    else:
        a, b = v(split_kv), v(split_ctx)
        table = {("collapses", "scales"): ("nvfp4_kv_at_this_geometry", "NVFP4 KV collapses at 8,192 context and FP16 KV scales at 16,384: the dependency follows KV precision at this batch geometry (6 slots, 2 active)"),
                 ("scales", "collapses"): ("context_allocation", "FP16 KV collapses at 16,384 and NVFP4 KV scales at 8,192: the dependency follows the configured context allocation"),
                 ("collapses", "collapses"): ("both_axes", "both split cells collapse: KV precision and the larger context allocation each reproduce the plateau"),
                 ("scales", "scales"): ("interaction", "neither axis alone collapses; only NVFP4 KV together with 16,384 context does: an interaction of KV precision, context allocation and batch geometry")}
        outcome, reading = table.get((a, b), ("unresolved", f"split cells read {a} and {b}: not assignable"))
    cap = [c["configured"].get("kv_allocated_gib") for c in present if c["configured"].get("kv_allocated_gib") is not None]
    if cap and len(set(cap)) > 1:
        notes.append(f"KV pool allocation differs between cells ({sorted(set(cap))} GiB): allocation is a candidate mechanism and a confound of the KV-precision reading")
    notes.append("the nvfp4_kv_at_this_geometry outcome is a configuration dependency, not a finding that NVFP4 numerics or kernels are defective: occupied context is the same in every cell, and the "
                 "batch geometry (2 active of 6 slots) and the context allocation are fixed together with the KV precision")
    just = outcome in ("nvfp4_kv_at_this_geometry", "context_allocation", "both_axes", "interaction")
    return {"outcome": outcome, "reading": reading, "notes": notes, "cells": {"nvfp4_8192": v(split_kv), "fp16_16384": v(split_ctx), "nvfp4_16384_repro": v(repro)},
            "b2_trace": {"justified": bool(just), "authorized": False,
                         "why": ("the collapse reproduces and the split locates a dependency, so a trace of the problematic configuration (nvfp4/16384, levels 1 and 2) can show which path differs"
                                 if just else "the collapse was not reproduced or the split did not resolve: a trace of a configuration that does not collapse answers nothing"),
                         "note": "recommendation only; B2 needs its own owner authorization"}}
def report(root: pathlib.Path, cells: list[str], plan_id: str | None) -> dict:
    per = {c: analyze_cell(root, c) for c in cells}
    return {"schema": "wildfire2-a3-geometry-v1", "plan_id": plan_id, "thresholds": {"scales": SCALES, "collapses": COLLAPSES, "mean_active_min_fraction_of_level": ACTIVE_MIN},
            "configured_vs_occupied": "configured = what the server allocated for (--max-context, KV pool, slots); occupied = positions the requests actually used (prompt + generated)",
            "references": REFERENCES, "cells": per, "interpretation": interpret(per)}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("--run-root", required=True)
    r.add_argument("--cells", required=True)
    r.add_argument("--plan-id")
    r.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    doc = report(pathlib.Path(a.run_root), [c for c in a.cells.split(",") if c], a.plan_id)
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    for cid, c in doc["cells"].items():
        if c["evidence"] != "present":
            print(f"{cid}: {c['reason']}")
            continue
        s, g, o = c["scaling"], c["configured"], c["occupied"]
        print(f"{cid}: kv={g.get('kv')} ctx={g.get('max_context')} slots={g.get('slot_count')} active<= {o['max_active_sequences']} occupied<= {o['max_occupied_positions']} R21={s['r21']} {s['verdict']}")
    print("interpretation:", doc["interpretation"]["outcome"])
    return 0 if all(c["evidence"] == "present" for c in doc["cells"].values()) else 1
if __name__ == "__main__":
    sys.exit(main())

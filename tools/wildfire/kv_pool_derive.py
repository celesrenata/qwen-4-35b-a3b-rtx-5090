#!/usr/bin/env python3
"""Six-agent shared KV pool at 262,144 positions per agent (wf-01 follow-up). Writes docs/KV_SIX_AGENT_POOL.md.
free = VRAM - weights - reserve - fixed costs; pooled positions = free / marginal bytes per position, for each engine-native KV format.
Every term carries a label: `derived` (tools/quantize/kv_alloc.py, read from engine source) or `measured` (a kv_measure fit with at least two
distinct capacities supplied via `measured=`). With no measurement every term is `derived`. The native KV representation is not modified."""
from __future__ import annotations
import json
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from quantize import kv_alloc as ka  # noqa: E402
GIB, MIB = ka.GIB, ka.MIB
AGENTS, CTX = 6, 262_144
VRAM_GIB, WEIGHTS_GIB, RESERVE_GIB = 32.0, 20.5, 1.0
FORMATS = ("fp16", "nvfp4")
def _term(value: float, label: str, source: str) -> dict:
    return {"value": value, "label": label, "source": source}
def derive(fmt: str, *, vram_gib=VRAM_GIB, weights_gib=WEIGHTS_GIB, reserve_gib=RESERVE_GIB, agents=AGENTS, ctx=CTX, measured: dict | None = None,
          draft_fully_resident: bool = False) -> dict:
    """measured: kv_measure.fit_runs()[fmt] (or None). It replaces the derived marginal bytes and fixed bytes of the main and draft states
    only when its status is fit or two_point. `draft_fully_resident` charges the drafter's K/V at the full agents*ctx instead of by pool use."""
    per = ka.per_position_bytes(fmt)
    pooled_keys = [k for k in per if k not in ("rope_tables", "session_cell_scores")]       # these two are sized by each session's context
    ctx_keys = ("rope_tables", "session_cell_scores")
    mark = {k: _term(per[k], "derived", "tools/quantize/kv_alloc.py per_position_bytes") for k in pooled_keys}
    total_positions = agents * ctx
    fixed = {"session_context_arrays (rope + cell scores, every session at its full context)":
             _term(sum(per[k] for k in ctx_keys) * total_positions, "derived", "kv_alloc rope_tables + session_cell_scores per position x agents x ctx")}
    for k, v in ka.fixed_per_session_bytes().items():
        fixed[f"{k} x {agents} sessions"] = _term(v * agents, "derived", "kv_alloc fixed_per_session_bytes")
    fixed["granule_waste_max"] = _term(ka.granule_waste_bytes(agents)[1], "derived", "kv_alloc granule_waste_bytes (2 MiB granule assumed)")
    for k, v in ka.planner_reserve_bytes(agents).items():
        fixed[k] = _term(v, "derived", "kv_alloc planner_reserve_bytes")
    if measured:
        for state, keys in (("main_bytes", [k for k in pooled_keys if not k.startswith("mtp_")]), ("draft_bytes", [k for k in pooled_keys if k.startswith("mtp_")])):
            f = measured.get(state, {})
            if f.get("status") in ("fit", "two_point"):
                for k in keys:
                    mark.pop(k)
                mark[f"{state} (measured, whole state)"] = _term(f["marginal"], "measured", "kv_measure least-squares marginal")
                fixed[f"{state} fixed per session x {agents} (measured; replaces its derived session fixed)"] = _term(f["fixed"] * agents, "measured", "kv_measure least-squares fixed")
                if state == "main_bytes":                  # the measured main state already contains rope, scores, GDN, PLE and tail fixed regions
                    for k in [k for k in fixed if k.startswith(("session_context_arrays", "gdn_", "ple_", "qsa_indexer"))]:
                        fixed.pop(k)
    if draft_fully_resident:
        dkeys = [k for k in mark if k.startswith("mtp_") or k.startswith("draft_bytes")]
        for k in dkeys:
            t = mark.pop(k)
            fixed[f"{k} (drafter fully resident at agents x ctx)"] = _term(t["value"] * total_positions, t["label"], t["source"])
    marginal = sum(t["value"] for t in mark.values())
    fixed_total = sum(t["value"] for t in fixed.values())
    free = vram_gib * GIB - weights_gib * GIB - reserve_gib * GIB - fixed_total
    pooled = max(int(free // marginal), 0)
    return {"fmt": fmt, "vram_gib": vram_gib, "weights_gib": weights_gib, "reserve_gib": reserve_gib, "agents": agents, "ctx": ctx, "demand_positions": total_positions,
            "marginal_terms": mark, "marginal_bytes_per_position": marginal, "fixed_terms": fixed, "fixed_total_bytes": fixed_total,
            "free_for_pool_bytes": free, "pooled_positions": pooled, "positions_per_agent": pooled // agents, "fits_full_context": pooled >= total_positions,
            "bytes_needed_for_demand": marginal * total_positions, "shortfall_bytes": max(marginal * total_positions - free, 0),
            "min_weights_gib_for_demand": (vram_gib * GIB - reserve_gib * GIB - fixed_total - marginal * total_positions) / GIB,
            "labels": sorted({t["label"] for t in list(mark.values()) + list(fixed.values())})}
def render(results: list[dict]) -> str:
    out = []
    for r in results:
        title = f"### {r['fmt']}" + (", drafter fully resident" if r.get("draft_resident") else ", drafter by pool use")
        out += [title, "", f"Demand: {r['agents']} agents x {r['ctx']:,} = {r['demand_positions']:,} positions. Labels used: {', '.join(r['labels'])}.", "",
                "| term | label | bytes | MiB |", "|---|---|---:|---:|",
                f"| VRAM | given | {r['vram_gib'] * GIB:,.0f} | {r['vram_gib'] * 1024:,.1f} |",
                f"| minus weights ({r['weights_gib']} GiB) | given | {-r['weights_gib'] * GIB:,.0f} | {-r['weights_gib'] * 1024:,.1f} |",
                f"| minus reserve ({r['reserve_gib']} GiB) | given | {-r['reserve_gib'] * GIB:,.0f} | {-r['reserve_gib'] * 1024:,.1f} |"]
        for k, t in r["fixed_terms"].items():
            out.append(f"| minus {k} | {t['label']} | {-t['value']:,.0f} | {-t['value'] / MIB:,.1f} |")
        out.append(f"| **free for pooled K/V** | | {r['free_for_pool_bytes']:,.0f} | {r['free_for_pool_bytes'] / MIB:,.1f} |")
        out += ["", "| per-position term | label | bytes |", "|---|---|---:|"]
        for k, t in r["marginal_terms"].items():
            out.append(f"| {k} | {t['label']} | {t['value']:,.0f} |")
        out += [f"| **marginal bytes per pooled position** | | {r['marginal_bytes_per_position']:,.0f} |", "",
                f"Pooled positions = floor({r['free_for_pool_bytes']:,.0f} / {r['marginal_bytes_per_position']:,.0f}) = **{r['pooled_positions']:,}** "
                f"({r['positions_per_agent']:,} per agent). Full demand {r['demand_positions']:,}: **{'fits' if r['fits_full_context'] else 'does not fit'}**; "
                f"needs {r['bytes_needed_for_demand'] / GIB:,.2f} GiB, shortfall {r['shortfall_bytes'] / GIB:,.2f} GiB. " +
                (f"Weights would have to be at most {r['min_weights_gib_for_demand']:,.2f} GiB for the demand to fit."
                 if r["min_weights_gib_for_demand"] > 0 else "No weight budget makes the demand fit at this reserve."), ""]
    return "\n".join(out)
def build(measured: dict | None = None) -> list[dict]:
    res = []
    for fmt in FORMATS:
        for resident in (False, True):
            r = derive(fmt, measured=(measured or {}).get(fmt), draft_fully_resident=resident)
            r["draft_resident"] = resident
            res.append(r)
    return res
HEAD = """# Six-agent shared KV pool at 262,144 positions per agent
Code: `tools/wildfire/kv_pool_derive.py` (tests: `tests/wildfire/test_kv_pool_derive.py`). Inputs: `tools/quantize/kv_alloc.py` ([D], engine source, see `docs/KV_ALLOCATION_MODEL.md`)
and, when it exists, `tools/wildfire/kv_measure.py` fits from the wf-01-fl04-v2 runs ([M]). The native KV representation is not modified.
## Method
`pooled positions = floor((VRAM - weights - reserve - fixed) / marginal bytes per position)`, with VRAM 32 GiB, weights 20.5 GiB (the task's figure; the R0 pack's measured GPU
weights are 20.060 GiB + 0.275 GiB MTP, `docs/KV_ALLOCATION_MODEL.md`), reserve 1 GiB (the `--vram-reserve-mib 1024` FIRST LIGHT used). Six sessions each reserve
rope tables and cell scores at their own full context, so those two terms are charged at 6 x 262,144 positions and not by pool use. Everything else per position
(K/V payload, FP32 indexer keys of 128 B per position and layer, the drafter's K/V and its unused indexer rows) is shared. Whether the drafter's K/V is elastic or fully resident
at each session's context is not established (`ring = -1` in `mtp/load.cpp`); both cases are computed. `derived` means read from source, `measured` means a >= 2-capacity fit.
**Status: every term below is `derived` until the wf-01-fl04-v2 experiment is authorized and run; regenerate with `python3 tools/wildfire/kv_pool_derive.py --write` (add `--measured fits.json`).**
FP16 KV for the whole demand needs 31.9 to 35.1 GiB and cannot fit; the question is how far NVFP4 gets.
"""
def write_doc(path: pathlib.Path, measured: dict | None = None) -> None:
    res = build(measured)
    note = ("\n## Reading the result\nThe `Weights would have to be at most` figure (when present) is the weight budget at which the whole demand fits with the same reserve; compare it with "
            "the 20.5 GiB used here. The two drafter cases bound the unresolved elastic-versus-resident question; FL-04 v2's `draft_bytes` fits (marginal bytes per position at several "
            "capacities does not settle it by itself: a fully resident drafter shows up as the same marginal either way, so it is settled by the nvidia-smi footprint at a "
            "capacity where the session has not yet filled its context).\n")
    path.write_text(HEAD + "## Derivation\n" + render(res) + note)
def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--measured", type=pathlib.Path, help="kv_measure.py --json output")
    a = ap.parse_args(argv)
    measured = json.loads(a.measured.read_text())["fits"] if a.measured else None
    if a.write:
        write_doc(ROOT / "docs" / "KV_SIX_AGENT_POOL.md", measured)
    else:
        print(render(build(measured)))
    return 0
if __name__ == "__main__":
    raise SystemExit(main())

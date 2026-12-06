#!/usr/bin/env python3
"""Replay of burst-level results of Campaigns F, G, H (and the WILDFIRE II A1/B1 cells) with the corrected cohort attribution (CPU only; read-only on the evidence).
  burst_replay.py --results-root results --out-dir results/wildfire/wildfire2/flightcheck/burst-corrections --doc docs/FLIGHTCHECK_BURST_CORRECTIONS.md [--workers 16]
Each cell directory holds report.json, requests.json and server.stdout. The old burst figures (as published) are put beside the corrected ones. The cell is matched ONCE
(throughput_accounting.match_cell: one to one, by request identity, partitioned by burst cohort) and every burst reads only its own lines; an ambiguous or incomplete
attribution has null rates, never a guess. A cell without requests.json or server.stdout is `not_replayable`: nothing is inferred. A sustained (non-burst) cell has no
burst-level result. Whole-cell reports and measurements are never edited: the output is new files only (append-only correction). The cells are analysed in a process pool
(`--workers`, default 16); the result is independent of the worker count (tested against one worker)."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CAMPAIGNS = {
    "campaign-f": ("campaign-f", ("cf-*/*",), ("raw/cf-*/*",)),
    "campaign-g": ("campaign-g-cg-w1-r1", ("raw/cg-w1-r1/*",), ()),
    "campaign-h": ("campaign-h-ch-w1-r1", ("raw/run/h*",), ()),
    "wildfire2-a1": ("wildfire2-a1-r1", ("raw/run/wf2a-*",), ()),
    "wildfire2-b1": ("wildfire2-b1-r1", ("raw/run/wf2b-*",), ()),
}
FIELDS = ("aggregate_tok_s_in_saturation_window", "overlap", "server_decode_tok_s_per_request", "saturation_window_s")


def _sha(p: pathlib.Path) -> str | None:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None


def discover(root: pathlib.Path, campaign: str) -> list[pathlib.Path]:
    base, tracked, raw = CAMPAIGNS[campaign]
    cells: dict[str, pathlib.Path] = {}
    for pat in tracked + raw:                       # the raw copy wins when both exist; the tracked copy is the fallback
        for d in sorted((root / base).glob(pat)):
            if d.is_dir() and (d / "report.json").is_file():
                cells.setdefault(d.name, d)
                if "raw" in d.parts:
                    cells[d.name] = d
    return [cells[k] for k in sorted(cells)]


def _median(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def replay_cell(cell_dir: str) -> dict:
    """One cell directory, pure function of its files (so any worker count gives the same answer)."""
    import agent_load as al
    import throughput_accounting as ta
    d = pathlib.Path(cell_dir)
    out: dict = {"cell": d.name, "dir": str(d), "sha256": {n: _sha(d / n) for n in ("report.json", "requests.json", "server.stdout")}}
    try:
        rep = json.loads((d / "report.json").read_text())
    except (OSError, ValueError) as e:
        return dict(out, status="not_replayable", reason=f"report.json unreadable: {e}")
    if not rep.get("bursts"):
        return dict(out, status="no_burst_level_results", reason="a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched")
    miss = [n for n in ("requests.json", "server.stdout") if not (d / n).is_file()]
    if miss:
        return dict(out, status="not_replayable", reason=f"{', '.join(miss)} missing: the attribution cannot be recomputed and nothing is inferred")
    recs = json.loads((d / "requests.json").read_text())
    done = ta.parse_done_lines((d / "server.stdout").read_text(errors="replace"))
    cell = ta.match_cell(recs, done)
    pats, levels, repeats = str(rep.get("pattern", "")).split(","), rep.get("levels") or [], rep.get("repeats")
    order = [(p, int(L), b) for p in pats for L in levels for b in range(int(repeats or 0))]
    old = rep["bursts"]
    if len(order) != len(old):
        return dict(out, status="not_replayable", reason=f"the report lists {len(old)} bursts, its pattern/levels/repeats name {len(order)}: the burst order cannot be mapped")
    rows = []
    for (p, L, b), o in zip(order, old):
        name = f"{p}:{L}:{b}"
        members = [r for r in recs if r.get("pattern") == p and r.get("level") == L and r.get("burst") == b]
        c = cell["cohorts"].get(name, {"attribution": "no_server_evidence", "reasons": ["no completed request"]})
        new = al.burst_metrics(members, done, L, matched=cell["cohort_matches"].get(name, {}), attribution=c)
        row = {"pattern": p, "level": L, "burst": b, "requests": len(members), "old": {k: o.get(k) for k in FIELDS},
               "corrected": {k: new.get(k) for k in FIELDS} | {"attribution": new["attribution"], "attribution_reasons": new["attribution_reasons"], "within_burst_ties": new["within_burst_ties"],
                                                              "done_matched": new["done_matched"]}}
        orates, nrates = sorted(o.get("server_decode_tok_s_per_request") or []), sorted(new["server_decode_tok_s_per_request"])
        row["rates_changed"] = bool(nrates) and orates != nrates
        row["status"] = new["attribution"] if new["attribution"] != "exact" else ("changed" if row["rates_changed"] else "unchanged")
        rows.append(row)
    legacy = _legacy_match_count(recs, done)
    out.update(status="replayed", pattern=rep.get("pattern"), levels=levels, repeats=repeats, bursts=rows,
               requests=len([r for r in recs if r.get("ok")]), done_lines=len(done), unmatched_done_lines=len(cell["unmatched_done"]),
               whole_cell={"matched_before": legacy, "matched_after": len(cell["matches"]), "report_done_gate": (rep.get("done_gate") or {}).get("result"),
                           "note": "the report's separated/whole-cell figures are not recomputed or edited here; `matched_before` is the first-unused-line count the old matcher gives on the same lines"})
    out["summary"] = summarize(rows)
    return out


def _legacy_match_count(recs: list[dict], done: list[dict]) -> int:
    left, n = list(done), 0
    for r in sorted((r for r in recs if r.get("ok")), key=lambda r: r["t_end"]):
        i = next((i for i, x in enumerate(left) if x["prompt"] == r.get("prompt_tokens") and x["generated"] == r.get("completion_tokens")), None)
        if i is not None:
            left.pop(i)
            n += 1
    return n


def summarize(rows: list[dict]) -> dict:
    by: dict[str, int] = {}
    for r in rows:
        by[r["status"]] = by.get(r["status"], 0) + 1
    levels = {}
    for key in sorted({(r["pattern"], r["level"]) for r in rows}):
        rs = [r for r in rows if (r["pattern"], r["level"]) == key]
        exact = [r for r in rs if r["corrected"]["attribution"] == "exact"]
        levels[f"{key[0]}:{key[1]}"] = {"bursts": len(rs), "exact": len(exact), "old_aggregate_median": _median(r["old"]["aggregate_tok_s_in_saturation_window"] for r in rs),
                                        "corrected_aggregate_median": _median(r["corrected"]["aggregate_tok_s_in_saturation_window"] for r in exact)}
    return {"by_status": by, "levels": levels}


def run(cells: list[pathlib.Path], workers: int) -> list[dict]:
    paths = [str(c) for c in cells]
    if workers <= 1 or len(paths) <= 1:
        return [replay_cell(p) for p in paths]
    with ProcessPoolExecutor(max_workers=min(workers, len(paths))) as ex:
        return list(ex.map(replay_cell, paths))


def render(docs: dict) -> str:
    L = ["# FLIGHTCHECK burst-level corrections (append-only)", "",
         "Historical burst reports matched every burst against the whole cell's server done lines, so a burst whose requests had the same (prompt, generated) counts as an earlier burst "
         "read that burst's lines. `tools/wildfire/burst_replay.py` recomputes each burst from the cell's own `requests.json` and `server.stdout`: the cell is matched once, one to one, "
         "and each burst reads only its own cohort's lines (`throughput_accounting.match_cell`). Where the attribution cannot be decided the corrected figure is null. "
         "Nothing was inferred for a cell without its requests or server log. The original reports, `report.json` files and whole-cell measurements are unchanged and stay on record; "
         "this document and `results/wildfire/wildfire2/flightcheck/burst-corrections/*.json` only add to them.", "",
         "How to read the tables. `changed` means the per-request server rates the report published differ from the rates of the burst's own lines; `unchanged` means they are equal; "
         "`ambiguous` and `incomplete` bursts have no corrected figure (a duplicate, missing or tied done line, or a done list that is not the cell's own). The old aggregate columns can also "
         "differ for a second, older reason that this replay does not touch: Campaign G and H reports before accounting version 2 divided reasoning tokens by the content-event interval "
         "(about 2x; see `docs/CAMPAIGN_G_ANALYSIS_CORRECTION_1.md`). The corrected aggregate uses the current canonical accounting on the burst's own lines, so the two effects are "
         "not separated in the median columns; the per-burst rows in the JSON give the old and corrected rates side by side. A burst median covers the bursts that have a figure. "
         "Whole-cell measurements (`separated`, done-line gate) are valid as published and are not part of this correction.", ""]
    for camp, cells in docs.items():
        L += [f"## {camp}", ""]
        rep = [c for c in cells if c["status"] == "replayed"]
        L.append(f"Cells: {len(cells)} ({len(rep)} replayed, {sum(1 for c in cells if c['status'] == 'no_burst_level_results')} without burst-level results, "
                 f"{sum(1 for c in cells if c['status'] == 'not_replayable')} not replayable).")
        L.append("")
        if rep:
            L += ["| cell | bursts | unchanged | changed | ambiguous | incomplete | old median tok/s per level | corrected median tok/s per level |", "|---|---|---|---|---|---|---|---|"]
            for c in rep:
                s = c["summary"]
                by = s["by_status"]
                oldm = ", ".join(f"{k} {v['old_aggregate_median']:.1f}" for k, v in s["levels"].items() if v["old_aggregate_median"] is not None)
                newm = ", ".join(f"{k} {v['corrected_aggregate_median']:.1f}" for k, v in s["levels"].items() if v["corrected_aggregate_median"] is not None) or "null"
                L.append(f"| {c['cell']} | {len(c['bursts'])} | {by.get('unchanged', 0)} | {by.get('changed', 0)} | {by.get('ambiguous', 0)} | {by.get('incomplete', 0) + by.get('no_server_evidence', 0)} | {oldm} | {newm} |")
            L.append("")
        for c in cells:
            if c["status"] != "replayed":
                L.append(f"- `{c['cell']}`: {c['status']}: {c['reason']}")
        L.append("")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results-root", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--doc")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--campaign", action="append", choices=sorted(CAMPAIGNS))
    a = ap.parse_args(argv)
    root = pathlib.Path(a.results_root)
    out = pathlib.Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    docs = {}
    for camp in a.campaign or sorted(CAMPAIGNS):
        cells = discover(root, camp)
        res = run(cells, a.workers)
        docs[camp] = res
        (out / f"{camp}.json").write_text(json.dumps({"campaign": camp, "kind": "burst-level correction (append-only)", "cells": res}, indent=1, sort_keys=True) + "\n")
        print(f"{camp}: {len(res)} cells, " + ", ".join(f"{k}={v}" for k, v in sorted({s: sum(1 for c in res if c['status'] == s) for s in {c['status'] for c in res}}.items())))
    if a.doc:
        pathlib.Path(a.doc).write_text(render(docs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

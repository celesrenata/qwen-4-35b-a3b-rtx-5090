#!/usr/bin/env python3
"""POSTINT rows-per-expert capture cell, analysis half (CPU only, reads the scheduler-event JSONL; starts no engine).
  rpe_analyze.py EVENTS.jsonl [EVENTS2.jsonl ...] [--min-windows 200] [--json OUT]
Input: the `expert` records of an engine run with BASALT_QWEN4_SCHED_EVENTS=<file> BASALT_QWEN4_SCHED_CATEGORIES=expert (patch 0017/0023, in series.integrated).
Each record is one verification window: for every (layer, expert) pair selected at least once, the number of window rows that selected it, binned [1, 2, 3-4, 5-8, 9+], plus
the window's maximum. "Rows per expert" = that count. This tool aggregates over windows and decides the archived-DP8 question (tools/tensorfire/archive/README.md on branch
`tensorfire`: DP8 is conditional above ~8 rows per expert; measured win 7.5 % at 16 rows/expert, 17 % at 32; crossover between 8 and 16; no 12-row cell).
Decision thresholds (written before any run):
  NOT_REACHED     tokens_per_expert_max <= 8 in every window                                  -> DP8 stays archived
  RARE            some window above 8, but the lower-bound entry share above 8 is < 0.10      -> DP8 stays archived
  REACHED         lower-bound entry share above 8 >= 0.10 (and >= min-windows windows)         -> run the DP8 microbench at the observed occupancy and read the
                                                                                               expert kernels' share of the verify window in the nsys cell
  INSUFFICIENT    fewer than --min-windows expert windows                                      -> no verdict
Lower-bound entry share above 8 = 9 * (pairs in bin 9+) / (routed entries); the 9+ bin is open-ended, so this is a floor. Entries = sum of rows * k * layers over the windows.
The `expert` category adds one counting kernel per MoE layer to every captured graph (perturbing): the cell is its own control arm, never a throughput or nsys-timing cell."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys

BINS = ("1", "2", "3-4", "5-8", "9+")
SHARE_THRESHOLD = 0.10
DP8_ROWS = 8


def load(path) -> list[dict]:
    out = []
    for n, line in enumerate(pathlib.Path(path).read_text().splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError(f"{path}:{n}: not JSON ({e})") from e
    return out


def analyze(records: list[dict], min_windows: int = 200) -> dict:
    ex = [r for r in records if r.get("ev") == "expert"]
    res: dict = {"windows": len(ex), "bins": list(BINS), "dp8_rows": DP8_ROWS, "share_threshold": SHARE_THRESHOLD, "min_windows": min_windows}
    if not ex:
        res.update(verdict="INSUFFICIENT", note="no expert records: category `expert` was not on, or the engine wrote none")
        return res
    hist = [0] * 5
    entries = 0
    over8_windows = 0
    max_rows = 0
    by_rows: dict[int, dict] = {}
    for r in ex:
        h = r["tokens_per_expert"]
        e = int(r["rows"]) * int(r["k"]) * int(r["layers"])
        mx = int(r["tokens_per_expert_max"])
        for i, v in enumerate(h):
            hist[i] += v
        entries += e
        max_rows = max(max_rows, mx)
        over8_windows += mx > DP8_ROWS
        d = by_rows.setdefault(int(r["rows"]), {"windows": 0, "hist": [0] * 5, "entries": 0, "max": 0, "windows_over8": 0})
        d["windows"] += 1
        d["entries"] += e
        d["max"] = max(d["max"], mx)
        d["windows_over8"] += mx > DP8_ROWS
        for i, v in enumerate(h):
            d["hist"][i] += v

    def share(h9: int, ent: int) -> float:
        return round(9 * h9 / ent, 4) if ent else 0.0

    for d in by_rows.values():
        d["lower_bound_entry_share_over8"] = share(d["hist"][4], d["entries"])
    res.update(pairs_by_bin=dict(zip(BINS, hist)), entries=entries, tokens_per_expert_max=max_rows, windows_over8=over8_windows,
               windows_over8_frac=round(over8_windows / len(ex), 4), lower_bound_entry_share_over8=share(hist[4], entries),
               by_rows={str(k): by_rows[k] for k in sorted(by_rows)},
               paths=sorted({r.get("path") for r in ex}), segs_max=max(int(r.get("segs", 0)) for r in ex))
    if len(ex) < min_windows:
        res["verdict"] = "INSUFFICIENT"
    elif max_rows <= DP8_ROWS:
        res["verdict"] = "NOT_REACHED"
    elif res["lower_bound_entry_share_over8"] < SHARE_THRESHOLD:
        res["verdict"] = "RARE"
    else:
        res["verdict"] = "REACHED"
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("events", nargs="+")
    ap.add_argument("--min-windows", type=int, default=200)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    recs: list[dict] = []
    for p in a.events:
        recs += load(p)
    res = analyze(recs, a.min_windows)
    text = json.dumps(res, indent=1, sort_keys=True)
    if a.json:
        pathlib.Path(a.json).write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""POSTINT matched-comparison metric: committed tokens per verification millisecond, and acceptance (CPU only; reads files a finished run wrote).
  ctpvms.py --events EVENTS.jsonl --proposals PROPOSALS.jsonl [--json OUT]
EVENTS: BASALT_QWEN4_SCHED_EVENTS with categories iter,rows (host side, non-perturbing). One `iter` record = one target (verification) window; its duration is t_end_ns - t_ns.
PROPOSALS: BASALT_QWEN4_PROPOSAL_LOG, one record per session per window: T (window width, T - 1 drafts), accepted, committed (accepted + 1 ids).
  committed_per_verify_ms = sum(len(committed)) / sum(window ms)        acceptance = sum(accepted) / sum(T - 1) over windows with T > 1
Both sums cover the whole run of one arm; arms use the same prompts, so the cold burst's prefill adds no verify windows to either. The windows' ms include any
capture of a new row count (reported separately as `capture_windows`), so a graph's first-use cost is visible, not hidden."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys


def lines(path):
    return [json.loads(x) for x in pathlib.Path(path).read_text().splitlines() if x.strip()]


def compute(events: list[dict], proposals: list[dict]) -> dict:
    it = [r for r in events if r.get("ev") == "iter"]
    ms = sum((r["t_end_ns"] - r["t_ns"]) for r in it) / 1e6
    committed = sum(len(p["committed"]) for p in proposals)
    drafts = sum(p["T"] - 1 for p in proposals if p["T"] > 1)
    acc = sum(p["accepted"] for p in proposals if p["T"] > 1)
    return {"windows": len(it), "proposal_records": len(proposals), "verify_ms": round(ms, 3), "committed_tokens": committed,
            "committed_per_verify_ms": round(committed / ms, 4) if ms > 0 else None, "drafted": drafts, "accepted": acc,
            "acceptance": round(acc / drafts, 4) if drafts else None, "capture_windows": sum(1 for r in it if r.get("graph_mode") == "capture"),
            "mean_rows": round(sum(r.get("packed_rows", 0) for r in it) / len(it), 3) if it else None}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--events", required=True)
    ap.add_argument("--proposals", required=True)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    res = compute(lines(a.events), lines(a.proposals))
    text = json.dumps(res, indent=1, sort_keys=True)
    if a.json:
        pathlib.Path(a.json).write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

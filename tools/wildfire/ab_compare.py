#!/usr/bin/env python3
"""Evaluate the wf-06 toolchain A/B from the step stdout files (CPU only, after the run).
    ab_compare.py RUN_DIR [--out FILE.json]
Reads RUN_DIR/greedy_{A1,B1,B2,A2}.stdout (the engine's report: `output  :` ids, `decode N tokens in X ms -> Y tok/s`, `(time to first token Z ms)`).
Exit 0 when all four generated id lists are identical, 1 otherwise; the throughput figures are reported either way and are never a pass criterion."""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import statistics
import sys
DECODE = re.compile(r"^decode\s+(\d+) tokens in ([\d.]+) ms\s+->\s+([\d.]+) tok/s", re.M)
TTFT = re.compile(r"time to first token ([\d.]+) ms")
OUT = re.compile(r"^output  :(.*)$", re.M)
ARMS = {"A1": "A", "B1": "B", "B2": "B", "A2": "A"}
def parse(text: str) -> dict:
    o, d, t = OUT.search(text), DECODE.search(text), TTFT.search(text)
    return {"ids": [int(x) for x in o.group(1).split()] if o else None, "decode_tokens": int(d.group(1)) if d else None,
            "decode_ms": float(d.group(2)) if d else None, "decode_tok_s": float(d.group(3)) if d else None, "ttft_ms": float(t.group(1)) if t else None}
def evaluate(texts: dict[str, str]) -> dict:
    runs = {k: parse(v) for k, v in texts.items()}
    ids = [r["ids"] for r in runs.values()]
    identical = bool(ids) and all(i is not None for i in ids) and all(i == ids[0] for i in ids)
    first_diff = None
    if not identical and ids and all(i is not None for i in ids):
        ref = ids[0]
        for k, r in runs.items():
            for pos, (x, y) in enumerate(zip(ref, r["ids"])):
                if x != y:
                    first_diff = {"run": k, "position": pos}
                    break
            else:
                if len(ref) != len(r["ids"]) and first_diff is None:
                    first_diff = {"run": k, "position": min(len(ref), len(r["ids"])), "length": [len(ref), len(r["ids"])]}
            if first_diff:
                break
    arms = {}
    for arm in ("A", "B"):
        rs = [runs[k] for k, a in ARMS.items() if a == arm and k in runs]
        for key in ("decode_tok_s", "ttft_ms"):
            vals = [r[key] for r in rs if r[key] is not None]
            arms.setdefault(arm, {})[key] = {"runs": vals, "mean": statistics.fmean(vals) if vals else None}
    ratio = None
    a, b = arms.get("A", {}).get("decode_tok_s", {}).get("mean"), arms.get("B", {}).get("decode_tok_s", {}).get("mean")
    if a and b:
        ratio = b / a
    return {"identical_ids": identical, "first_difference": first_diff, "runs": {k: {x: y for x, y in r.items() if x != "ids"} | {"n_ids": len(r["ids"] or [])} for k, r in runs.items()},
            "arms": arms, "decode_ratio_B_over_A": ratio, "note": "A = CUDA 13.3 control, B = CUDA 13.5; toolchain A/B, not a compiler-only A/B"}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--out")
    ns = ap.parse_args(argv)
    d = pathlib.Path(ns.run_dir)
    rep = evaluate({k: (d / f"greedy_{k}.stdout").read_text(errors="replace") for k in ARMS if (d / f"greedy_{k}.stdout").exists()})
    if ns.out:
        pathlib.Path(ns.out).write_text(json.dumps(rep, indent=1, sort_keys=True))
    print(json.dumps(rep, indent=1, sort_keys=True))
    return 0 if rep["identical_ids"] else 1
if __name__ == "__main__":
    sys.exit(main())

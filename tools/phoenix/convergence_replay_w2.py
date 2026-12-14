#!/usr/bin/env python3
"""CONVERGENCE: replay of the BREAKOUT W2 GRIDLOCK evidence through the corrected accounting (gridlock_accounting.common_saturation). CPU only; reads requests.json and server.stdout of
the four BO-GL-* cells of an executed W2 run tree and writes one JSON with, per cell and burst, the headline rate before (canonical, throughput_accounting) and after (common saturation
interval only), the tokens that were outside the interval, the per-session rates, TTFT and the fairness index.
  convergence_replay_w2.py --run-tree DIR [--out results/phoenix/convergence/w2-corrected-accounting.json]"""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gridlock_accounting as ga  # noqa: E402
CELLS = ("BO-GL-u7-nvfp4-n1", "BO-GL-u7-nvfp4-n2", "BO-GL-ba-nvfp4-n2", "BO-GL-u7-int8-n2")
def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()
def replay(tree: pathlib.Path) -> dict:
    out = {"schema": "foxfire-convergence-w2-corrected-accounting-v1", "source": "BREAKOUT W2 run tree (executed, plan foxfire-breakout-w2-v1); evidence files hashed below", "cells": {}}
    for cid in CELLS:
        d = tree / cid
        reqs, srv = json.loads((d / "requests.json").read_text()), (d / "server.stdout").read_text()
        doc = ga.analyze_cell(reqs, srv)
        pat = doc["patterns"]["conc"]
        row = {"evidence_sha256": {"requests.json": sha(d / "requests.json"), "server.stdout": sha(d / "server.stdout")}, "levels": {}}
        for lv, r in pat.items():
            cs, can = r["common_saturation"], r["canonical"]
            row["levels"][str(lv)] = {
                "canonical_aggregate_tok_s_median": can["aggregate_tok_s_median"], "common_saturation_aggregate_tok_s_median": cs["aggregate_tok_s_median"],
                "server_decode_union_tok_s_all_bursts": (r["all"] or {}).get("server_decode_union", {}).get("tok_s"), "whole_request_wall_tok_s": (r["all"] or {}).get("whole_request_wall", {}).get("tok_s"),
                "uncorrected_decode_active_tok_s": (r["all"] or {}).get("uncorrected_decode_active", {}).get("tok_s"),
                "per_session_tok_s_median": cs["per_session_tok_s_median"], "fairness_jain_median": cs["fairness_jain_median"], "tokens_outside_interval_total": cs["tokens_outside_interval_total"],
                "bursts": [{"window_s": b["window_s"], "aggregate_tok_s": b.get("aggregate_tok_s"), "tokens_in_interval": b.get("tokens_in_interval"), "tokens_outside_interval": b.get("tokens_outside_interval"),
                            "per_session_tok_s": [round(x["tok_s_in_interval"], 1) for x in b["per_session"]], "ttft_s": [x["ttft_s"] for x in b["per_session"]], "incomplete": b["incomplete"]} for b in cs["bursts"]]}
        out["cells"][cid] = row
    return out
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-tree", required=True)
    ap.add_argument("--out", default=str(ROOT / "results/phoenix/convergence/w2-corrected-accounting.json"))
    a = ap.parse_args(argv)
    doc = replay(pathlib.Path(a.run_tree))
    pathlib.Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    for cid, row in doc["cells"].items():
        for lv, r in row["levels"].items():
            print(f"{cid} L{lv}: canonical {r['canonical_aggregate_tok_s_median']}, common-saturation {r['common_saturation_aggregate_tok_s_median']}, union-of-intervals {r['server_decode_union_tok_s_all_bursts']}, whole-request {r['whole_request_wall_tok_s']}, outside tokens {r['tokens_outside_interval_total']}")
    return 0
if __name__ == "__main__":
    sys.exit(main())

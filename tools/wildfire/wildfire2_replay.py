#!/usr/bin/env python3
"""Replay of Campaigns F, G and H through the canonical throughput accounting (CPU only; reads raw evidence, never writes under a raw/ directory, never opens a sqlite).
  python3 tools/wildfire/wildfire2_replay.py [--results RESULTS_DIR] [--campaign f|g|h ...]
Each campaign's output is a NEW append-only directory beside the original analysis (originals are never edited; an existing file with different bytes is refused):
  Campaign H  results/campaign-h-ch-w1-r1/analysis/correction-1/     G  results/campaign-g-cg-w1-r1/analysis/correction-2/ (correction-1 is the done-line reprocess)
  Campaign F  results/campaign-f/analysis/correction-1/
holding throughput-replay.json, THROUGHPUT_CORRECTION.md and SHA256SUMS. Every cell carries `evidence` (`sufficient` or `insufficient` with the reasons) and the figure the
original report printed next to the canonical one. Kinds of cell:
  burst      agent_load --burst cells (requests.json + server.stdout): per level, the median saturation-window aggregate over bursts that overlap, original v1 against canonical
  sustained  agent_load sustained cells: canonical committed tokens over the measure window against the original aggregate
  bench      spec_bench_client single-session cells (bench.json): the server's committed-token rate per request against the client's uncorrected rate
Exit 0 written, 2 usage or refusal."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import statistics
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import campaign_g_reprocess as cgr  # noqa: E402
import throughput_accounting as ta  # noqa: E402
ROOT = HERE.parents[1]
CAMPAIGNS = {
    "h": {"name": "Campaign H", "raw": "campaign-h-ch-w1-r1/raw/run", "out": "campaign-h-ch-w1-r1/analysis/correction-1", "id": "campaign-h-throughput-replay-1"},
    "g": {"name": "Campaign G", "raw": "campaign-g-cg-w1-r1/raw/cg-w1-r1", "out": "campaign-g-cg-w1-r1/analysis/correction-2", "id": "campaign-g-throughput-replay-2"},
    "f": {"name": "Campaign F", "raw": "campaign-f", "out": "campaign-f/analysis/correction-1", "id": "campaign-f-throughput-replay-1"},
}
def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()
def _load(p: pathlib.Path):
    return json.loads(p.read_text())
def old_burst_levels(report: dict) -> dict:
    out: dict = {}
    for b in report.get("bursts") or []:
        if b.get("aggregate_tok_s_in_saturation_window") is not None:
            out.setdefault(b["level"], []).append(b["aggregate_tok_s_in_saturation_window"])
    return {str(k): statistics.median(v) for k, v in sorted(out.items())}
def burst_cell(d: pathlib.Path, name: str) -> dict:
    recs = _load(d / "requests.json")
    so = d / "server.stdout"
    text = so.read_text(errors="replace") if so.exists() else None
    rep = _load(d / "report.json") if (d / "report.json").exists() else {}
    spec_off = "-s0-" in name or name.endswith("-s0") or "s0-up" in name
    cr = ta.cell_report(recs, text, one_token_per_event=spec_off)
    reasons = []
    if text is None:
        reasons.append("no server.stdout: no committed-token counter, stream-only lower bound")
    ok = [r for r in recs if r.get("ok")]
    done = ta.parse_done_lines(text) if text else []
    matched = len(ta.match_done(ok, done))
    if text is not None and matched != len(ok):
        reasons.append(f"{len(ok) - matched} of {len(ok)} completed requests have no matching server done line")
    if len(ok) != len(recs):
        reasons.append(f"{len(recs) - len(ok)} of {len(recs)} requests did not complete")
    out = {"kind": "burst", "evidence": "sufficient" if not reasons else "insufficient", "evidence_reasons": reasons, "requests": len(recs), "completed": len(ok), "done_matched": matched,
           "flags": cr["flags"], "levels": {}, "original_report_levels_median_aggregate_tok_s": old_burst_levels(rep)}
    for key, lv in cr["levels"].items():
        level = key.split(":")[1]
        old = out["original_report_levels_median_aggregate_tok_s"].get(level)
        new = lv["aggregate_tok_s_all_median"]
        out["levels"][key] = dict(lv, original_v1_aggregate_tok_s=old, original_over_canonical=(old / new) if old and new else None)
    out["bursts"] = [{k: b[k] for k in ("pattern", "level", "burst", "requests", "saturation_window_s", "tokens_in_saturation_window", "aggregate_tok_s", "overlap", "overlap_ok", "bases")} for b in cr["bursts"]]
    live = ta.live_totals(text) if text else []
    by_s: dict = {}
    for t in live:
        by_s.setdefault(t["sessions"], []).append(t["total_tok_s"])
    out["server_live_total_tok_s_by_sessions"] = {str(k): {"n": len(v), "median": statistics.median(v), "max": max(v)} for k, v in sorted(by_s.items())}
    se = d / "sched.jsonl"
    if se.exists():
        import sched_events
        try:
            out["sched_rate"] = ta.sched_rate(sched_events.load(se), spec_off=spec_off)
        except ValueError as e:
            out["sched_rate"] = {"error": str(e)}
    return out
def sustained_cell(d: pathlib.Path) -> dict:
    recs = _load(d / "requests.json")
    rep = _load(d / "report.json")
    ph = rep.get("phases_s") or {}
    w0, w1 = ph.get("warmup", 0.0), ph.get("warmup", 0.0) + ph.get("measure", rep.get("window_s", 0.0))
    so = d / "server.stdout"
    text = so.read_text(errors="replace") if so.exists() else None
    reasons = [] if text else ["no server.stdout: committed tokens are usage counts"]
    accs = ta.account_cell(recs, text)
    ok = [r for r in recs if r.get("ok")]
    matched = len(ta.match_done(ok, ta.parse_done_lines(text))) if text else 0
    if text and matched != len(ok):
        reasons.append(f"{len(ok) - matched} of {len(ok)} completed requests have no matching server done line")
    agg = ta.aggregate(accs, w0, w1)
    return {"kind": "sustained", "evidence": "sufficient" if not reasons else "insufficient", "evidence_reasons": reasons, "window": [w0, w1], "requests": len(recs), "done_matched": matched,
            "original_aggregate_tok_s": rep.get("aggregate_tok_s"), "canonical": {k: agg[k] for k in ("committed_tokens_in_window", "tok_per_window_s", "decode_active_s", "tok_per_decode_active_s", "cohorts", "basis_counts", "numerators_whole_requests", "no_request_in_flight_s")},
            "original_over_canonical_window_rate": (rep["aggregate_tok_s"] / agg["tok_per_window_s"]) if rep.get("aggregate_tok_s") and agg["tok_per_window_s"] else None}
def bench_cell(d: pathlib.Path) -> dict:
    b = _load(d / "bench.json")
    reqs = b.get("requests") or []
    if not reqs:
        return {"kind": "bench", "evidence": "insufficient", "evidence_reasons": ["bench.json has no requests"]}
    so = d / "bench.server.stdout"
    lines = ta.parse_done_lines(so.read_text(errors="replace")) if so.exists() else []
    rows = []
    for r in reqs:
        if not r.get("counts_valid"):
            continue
        if not r.get("done_matched"):          # the cell's own done-gate did not match (Campaign F/G parser defect): match by prompt and generated counts, each line once
            i = next((i for i, x in enumerate(lines) if x["prompt"] == r.get("prompt_tokens") and x["generated"] == r.get("completion_tokens")), None)
            if i is not None:
                x = lines.pop(i)
                r = dict(r, done=dict(x, finish=x["end"]), done_matched=True)
        rows.append(ta.account_bench_request(r))
    srv = [r["server_decode_tok_s"] for r in rows if r["server_decode_tok_s"]]
    cli = [r["client_decode_tok_s_uncorrected"] for r in rows if r["client_decode_tok_s_uncorrected"]]
    ratio = [r["client_over_server"] for r in rows if r["client_over_server"]]
    reasons = []
    if len(srv) != len(rows):
        reasons.append(f"{len(rows) - len(srv)} of {len(rows)} requests have no matched server done line")
    return {"kind": "bench", "evidence": "sufficient" if not reasons else "insufficient", "evidence_reasons": reasons, "requests": len(reqs), "valid_requests": len(rows),
            "server_decode_tok_s": {"median": ta.median(srv), "min": min(srv, default=None), "max": max(srv, default=None)},
            "client_decode_tok_s_uncorrected": {"median": ta.median(cli)}, "client_over_server_median": ta.median(ratio),
            "generated_tokens": sum(r["generated_tokens"] or 0 for r in rows), "content_events": sum(r["content_events"] or 0 for r in rows)}
def replay(campaign: str, results: pathlib.Path) -> dict:
    spec = CAMPAIGNS[campaign]
    base = results / spec["raw"]
    cells: dict = {}
    dirs = sorted(p for p in base.rglob("*") if p.is_dir() and ((p / "requests.json").exists() or (p / "bench.json").exists()))
    for d in dirs:
        if campaign == "f" and ("raw" in d.relative_to(base).parts or "analysis" in d.relative_to(base).parts):
            continue                                  # campaign-f/raw duplicates campaign-f/cf-w*-r1
        name = d.name
        try:
            if (d / "requests.json").exists():
                reqs = _load(d / "requests.json")
                if reqs and isinstance(reqs, list) and reqs[0].get("pattern"):
                    cells[name] = burst_cell(d, name)
                elif (d / "report.json").exists() and reqs and isinstance(reqs, list):
                    cells[name] = sustained_cell(d)
                else:
                    cells[name] = {"kind": "unknown", "evidence": "insufficient", "evidence_reasons": ["requests.json is not an agent_load record list"]}
            else:
                cells[name] = bench_cell(d)
        except (OSError, ValueError, KeyError) as e:
            cells[name] = {"kind": "unreadable", "evidence": "insufficient", "evidence_reasons": [f"{type(e).__name__}: {e}"]}
    return {"schema": "wildfire2-throughput-replay-v1", "id": spec["id"], "campaign": spec["name"], "append_only": True,
            "supersedes": "none: the original reports and raw evidence are untouched; this is a correction added beside them",
            "implementation": "tools/wildfire/throughput_accounting.py", "cells": cells}
def markdown(doc: dict) -> str:
    L = [f"# {doc['campaign']}: throughput accounting correction", "",
         "Append-only. Original reports and raw evidence are unchanged. Generated by `tools/wildfire/wildfire2_replay.py` through `tools/wildfire/throughput_accounting.py`.", "",
         "Root cause of the window rates about twice the server rate: the original numerator was the usage completion count (reasoning tokens included, never streamed) and the",
         "denominator ran from the first content event, so the reasoning tokens were divided by an interval that does not contain them. The canonical figure divides the",
         "server's committed tokens by the server decode interval. No figure here is an original divided by two; `original / canonical` is a measured ratio per cell.", ""]
    bursts = {k: v for k, v in doc["cells"].items() if v["kind"] == "burst"}
    if bursts:
        L += ["## Burst cells (saturation-window aggregate, median over bursts)", "", "| cell | level | evidence | original v1 tok/s | canonical tok/s | original / canonical | bursts overlapping >= 0.80 | per-request server tok/s |",
              "|---|---|---|---:|---:|---:|---:|---:|"]
        for k, v in bursts.items():
            for lk, lv in v["levels"].items():
                f = lambda x, p=1: "n/a" if x is None else f"{x:.{p}f}"    # noqa: E731
                L.append(f"| {k} | {lk} | {v['evidence']} | {f(lv['original_v1_aggregate_tok_s'])} | {f(lv['aggregate_tok_s_all_median'])} | {f(lv['original_over_canonical'], 2)} | {lv['valid_bursts']}/{lv['bursts']} | {f(lv['per_request_server_tok_s_median'])} |")
        L.append("")
    sus = {k: v for k, v in doc["cells"].items() if v["kind"] == "sustained"}
    if sus:
        L += ["## Sustained cells (measure window)", "", "| cell | evidence | original aggregate tok/s | canonical committed tok/s over window | canonical tok/s per decode-active s | original / canonical |", "|---|---|---:|---:|---:|---:|"]
        for k, v in sus.items():
            c = v["canonical"]
            f = lambda x, p=1: "n/a" if x is None else f"{x:.{p}f}"    # noqa: E731
            L.append(f"| {k} | {v['evidence']} | {f(v['original_aggregate_tok_s'])} | {f(c['tok_per_window_s'])} | {f(c['tok_per_decode_active_s'])} | {f(v['original_over_canonical_window_rate'], 3)} |")
        L.append("")
    ben = {k: v for k, v in doc["cells"].items() if v["kind"] == "bench"}
    if ben:
        L += ["## Single-session cells (server committed-token rate against the client's uncorrected rate)", "", "| cell | evidence | requests | server tok/s median | client uncorrected tok/s median | client / server |", "|---|---|---:|---:|---:|---:|"]
        for k, v in ben.items():
            if v.get("valid_requests") is None:
                L.append(f"| {k} | {v['evidence']}: {'; '.join(v['evidence_reasons'])} | | | | |")
                continue
            f = lambda x, p=1: "n/a" if x is None else f"{x:.{p}f}"    # noqa: E731
            L.append(f"| {k} | {v['evidence']} | {v['valid_requests']} | {f(v['server_decode_tok_s']['median'])} | {f(v['client_decode_tok_s_uncorrected']['median'])} | {f(v['client_over_server_median'], 2)} |")
        L.append("")
    other = {k: v for k, v in doc["cells"].items() if v["kind"] in ("unknown", "unreadable")}
    if other:
        L += ["## Cells without sufficient raw evidence", ""] + [f"- {k}: {'; '.join(v['evidence_reasons'])}" for k, v in other.items()] + [""]
    insuff = [f"- {k}: {'; '.join(v['evidence_reasons'])}" for k, v in doc["cells"].items() if v["evidence"] == "insufficient" and v["kind"] not in ("unknown", "unreadable")]
    if insuff:
        L += ["## Insufficient evidence (figure reported with its limits)", ""] + insuff + [""]
    return "\n".join(L) + "\n"
def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [clean(x) for x in o]
    return o
def write(campaign: str, results: pathlib.Path, out: pathlib.Path | None = None) -> pathlib.Path:
    spec = CAMPAIGNS[campaign]
    out = out or (results / spec["out"])
    base = results / spec["raw"]
    guards = sorted(base.glob("cf-w*-r1")) + [base / "raw"] if campaign == "f" else [base]       # F's raw cells are campaign-f/cf-w*-r1 (and its raw/ copy)
    o = out.resolve()
    if "raw" in out.relative_to(results).parts or any(g.resolve() == o or g.resolve() in o.parents for g in guards if g.exists()):
        raise ValueError(f"output {out} is under raw evidence")
    doc = clean(replay(campaign, results))
    files = {"throughput-replay.json": (json.dumps(doc, indent=1, sort_keys=True, default=list) + "\n").encode(), "THROUGHPUT_CORRECTION.md": markdown(doc).encode()}
    files["SHA256SUMS"] = "".join(f"{sha(files[k])}  {k}\n" for k in sorted(files)).encode()
    for k, v in files.items():
        cgr.write_new(out / k, v)
    return out
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default=str(ROOT / "results"))
    ap.add_argument("--campaign", action="append", choices=sorted(CAMPAIGNS))
    a = ap.parse_args(argv)
    results = pathlib.Path(a.results)
    for c in a.campaign or sorted(CAMPAIGNS):
        try:
            print(write(c, results))
        except (OSError, ValueError) as e:
            print(f"wildfire2_replay: {c}: {e}", file=sys.stderr)
            return 2
    return 0
if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Rank optimization candidates by expected validated gain per GPU-hour of validation. CPU only; reads one JSON file of items.
An item is ranked only if it names a MEASURED bottleneck (an Nsight, counter or wall-clock result with a share of step time) and changes ONE axis.
Refused, with the reasons listed and never ranked: no measured bottleneck, a bottleneck known only from static register counts, SASS or novelty, a share outside (0, 1],
a missing field, a candidate that bundles precision, compiler and kernel changes, a non-positive validation cost.
Score (documented, so it can be checked by hand):
    f = measured share of step time the intervention touches          s = expected speedup of that share (>= 1)
    gain        = 1 / ((1 - f) + f / s) - 1                           end-to-end throughput gain (Amdahl)
    expected    = gain * p_promote                                    p_promote = probability of passing the promotion criteria
    score       = baseline_tasks_per_gpu_hour * expected / validation_gpu_hours      expected validated extra tasks per GPU-hour spent validating
`baseline_tasks_per_gpu_hour` defaults to 1.0 (then the score is relative); pass the measured rate from the baseline plan to get tasks.
    rank_optimizations.py ITEMS.json [--root DIR] [--baseline-tasks-per-gpu-hour X] [--json]     |     rank_optimizations.py --template"""
from __future__ import annotations
import argparse
import json
import pathlib
import sys

FIELDS = ("measured_bottleneck", "intervention", "sm120_capability", "mechanism", "numerical_risk", "memory_impact", "implementation", "measurement_method",
          "promotion_criteria", "axis", "expected_speedup", "p_promote", "validation_gpu_hours")
MEASURED_SOURCES = ("nsys", "ncu", "wallclock", "counters", "baseline")
NOT_EVIDENCE = ("static", "sass", "register_count", "registers", "novelty", "literature", "intuition")
AXES = ("precision", "compiler", "kernel", "scheduling", "memory", "toolchain")
BUNDLE_CATEGORIES = ("precision", "compiler", "kernel")


def template() -> dict:
    return {"id": "", "measured_bottleneck": {"source": None, "evidence_path": None, "metric": None, "share_of_step_time": None},
            "intervention": "", "sm120_capability": "", "mechanism": "", "numerical_risk": "", "memory_impact": "", "implementation": "", "measurement_method": "",
            "promotion_criteria": "", "axis": None, "changes": [], "expected_speedup": None, "p_promote": None, "validation_gpu_hours": None}


def problems(item: dict, root: pathlib.Path | None = None) -> list[str]:
    out = []
    for f in FIELDS:
        v = item.get(f)
        if v is None or v == "" or v == {}:
            out.append(f"missing field: {f}")
    mb = item.get("measured_bottleneck") or {}
    if isinstance(mb, dict) and mb:
        src = str(mb.get("source") or "").lower()
        if src in NOT_EVIDENCE:
            out.append(f"bottleneck source {src!r} is not a measurement (no ranking by static register count, SASS or novelty)")
        elif src not in MEASURED_SOURCES:
            out.append(f"bottleneck source must be one of {MEASURED_SOURCES}, got {mb.get('source')!r}")
        sh = mb.get("share_of_step_time")
        if not isinstance(sh, (int, float)) or isinstance(sh, bool) or not 0 < sh <= 1:
            out.append("share_of_step_time must be a measured number in (0, 1]")
        if not mb.get("evidence_path"):
            out.append("measured_bottleneck.evidence_path names no result")
        elif root is not None and not (root / mb["evidence_path"]).exists():
            out.append(f"evidence_path {mb['evidence_path']} does not exist")
        if not mb.get("metric"):
            out.append("measured_bottleneck.metric is missing")
    axis = item.get("axis")
    if axis is not None and axis not in AXES:
        out.append(f"axis must be one of {AXES}")
    cats = {c for c in item.get("changes", []) if c in BUNDLE_CATEGORIES}
    if len(cats) > 1:
        out.append(f"bundles {sorted(cats)}: one axis per candidate (split it into separate candidates)")
    if axis in BUNDLE_CATEGORIES and cats and cats != {axis}:
        out.append(f"declared axis {axis!r} but changes include {sorted(cats)}")
    s, p, h = item.get("expected_speedup"), item.get("p_promote"), item.get("validation_gpu_hours")
    if not isinstance(s, (int, float)) or isinstance(s, bool) or s < 1:
        out.append("expected_speedup must be a number >= 1")
    if not isinstance(p, (int, float)) or isinstance(p, bool) or not 0 <= p <= 1:
        out.append("p_promote must be a probability in [0, 1]")
    if not isinstance(h, (int, float)) or isinstance(h, bool) or h <= 0:
        out.append("validation_gpu_hours must be positive")
    return out


def score(item: dict, baseline_tasks_per_gpu_hour: float = 1.0) -> dict:
    f = item["measured_bottleneck"]["share_of_step_time"]
    s, p, h = item["expected_speedup"], item["p_promote"], item["validation_gpu_hours"]
    gain = 1.0 / ((1.0 - f) + f / s) - 1.0
    expected = gain * p
    return {"throughput_gain": gain, "expected_validated_gain": expected, "score": baseline_tasks_per_gpu_hour * expected / h}


def rank(items: list[dict], root: pathlib.Path | None = None, baseline_tasks_per_gpu_hour: float = 1.0) -> dict:
    ranked, refused = [], []
    for i, it in enumerate(items):
        name = it.get("id") or f"item-{i}"
        pr = problems(it, root)
        if pr:
            refused.append({"id": name, "reasons": pr})
        else:
            ranked.append({"id": name, "intervention": it["intervention"], "axis": it["axis"], **score(it, baseline_tasks_per_gpu_hour)})
    ranked.sort(key=lambda r: (-r["score"], r["id"]))
    for n, r in enumerate(ranked, 1):
        r["rank"] = n
    return {"unit": "expected validated extra tasks per GPU-hour of validation" if baseline_tasks_per_gpu_hour != 1.0 else "relative (baseline rate 1.0)",
            "ranked": ranked, "refused": refused}


def to_markdown(res: dict) -> str:
    o = [f"Unit: {res['unit']}", "", "| Rank | Id | Axis | Throughput gain | Score |", "|---|---|---|---|---|"]
    o += [f"| {r['rank']} | {r['id']} | {r['axis']} | {r['throughput_gain']:.2%} | {r['score']:.4g} |" for r in res["ranked"]]
    if res["refused"]:
        o += ["", "Refused (not ranked):"] + [f"* {r['id']}: " + "; ".join(r["reasons"]) for r in res["refused"]]
    return "\n".join(o)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("items", nargs="?")
    ap.add_argument("--root", default=None)
    ap.add_argument("--baseline-tasks-per-gpu-hour", type=float, default=1.0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--template", action="store_true")
    a = ap.parse_args(argv)
    if a.template:
        print(json.dumps(template(), indent=1))
        return 0
    if not a.items:
        ap.error("ITEMS.json required")
    items = json.loads(pathlib.Path(a.items).read_text())
    res = rank(items if isinstance(items, list) else items["items"], pathlib.Path(a.root) if a.root else None, a.baseline_tasks_per_gpu_hour)
    print(json.dumps(res, indent=1) if a.json else to_markdown(res))
    return 0 if not res["refused"] else 1


if __name__ == "__main__":
    sys.exit(main())

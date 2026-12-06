#!/usr/bin/env python3
"""Campaign H evidence rules that must hold without anyone remembering them (CPU only; reads files, starts nothing):
  h_evidence.py h01-verdict --root RUNROOT --out FILE
      The H-01 instrumentation verdict (sched_events.control_verdict of the host-side arm and of the expert-counter arm against the off arm) written to FILE. Always exits 0 after writing:
      a failed verdict is a result, not a reason to stop the window. `instrumented_throughput_qualified` is true only when the host-side arm passed every check (tokens, proposal content,
      window widths, the 0.97 throughput floor) and both on arms wrote their events files without drops. Anything else, or an unreadable arm, is false.
  h_evidence.py classify --verdict FILE --root RUNROOT --plan H-04 --cell ID:KIND[:CTL] ... --out FILE
      The evidence label of every instrumented cell of a later plan. KIND is `off` (no instrumentation: independent of H-01), `host` (scheduler events on), `node` (node-level enumeration trace: diagnostic_only by declaration), `expert` (perturbing counters:
      never a throughput claim), `ctl` (host-side events, no profiler: the unprofiled control of a trace) or `trace` (profiled; CTL names its control). Rule: an instrumented cell is
      `qualified` only if H-01's verdict file exists and says instrumented_throughput_qualified; a missing, unreadable or failing verdict makes every instrumented cell `diagnostic_only`
      (fail closed). A trace is also `diagnostic_only` unless profiling_plan.evidence_label says `quantitative` (matched control, rate ratio >= 0.80, clean shutdown). Exit 0 after writing.
  h_evidence.py h08-compare --verdict FILE --root RUNROOT --arm NAME:L6CELL:L1CELL,L2CELL,L4CELL ... --out FILE
      The H-08 comparison with the lower-concurrency results of the same arm (the unprofiled host-side controls of H-04/H-05, the same instrumentation as H-08's). Per level the median
      aggregate decode tok/s inside the burst saturation windows, from throughput_accounting (committed tokens over the server decode intervals; recomputed from each cell's requests.json and server.stdout, never from an uncorrected v1 report); R = aggregate(6) / aggregate(4). Criterion, fixed before any result exists:
        plateau_confirmed            0.90 <= R <= 1.10 and 0.90 <= aggregate(4)/aggregate(2) <= 1.10 (a plateau was there to confirm)
        plateau_contradicted_scaling R >= 1.25 (six sessions still scale)
        plateau_contradicted_decline R < 0.90 (six sessions are slower than four)
        inconclusive                 1.10 < R < 1.25, or aggregate(4)/aggregate(2) outside 0.90..1.10 (no plateau at 4 to confirm), or any burst set without >= 2 bursts with overlap >= 0.80.
      The label is `qualified` only with a passing H-01 verdict, otherwise `diagnostic_only`. Exit 0 after writing."""
from __future__ import annotations
import argparse
import json
import pathlib
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import profiling_plan as pp  # noqa: E402
import sched_events as se  # noqa: E402
import throughput_accounting as ta  # noqa: E402

QUALIFIED, DIAGNOSTIC = "qualified", "diagnostic_only"
PLATEAU_BAND = (0.90, 1.10)
SCALING_MIN = 1.25
MIN_BURSTS, OVERLAP_MIN = 2, 0.80


def _write(out: str, doc: dict) -> None:
    p = pathlib.Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, indent=1, sort_keys=True, default=list) + "\n")


def _arm_verdict(off: pathlib.Path, on: pathlib.Path, perturbing: bool) -> dict:
    try:
        v = se.control_verdict(off, on, perturbing=perturbing)
    except Exception as e:  # noqa: BLE001 - an unreadable arm is a failed verdict, not a crash
        return {"pass": False, "error": f"{type(e).__name__}: {e}"}
    ev = on / "sched.jsonl"
    if ev.exists():
        try:
            problems = se.check(se.load(ev))
        except Exception as e:  # noqa: BLE001
            problems = [f"{type(e).__name__}: {e}"]
        v["events_problems"] = problems
        v["pass"] = bool(v["pass"]) and not problems
    else:
        v["events_problems"] = ["no sched.jsonl in the arm's directory"]
        v["pass"] = False
    return v


def h01_verdict(root: pathlib.Path) -> dict:
    off, host, exp = (root / f"h01-{a}-mtp2-upgl" for a in ("off", "host", "expert"))
    doc = {"schema": "h01-verdict-v1", "host": _arm_verdict(off, host, False), "expert": _arm_verdict(off, exp, True)}
    why = []
    if not doc["host"]["pass"]:
        why.append("host-side arm failed: " + (doc["host"].get("error") or ", ".join(k for k, v in (doc["host"].get("checks") or {}).items() if not v) or "; ".join(doc["host"].get("events_problems") or [])))
    if not doc["expert"]["pass"]:
        why.append("expert-counter arm failed (token ids or events)")
    doc["instrumented_throughput_qualified"] = bool(doc["host"]["pass"]) and bool(doc["expert"]["pass"])
    doc["reasons"] = why
    doc["rule"] = ("a later cell's instrumented throughput is `qualified` only when this is true; the expert arm is never a throughput claim, but its failure means the counters "
                   "changed the output, so every instrumented figure of the window is held back")
    return doc


def _load_verdict(path: str) -> tuple[bool, str]:
    try:
        d = json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError) as e:
        return False, f"H-01 verdict unreadable ({type(e).__name__}): instrumented throughput is not qualified"
    if d.get("instrumented_throughput_qualified") is True:
        return True, "H-01 passed"
    return False, "H-01 failed: " + "; ".join(d.get("reasons") or ["no reason recorded"])


def classify(verdict_path: str, root: pathlib.Path, plan: str, cells: list[str]) -> dict:
    ok, why = _load_verdict(verdict_path)
    out: dict = {"plan": plan, "h01": {"qualified": ok, "reason": why}, "cells": {}}
    for spec in cells:
        p = spec.split(":")
        cid, kind, ctl = p[0], p[1], (p[2] if len(p) > 2 else None)
        d = root / cid
        rec: dict = {"kind": kind, "reasons": []}
        if not d.is_dir():
            rec.update(label=DIAGNOSTIC)
            rec["reasons"].append("cell directory is missing: no evidence")
        elif kind == "off":
            rec.update(label=QUALIFIED)
            rec["reasons"].append("no instrumentation variable: independent of H-01")
        elif kind == "expert":
            rec.update(label=DIAGNOSTIC)
            rec["reasons"].append("expert counters add a kernel to every graph: token ids and counters only, never a throughput claim")
        elif kind in ("host", "ctl"):
            rec.update(label=QUALIFIED if ok else DIAGNOSTIC)
            if not ok:
                rec["reasons"].append(why)
        elif kind == "node":
            ov = pp.overhead_verdict(se._rate(root / ctl) if ctl else None, se._rate(d))
            rec.update(label=DIAGNOSTIC, overhead=ov)
            rec["reasons"].append("node-level enumeration pass: diagnostic_only by declaration (profiling_plan RECIPE graph_trace); it says which kernels ran, never how fast. "
                                  f"Profiled/unprofiled ratio reported: {ov['ratio']}")
        elif kind == "trace":
            ev = pp.evidence_label(d, se._rate(root / ctl) if ctl else None, se._rate(d))
            rec.update(label=QUALIFIED if ev["label"] == pp.QUANTITATIVE else DIAGNOSTIC, profiling=ev)
            rec["reasons"] += list(ev["reasons"])
            if not ok:
                rec.update(label=DIAGNOSTIC)
                rec["reasons"].append(why)
        else:
            rec.update(label=DIAGNOSTIC)
            rec["reasons"].append(f"unknown kind {kind!r}")
        out["cells"][cid] = rec
    return out


def _summary(bursts: list[dict], level: int, source: str, note: str | None = None) -> dict:
    """bursts: dicts with `aggregate_tok_s`, `overlap`, `server_decode_tok_s_per_request` (canonical names)."""
    good = [b for b in bursts if b.get("aggregate_tok_s") is not None and (b.get("overlap") or 0) >= OVERLAP_MIN]
    agg = [b["aggregate_tok_s"] for b in good]
    per = [x for b in good for x in b.get("server_decode_tok_s_per_request") or []]
    out = {"level": level, "bursts": len(bursts), "valid_bursts": len(good), "aggregate_tok_s": statistics.median(agg) if agg else None,
           "per_request_tok_s": statistics.median(per) if per else None, "valid": len(good) >= MIN_BURSTS, "accounting_source": source}
    if note:
        out["note"] = note
    return out
def level_summary(report: dict, level: int, cell: pathlib.Path | None = None) -> dict:
    """Median aggregate decode tok/s of the level's valid bursts (overlap >= OVERLAP_MIN). The rate is the canonical accounting (throughput_accounting): recomputed from
    the cell's own requests.json and server.stdout when they exist; else taken from a report written by accounting version 2. A report of the uncorrected version
    (usage tokens over the interval from the first content event, about twice the server rate) is never a rate source: the level is invalid."""
    if cell is not None and (cell / "requests.json").exists():
        recs = json.loads((cell / "requests.json").read_text())
        so = cell / "server.stdout"
        rep = ta.cell_report([r for r in recs if r.get("level") == level], so.read_text() if so.exists() else None)
        return _summary(rep["bursts"], level, "canonical_recomputed_from_requests")
    bursts = [b for b in report.get("bursts") or [] if b.get("level") == level]
    if bursts and any(b.get("accounting_version", 1) < 2 for b in bursts):
        return dict(_summary([], level, "report_uncorrected_v1", "the report predates throughput_accounting v2 and no requests.json is present: its aggregate is not used"), bursts=len(bursts))
    return _summary([{"aggregate_tok_s": b.get("aggregate_tok_s_in_saturation_window"), "overlap": b.get("overlap"),
                      "server_decode_tok_s_per_request": b.get("server_decode_tok_s_per_request")} for b in bursts], level, "report_v2")
def decide(levels: dict[int, dict]) -> dict:
    need = [levels.get(k) for k in (2, 4, 6)]
    if any(x is None or not x["valid"] or not x["aggregate_tok_s"] for x in need):
        return {"verdict": "inconclusive", "reason": f"levels 2, 4 and 6 each need >= {MIN_BURSTS} bursts with overlap >= {OVERLAP_MIN} and a positive aggregate"}
    a2, a4, a6 = (x["aggregate_tok_s"] for x in need)
    r64, r42 = a6 / a4, a4 / a2
    lo, hi = PLATEAU_BAND
    res = {"ratio_6_over_4": r64, "ratio_4_over_2": r42, "ratio_6_over_2": a6 / a2, "ratio_6_over_1": (a6 / levels[1]["aggregate_tok_s"]) if levels.get(1) and levels[1]["aggregate_tok_s"] else None}
    if r64 >= SCALING_MIN:
        res.update(verdict="plateau_contradicted_scaling", reason=f"R = {r64:.3f} >= {SCALING_MIN}")
    elif r64 < lo:
        res.update(verdict="plateau_contradicted_decline", reason=f"R = {r64:.3f} < {lo}")
    elif not lo <= r42 <= hi:
        res.update(verdict="inconclusive", reason=f"aggregate(4)/aggregate(2) = {r42:.3f} is outside {lo}..{hi}: there is no plateau at 4 in this campaign's own data to confirm")
    elif r64 <= hi:
        res.update(verdict="plateau_confirmed", reason=f"R = {r64:.3f} and aggregate(4)/aggregate(2) = {r42:.3f}, both within {lo}..{hi}")
    else:
        res.update(verdict="inconclusive", reason=f"{hi} < R = {r64:.3f} < {SCALING_MIN}")
    return res


def h08_compare(verdict_path: str, root: pathlib.Path, arms: list[str]) -> dict:
    ok, why = _load_verdict(verdict_path)
    out: dict = {"criterion": {"plateau_band": PLATEAU_BAND, "scaling_min": SCALING_MIN, "min_bursts": MIN_BURSTS, "overlap_min": OVERLAP_MIN,
                               "reference": "the unprofiled host-side control cells of H-04/H-05 of the same arm (same instrumentation as H-08)"},
                 "h01": {"qualified": ok, "reason": why}, "arms": {}}
    for spec in arms:
        name, l6, refs = spec.split(":")
        levels: dict[int, dict] = {}
        notes = []
        for lv, cid in zip((1, 2, 4), refs.split(",")):
            try:
                levels[lv] = level_summary(json.loads((root / cid / "report.json").read_text()), lv, root / cid)
            except (OSError, ValueError) as e:
                notes.append(f"{cid}: report.json unreadable ({type(e).__name__})")
        try:
            levels[6] = level_summary(json.loads((root / l6 / "report.json").read_text()), 6, root / l6)
        except (OSError, ValueError) as e:
            notes.append(f"{l6}: report.json unreadable ({type(e).__name__})")
        d = decide(levels)
        d.update(levels={str(k): v for k, v in sorted(levels.items())}, notes=notes, label=QUALIFIED if ok and d["verdict"] != "inconclusive" else DIAGNOSTIC)
        out["arms"][name] = d
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("h01-verdict")
    v.add_argument("--root", required=True)
    v.add_argument("--out", required=True)
    c = sub.add_parser("classify")
    c.add_argument("--verdict", required=True)
    c.add_argument("--root", required=True)
    c.add_argument("--plan", required=True)
    c.add_argument("--cell", action="append", required=True)
    c.add_argument("--out", required=True)
    h = sub.add_parser("h08-compare")
    h.add_argument("--verdict", required=True)
    h.add_argument("--root", required=True)
    h.add_argument("--arm", action="append", required=True)
    h.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    if a.cmd == "h01-verdict":
        doc = h01_verdict(root)
    elif a.cmd == "classify":
        doc = classify(a.verdict, root, a.plan, a.cell)
    else:
        doc = h08_compare(a.verdict, root, a.arm)
    _write(a.out, doc)
    print(json.dumps(doc, indent=1, sort_keys=True, default=list))
    return 0


if __name__ == "__main__":
    sys.exit(main())

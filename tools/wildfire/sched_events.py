#!/usr/bin/env python3
"""Parsers and analysis for the engine's scheduler events (patch 0015, BASALT_QWEN4_SCHED_EVENTS) and expert records (patch 0017). CPU only.
  sched_events.py summarize EVENTS.jsonl [--json OUT]                       per-iteration table, graph keys, sync reasons, scheduled vs serviced
  sched_events.py gridlock EVENTS.jsonl --out FILE.jsonl                    the gridlock_trace.py event log (one record per scheduler iteration)
  sched_events.py control --off DIR --on DIR [--json OUT]                   instrumentation off vs on: tokens, execution behaviour, throughput
  sched_events.py experts EVENTS.jsonl [--kernel-ns N] [--json OUT]         the TENSORFIRE quantities from the `expert` records
The record format is the one the engine's tests pin (tests/models/qwen4exp/sched_events_test.cpp, golden lines copied into
tests/wildfire/test_sched_events.py): {"ev":"begin"|"iter"|"kpath"|"expert"|"end", ...}. An `iter` record is one target invocation (a window);
`iter` is the scheduler round it ran in and `window` its index in the round, so one round with two groups is two records with the same `iter`.
Clock: t_ns / t_end_ns are CLOCK_MONOTONIC nanoseconds, the clock Nsight Systems reports, so records join a trace without conversion.
"""
from __future__ import annotations
import argparse
import json
import pathlib
import statistics
import sys

CATEGORIES = ("iter", "rows", "graph", "state", "prefill", "sync", "kpath", "expert")
SYNC_REASONS = ("window_result", "accept_readback", "doorbell", "state_commit", "graph_capture", "prefill_barrier", "other")
# fields an `iter` record carries per category (a field of an unselected category is absent)
FIELDS = {"iter": ("t_ns", "t_end_ns", "active", "active_count"), "rows": ("scheduled", "serviced", "rows", "packed_rows", "target_calls"),
          "graph": ("graph", "graph_key", "graph_mode"), "state": ("state_snapshot", "state_commit", "state_restore"), "prefill": ("prefill_tokens",),
          "sync": ("sync",)}
BASE = ("ev", "iter", "window", "path")


def load(path) -> list[dict]:
    """Every JSON line; a line that does not parse is an error (a torn last line means the engine died mid-write: reported, not skipped)."""
    out = []
    for n, line in enumerate(pathlib.Path(path).read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError as e:
            raise ValueError(f"{path}:{n}: not JSON ({e})") from e
    return out


def categories_of(records: list[dict]) -> list[str]:
    b = next((r for r in records if r.get("ev") == "begin"), None)
    if b is None:
        return []
    return [c for i, c in enumerate(CATEGORIES) if b.get("mask", 0) & (1 << i)]


def check(records: list[dict]) -> list[str]:
    """Structural problems: missing begin/end, fields of a category that is not selected, a serviced/rows disagreement, a window of 0 rows."""
    errs = []
    if not records or records[0].get("ev") != "begin":
        errs.append("no begin record first")
    if not records or records[-1].get("ev") != "end":
        errs.append("no end record last (the engine did not shut down cleanly: the ring may hold unwritten records)")
    cats = categories_of(records)
    for i, r in enumerate(records):
        if r.get("ev") != "iter":
            continue
        for c, fs in FIELDS.items():
            for f in fs:
                if (f in r) != (c in cats):
                    errs.append(f"record {i}: field {f} {'present' if f in r else 'absent'} but category {c} is {'on' if c in cats else 'off'}")
        if "serviced" in r and "rows" in r:
            if sorted(str(s) for s in r["serviced"]) != sorted(r["rows"]):
                errs.append(f"record {i}: serviced {r['serviced']} does not match rows keys {sorted(r['rows'])}")
            if sum(r["rows"].values()) != r.get("packed_rows"):
                errs.append(f"record {i}: packed_rows {r.get('packed_rows')} != sum of rows {sum(r['rows'].values())}")
        if "t_ns" in r and r["t_end_ns"] < r["t_ns"]:
            errs.append(f"record {i}: window ends before it starts")
    end = next((r for r in records if r.get("ev") == "end"), None)
    if end and end.get("dropped", 0):
        errs.append(f"{end['dropped']} records were dropped (the ring was full): the log is incomplete")
    return errs


def iterations(records: list[dict]) -> list[dict]:
    """One entry per scheduler round: its windows (target invocations) folded together."""
    by: dict[int, list[dict]] = {}
    for r in records:
        if r.get("ev") == "iter":
            by.setdefault(r["iter"], []).append(r)
    out = []
    for it in sorted(by):
        ws = sorted(by[it], key=lambda r: r["window"])
        e: dict = {"iter": it, "windows": len(ws), "path": sorted({w["path"] for w in ws})}
        if "t_ns" in ws[0]:
            e.update(t_ns=ws[0]["t_ns"], t_end_ns=max(w["t_end_ns"] for w in ws), active=ws[0]["active"], active_count=ws[0]["active_count"])
        if "rows" in ws[0]:
            rows: dict[str, int] = {}
            for w in ws:
                for k, v in w["rows"].items():
                    rows[k] = rows.get(k, 0) + v
            e.update(scheduled=ws[0]["scheduled"], serviced=sorted({int(s) for w in ws for s in w["serviced"]}), rows=rows,
                     packed_rows=sum(w["packed_rows"] for w in ws), target_calls=sum(w["target_calls"] for w in ws),
                     rows_per_window=[w["packed_rows"] for w in ws])
        if "graph_key" in ws[0]:
            e.update(graph=all(w["graph"] for w in ws), graph_keys=[w["graph_key"] for w in ws], graph_modes=[w["graph_mode"] for w in ws])
        if "state_commit" in ws[0]:
            e.update(state_snapshot=sum(w["state_snapshot"] for w in ws), state_commit=sum(w["state_commit"] for w in ws), state_restore=sum(w["state_restore"] for w in ws))
        if "prefill_tokens" in ws[0]:
            e["prefill_tokens"] = sum(w["prefill_tokens"] for w in ws)
        if "sync" in ws[0]:
            e["sync"] = [s for w in ws for s in w["sync"]]
        out.append(e)
    return out


def to_gridlock(records: list[dict]) -> list[dict]:
    """gridlock_trace.py's event log: {"iter","t_ns","t_end_ns","active","serviced","rows","prefill_tokens","target_calls","graph"} per round.
    Needs the iter and rows categories; the expert fields come from the `expert` records when present."""
    cats = categories_of(records)
    if "iter" not in cats or "rows" not in cats:
        raise ValueError("the gridlock event log needs the iter and rows categories")
    experts: dict[int, list[dict]] = {}
    for r in records:
        if r.get("ev") == "expert":
            experts.setdefault(r["iter"], []).append(r)
    out = []
    for e in iterations(records):
        g = {"iter": e["iter"], "t_ns": e["t_ns"], "t_end_ns": e["t_end_ns"], "active": e["active"], "serviced": e["serviced"], "rows": e["rows"],
             "prefill_tokens": e.get("prefill_tokens", 0), "target_calls": e["target_calls"], "graph": e.get("graph", False)}
        ex = experts.get(e["iter"])
        if ex:
            g["expert_union"] = statistics.fmean(x["unique_mean"] for x in ex)
            g["routing_occupancy"] = statistics.fmean(x["occupancy_mean"] for x in ex)
        out.append(g)
    return out


def summarize(records: list[dict]) -> dict:
    its = iterations(records)
    cats = categories_of(records)
    s: dict = {"categories": cats, "records": len(records), "iterations": len(its), "problems": check(records)}
    ws = [r for r in records if r.get("ev") == "iter"]
    s["windows"] = len(ws)
    if "rows" in cats:
        s["active_count"] = _dist([e["active_count"] for e in its]) if "iter" in cats else None
        s["serviced_count"] = _dist([len(e["serviced"]) for e in its])
        s["scheduled_count"] = _dist([len(e["scheduled"]) for e in its])
        s["scheduled_lt_active"] = sum(1 for e in its if "active_count" in e and len(e["scheduled"]) < e["active_count"])
        s["serviced_lt_scheduled"] = sum(1 for e in its if len(e["serviced"]) < len(e["scheduled"]))
        s["packed_rows"] = _dist([w["packed_rows"] for w in ws])
        s["windows_per_round"] = _dist([e["windows"] for e in its])
        s["target_calls_per_round"] = _dist([e["target_calls"] for e in its])
        # rows per sequence per window: verify width of each serviced sequence
        s["rows_per_sequence"] = _dist([v for w in ws for v in w["rows"].values()])
    if "graph" in cats:
        keys: dict[int, dict] = {}
        for w in ws:
            k = keys.setdefault(w["graph_key"], {"replay": 0, "capture": 0, "eager": 0, "none": 0})
            k[w["graph_mode"]] += 1
        s["graph_keys"] = {str(k): v for k, v in sorted(keys.items())}
        s["graph_fraction"] = sum(1 for w in ws if w["graph"]) / len(ws) if ws else None
        s["capture_windows"] = sum(1 for w in ws if w["graph_mode"] == "capture")
        s["path_by_rows"] = _path_by_rows(ws) if "rows" in cats else None
    if "state" in cats:
        s["state"] = {k: sum(w[k] for w in ws) for k in ("state_snapshot", "state_commit", "state_restore")}
    if "prefill" in cats:
        s["prefill_tokens"] = sum(w["prefill_tokens"] for w in ws)
        s["windows_with_prefill"] = sum(1 for w in ws if w["prefill_tokens"])
    if "sync" in cats:
        by: dict[str, dict] = {}
        for w in ws:
            for y in w["sync"]:
                d = by.setdefault(y["reason"], {"count": 0, "ns": 0, "sites": {}})
                d["count"] += 1
                d["ns"] += y["ns"]
                d["sites"][y["site"]] = d["sites"].get(y["site"], 0) + y["ns"]
        s["sync_by_reason"] = by
        s["sync_pre_window"] = sum(1 for w in ws for y in w["sync"] if y.get("pre"))
        wall = sum(w["t_end_ns"] - w["t_ns"] for w in ws) if "iter" in cats else None
        inside = sum(y["ns"] for w in ws for y in w["sync"] if not y.get("pre"))
        s["sync_inside_window_share"] = inside / wall if wall else None
    kp = [r for r in records if r.get("ev") == "kpath"]
    s["kpath"] = kp
    return s


def _dist(v: list) -> dict | None:
    if not v:
        return None
    v = sorted(v)
    return {"n": len(v), "min": v[0], "median": statistics.median(v), "mean": round(statistics.fmean(v), 4), "max": v[-1]}


def _path_by_rows(ws: list[dict]) -> dict:
    """(path, packed rows, number of serviced sequences) -> windows and the graph keys seen: what the 1 to 2 session transition changes."""
    out: dict[str, dict] = {}
    for w in ws:
        k = f"{w['path']}:rows={w['packed_rows']}:segs={len(w['serviced'])}"
        d = out.setdefault(k, {"windows": 0, "graph_keys": set()})
        d["windows"] += 1
        d["graph_keys"].add(w["graph_key"])
    return {k: {"windows": v["windows"], "graph_keys": sorted(v["graph_keys"])} for k, v in sorted(out.items())}


# ---- instrumentation off versus on ------------------------------------------------------------------------------------------------------
def token_outputs(d: pathlib.Path) -> dict:
    p = d / "outputs.json"
    return json.loads(p.read_text()) if p.exists() else {}


def proposal_content(d: pathlib.Path) -> list[tuple]:
    """The proposal log without its `window` counter (the counter is per process; the content is what must match)."""
    p = d / "proposals.jsonl"
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            out.append((r["session"], r["pos"], r["T"], r["source"], tuple(r["proposals"]), tuple(r["target_rows"]), r["accepted"], tuple(r["committed"])))
    return out


def width_hist(d: pathlib.Path) -> dict:
    from spec_counters import parse_draft_log  # noqa: PLC0415 (sibling module)
    p = next(iter(sorted(d.glob("*.draft.log"))), None)
    return parse_draft_log(p.read_text())["width_hist"] if p else {}


def control_verdict(off: pathlib.Path, on: pathlib.Path, perturbing: bool = False, min_ratio: float = 0.97) -> dict:
    """The verification that instrumentation did not materially change tokens or execution. Equal token ids and equal proposal content are required
    of a host-side `on` arm; a `perturbing` arm (the expert counters add kernels) is compared on token ids only. The throughput ratio (on / off aggregate
    server decode tok/s from report.json or the done lines) must be at least `min_ratio` for a host-side arm; a perturbing arm reports the ratio and claims nothing."""
    res: dict = {"perturbing": perturbing, "checks": {}}
    a, b = token_outputs(off), token_outputs(on)
    res["checks"]["tokens_equal"] = bool(a) and a == b
    res["checks"]["same_requests"] = sorted(a) == sorted(b)
    if not perturbing:
        res["checks"]["proposal_content_equal"] = proposal_content(off) == proposal_content(on) and bool(proposal_content(off) or not (off / "proposals.jsonl").exists())
        ha, hb = width_hist(off), width_hist(on)
        res["checks"]["window_width_hist_equal"] = ha == hb
    ra, rb = _rate(off), _rate(on)
    res["decode_tok_s"] = {"off": ra, "on": rb}
    res["ratio"] = rb / ra if ra and rb else None
    if not perturbing:
        res["checks"]["throughput_within_limit"] = res["ratio"] is not None and res["ratio"] >= min_ratio
    res["min_ratio"] = min_ratio
    res["pass"] = all(res["checks"].values())
    res["label"] = "host_side_on_arm" if not perturbing else "perturbing_arm: token ids only, no throughput claim"
    return res


def _rate(d: pathlib.Path) -> float | None:
    from spec_counters import parse_done_lines  # noqa: PLC0415
    f = d / "server.stdout"
    if not f.exists():
        return None
    done = parse_done_lines(f.read_text())
    toks = [x for x in done if x.get("decode_tok_s")]
    if toks:
        return statistics.fmean(x["decode_tok_s"] for x in toks)
    return None


# ---- TENSORFIRE quantities from the expert records --------------------------------------------------------------------------------------
def expert_quantities(records: list[dict], kernel_ns: int | None = None) -> dict:
    ex = [r for r in records if r.get("ev") == "expert"]
    if not ex:
        return {"windows": 0, "note": "no expert records (category `expert` was not on)"}
    out: dict = {"windows": len(ex), "by_shape": {}}
    for r in ex:
        k = f"{r['path']}:rows={r['rows']}:segs={r['segs']}"
        d = out["by_shape"].setdefault(k, {"windows": 0, "unique_mean": [], "occupancy_mean": [], "overlap_mean": [], "shared_mean": [], "tokens_per_expert": [0] * 5,
                                           "pad_entries": [], "bytes_unique": 0, "bytes_per_entry": 0, "dm": set()})
        d["windows"] += 1
        d["unique_mean"].append(r["unique_mean"])
        d["occupancy_mean"].append(r["occupancy_mean"])
        if r["overlap_mean"] is not None:
            d["overlap_mean"].append(r["overlap_mean"])
            d["shared_mean"].append(r["shared_mean"])
        for i, v in enumerate(r["tokens_per_expert"]):
            d["tokens_per_expert"][i] += v
        if r["pad_entries"] is not None:
            d["pad_entries"].append(r["pad_entries"])
        d["bytes_unique"] += r["weight_bytes_unique"]
        d["bytes_per_entry"] += r["weight_bytes_per_entry"]
        d["dm"].add(r["dm"])
    for d in out["by_shape"].values():
        for k in ("unique_mean", "occupancy_mean", "overlap_mean", "shared_mean", "pad_entries"):
            d[k] = round(statistics.fmean(d[k]), 4) if d[k] else None
        d["dm"] = sorted(d["dm"])
        d["bytes_unique_per_window"] = d["bytes_unique"] // d["windows"]
        d["bytes_per_entry_per_window"] = d["bytes_per_entry"] // d["windows"]
        d["repeat_bytes_avoided_per_window"] = d["bytes_per_entry_per_window"] - d["bytes_unique_per_window"]
        if kernel_ns:   # the expert kernels' time per window from a trace: effective bandwidth, GB/s = bytes / ns
            d["effective_gbps_if_each_unique_expert_read_once"] = round(d["bytes_unique_per_window"] / kernel_ns, 3)
    out["effective_bandwidth_note"] = ("bytes read are derived (unique experts x blob); time is not measured by the counters. Pass --kernel-ns (the expert kernels' union "
                                       "time per window from the Nsight trace) to get bytes / time. Residency (the experts are in VRAM) is a different question from reuse "
                                       "(an expert's weights read once for several rows): the counters give reuse (entries vs unique), the engine log gives residency.")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("summarize")
    s.add_argument("events")
    s.add_argument("--json")
    g = sub.add_parser("gridlock")
    g.add_argument("events")
    g.add_argument("--out", required=True)
    c = sub.add_parser("control")
    c.add_argument("--off", required=True)
    c.add_argument("--on", required=True)
    c.add_argument("--perturbing", action="store_true")
    c.add_argument("--json")
    e = sub.add_parser("experts")
    e.add_argument("events")
    e.add_argument("--kernel-ns", type=int)
    e.add_argument("--json")
    a = ap.parse_args(argv)
    if a.cmd == "summarize":
        res = summarize(load(a.events))
    elif a.cmd == "gridlock":
        pathlib.Path(a.out).write_text("".join(json.dumps(x) + "\n" for x in to_gridlock(load(a.events))))
        return 0
    elif a.cmd == "control":
        res = control_verdict(pathlib.Path(a.off), pathlib.Path(a.on), a.perturbing)
    else:
        res = expert_quantities(load(a.events), a.kernel_ns)
    text = json.dumps(res, indent=1, sort_keys=True, default=list)
    if getattr(a, "json", None):
        pathlib.Path(a.json).write_text(text + "\n")
    print(text)
    return 0 if res.get("pass", True) and not res.get("problems") else 1


if __name__ == "__main__":
    sys.exit(main())

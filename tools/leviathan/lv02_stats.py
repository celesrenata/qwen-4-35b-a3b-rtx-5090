#!/usr/bin/env python3
"""LEVIATHAN LV-02: summarise the verification-window records the engine writes with BASALT_QWEN4_LV02_STATS=<file> (one JSON line a window).
  lv02_stats.py summarize FILE... [--experts 256] [--json OUT]       tables by concurrency and by (concurrency, window rows)
  lv02_stats.py check FILE... [--min-windows N] [--min-engine-frac F] [--min-conc C ...]   consistency checks; exit 1 when one fails (job verdicts)
  lv02_stats.py equal PROBE.json PROBE.json... [--mode dflash8]       greedy response hashes of spec_probe2 runs must be equal per kind
  lv02_stats.py overhead --off PROBE.json --on PROBE.json [--mode dflash8]   aggregate tok/s, stats on against off, per cell
Record fields: seq, t_ms, concurrency, group, groups, T (rows run), rows_planned, trimmed, window_ms, round_ms, draft_ms, gap_ms, slots, slot/slot_rows/
accepted/committed/pos/reading per slot, and when the engine counted: graph_ms, layers, k, erows (rows the engine ran), unique_sum, entries_sum (both summed over layers),
max, idle_block_rows, blob, bytes_unique, bytes_entries, hist (groups with 1, 2, 3-4, 5-8, 9+ entries, summed over layers), unique (per layer).
Weight bytes: unique experts x one expert's blob bytes (each read once per group by the grouped kernels) against entries x blob (a read per entry).
Idle block rows: layers x rows x k grid rows minus the unique experts' (the grouped kernels' grid is one row per entry; a row past the plan's groups exits).
Model union: DraftCost's U(R) = E (1 - (1 - k / E)^R) per layer, independent uniform routing."""
from __future__ import annotations
import argparse
import json
import math
import pathlib
import statistics
import sys
from collections import defaultdict

HIST_BINS = ("1", "2", "3-4", "5-8", "9+")


def load(paths) -> list[dict]:
    """Every record of every file; a line that does not parse is an error (a torn last line means the engine died mid-write)."""
    out = []
    for p in paths:
        for n, line in enumerate(pathlib.Path(p).read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError(f"{p}:{n}: not JSON ({e})") from e
    return out


def model_union(rows: float, k: int, experts: int) -> float:
    """Expected distinct experts per layer for `rows` rows of top-k picks, independent and uniform."""
    return experts * (1.0 - (1.0 - k / experts) ** rows)


def _mean(xs):
    return sum(xs) / len(xs) if xs else None


def _r(x, n=3):
    return None if x is None else round(x, n)


def aggregate(recs: list[dict], experts: int) -> dict:
    """One row of the tables for a set of window records."""
    eng = [r for r in recs if r.get("layers", 0) > 0]
    out = {"windows": len(recs), "engine_windows": len(eng)}
    out["rows_T"] = _r(_mean([r["T"] for r in recs]), 2)
    out["slots"] = _r(_mean([r["slots"] for r in recs]), 2)
    rp = sum(r.get("rows_planned", 0) for r in recs)
    out["trimmed_share"] = _r(sum(r.get("trimmed", 0) for r in recs) / rp, 4) if rp else None
    out["split_share"] = _r(sum(1 for r in recs if r.get("groups", 1) > 1) / len(recs), 4)
    committed = [sum(r["committed"]) for r in recs]
    accepted = [sum(r["accepted"]) for r in recs]
    out["committed_per_window"] = _r(_mean(committed), 3)
    out["accepted_per_window"] = _r(_mean(accepted), 3)
    win = [r["window_ms"] for r in recs]
    gap = [r.get("gap_ms", 0.0) for r in recs]
    out["window_ms"] = _r(_mean(win), 3)
    out["graph_ms"] = _r(_mean([r["graph_ms"] for r in eng]), 3) if eng else None
    out["gap_ms"] = _r(_mean(gap), 3)
    out["gap_share"] = _r(sum(gap) / (sum(gap) + sum(win)), 4) if sum(gap) + sum(win) > 0 else None
    out["draft_ms"] = _r(_mean([r.get("draft_ms", 0.0) for r in recs]), 3)
    out["committed_per_window_ms"] = _r(sum(committed) / sum(win), 4) if sum(win) > 0 else None
    if eng:
        uniq = sum(r["unique_sum"] for r in eng)
        ent = sum(r["entries_sum"] for r in eng)
        out["rows_per_expert"] = _r(ent / uniq, 3) if uniq else None
        out["largest_group"] = max(r["max"] for r in eng)
        layers = sum(r["layers"] for r in eng)
        out["union_per_layer"] = _r(uniq / layers, 2) if layers else None
        mod = [model_union(r["erows"], r["k"], experts) * r["layers"] for r in eng]
        out["model_union_per_layer"] = _r(sum(mod) / layers, 2) if layers else None
        out["union_vs_model"] = _r(uniq / sum(mod), 3) if sum(mod) > 0 else None
        grid = sum(r["layers"] * r["erows"] * r["k"] for r in eng)
        out["idle_block_share"] = _r(sum(r["idle_block_rows"] for r in eng) / grid, 4) if grid else None
        hs = [sum(r["hist"][b] for r in eng) for b in range(5)]
        hsum = sum(hs)
        out["hist_share"] = {HIST_BINS[b]: _r(hs[b] / hsum, 4) for b in range(5)} if hsum else None
        bu, be = sum(r["bytes_unique"] for r in eng), sum(r["bytes_entries"] for r in eng)
        out["bytes_unique_mb"] = _r(bu / len(eng) / 1e6, 2)
        out["bytes_per_entry_mb"] = _r(be / len(eng) / 1e6, 2)
        out["bytes_unique_over_entries"] = _r(bu / be, 4) if be else None
        ce = sum(sum(r["committed"]) for r in eng)
        out["unique_mb_per_committed_token"] = _r(bu / 1e6 / ce, 3) if ce else None
    return out


def summarize(recs: list[dict], experts: int = 256) -> dict:
    by_conc, by_conc_t = defaultdict(list), defaultdict(list)
    for r in recs:
        by_conc[r["concurrency"]].append(r)
        by_conc_t[(r["concurrency"], r["T"])].append(r)
    return {
        "windows": len(recs),
        "engine_windows": sum(1 for r in recs if r.get("layers", 0) > 0),
        "experts": experts,
        "dropped": max((r.get("dropped", 0) for r in recs), default=0),
        "all": aggregate(recs, experts),
        "by_concurrency": {str(c): aggregate(v, experts) for c, v in sorted(by_conc.items())},
        "by_concurrency_rows": {f"{c}x{t}": aggregate(v, experts) for (c, t), v in sorted(by_conc_t.items())},
    }


def _table(title: str, rows: dict, cols: list[tuple[str, str]]) -> str:
    lines = [title, "  " + "  ".join(["key".ljust(8)] + [h.rjust(9) for h, _ in cols])]
    for k, v in rows.items():
        cells = [str(k).ljust(8)]
        for _, f in cols:
            x = v.get(f)
            cells.append(("-" if x is None else (f"{x:.3f}" if isinstance(x, float) else str(x))).rjust(9))
        lines.append("  " + "  ".join(cells))
    return "\n".join(lines)


COLS = [("windows", "windows"), ("T", "rows_T"), ("rows/exp", "rows_per_expert"), ("union/L", "union_per_layer"), ("model/L", "model_union_per_layer"),
        ("meas/mod", "union_vs_model"), ("idle", "idle_block_share"), ("uniq/ent", "bytes_unique_over_entries"), ("trim", "trimmed_share"),
        ("commit/w", "committed_per_window"), ("win ms", "window_ms"), ("gap ms", "gap_ms"), ("gap sh", "gap_share"), ("tok/ms", "committed_per_window_ms")]


def render(s: dict) -> str:
    parts = [f"{s['windows']} windows, {s['engine_windows']} with engine counts, E={s['experts']}, ring drops {s['dropped']}",
             _table("overall", {"all": s["all"]}, COLS), _table("by concurrency", s["by_concurrency"], COLS),
             _table("by concurrency x rows", s["by_concurrency_rows"], COLS)]
    h = s["all"].get("hist_share")
    if h:
        parts.append("experts by entries per layer (share): " + "  ".join(f"{k}: {v}" for k, v in h.items()))
    return "\n".join(parts)


def check(recs: list[dict], min_windows: int, min_engine_frac: float, min_conc: list[int]) -> list[tuple[bool, str]]:
    """Pass/fail lines computed from the records: the count, the engine share and the counters' own invariants (entries per layer = rows x k, the
    histogram's groups = the unique experts, committed >= 1 per decoding slot, the concurrency levels reached)."""
    res: list[tuple[bool, str]] = []
    res.append((len(recs) >= min_windows, f"{len(recs)} windows (need {min_windows})"))
    eng = [r for r in recs if r.get("layers", 0) > 0]
    frac = len(eng) / len(recs) if recs else 0.0
    res.append((frac >= min_engine_frac, f"{len(eng)}/{len(recs)} windows carry engine counts ({frac:.3f}, need {min_engine_frac})"))
    bad_ent = [r["seq"] for r in eng if r["entries_sum"] != r["layers"] * r["erows"] * r["k"]]
    res.append((not bad_ent, f"entries per layer = rows x k in every engine window (violations: {len(bad_ent)} {bad_ent[:3]})"))
    bad_h = [r["seq"] for r in eng if sum(r["hist"]) != r["unique_sum"]]
    res.append((not bad_h, f"histogram groups = unique experts (violations: {len(bad_h)} {bad_h[:3]})"))
    bad_t = [r["seq"] for r in eng if r["erows"] != r["T"]]
    res.append((not bad_t, f"engine rows = scheduler rows (violations: {len(bad_t)} {bad_t[:3]})"))
    bad_u = [r["seq"] for r in eng if not (0 < r["unique_sum"] <= r["entries_sum"])]
    res.append((not bad_u, f"0 < unique <= entries (violations: {len(bad_u)} {bad_u[:3]})"))
    dec = [r for r in recs if r["slots"] > 0 and not any(r["reading"])]
    bad_c = [r["seq"] for r in dec if any(c < 1 for c in r["committed"])]
    res.append((bool(dec) and not bad_c, f"{len(dec)} decode windows, every slot commits >= 1 token (violations: {len(bad_c)} {bad_c[:3]})"))
    seen = {r["concurrency"] for r in recs}
    for c in min_conc:
        res.append((c in seen, f"concurrency {c} reached ({sum(1 for r in recs if r['concurrency'] == c)} windows)"))
    seqs = [r["seq"] for r in recs]
    res.append((seqs == sorted(seqs), "records in sequence order"))
    return res


def union_table(recs: list[dict], min_n: int = 5) -> list[tuple[int, float]]:
    """The measured distinct experts a layer by engine rows run (mean over windows with at least min_n of them): BASALT_QWEN4_LV02_ADAPT_UNION=<file> lines `rows union`, held non-decreasing in rows."""
    by = defaultdict(list)
    for r in recs:
        if r.get("layers", 0) > 0 and r.get("erows", 0) > 0:
            by[r["erows"]].append(r["unique_sum"] / r["layers"])
    out, top = [], 0.0
    for t, v in sorted(by.items()):
        if len(v) >= min_n:   # a union cannot shrink with more rows: thin wide cells are held at the running maximum
            top = max(top, sum(v) / len(v))
            out.append((t, round(top, 3)))
    return out
def whatif(recs: list[dict], experts: int = 256, max_skip: int = 8) -> dict:
    """LV-02A offline what-if on window records: a round is the run of records from group 0 up to the next group 0. For rounds the GroupPolicy cut into several
    groups, the groups read their unique experts apart (sum of the groups' bytes_unique); one group of the round's rows would read the model union of the round's
    rows scaled by the measured union/model ratio of the single-group windows at the same concurrency (an estimate: expert ids are not recorded, so
    which ready slots verify together cannot be replayed, only whether merging a split would cut weight bytes). Fairness bound: merged rounds skip no slot
    (every ready slot verifies every round), so the skip bound is 0 <= max_skip."""
    rounds, cur = [], []
    for r in recs:
        if r.get("group", 0) == 0 and cur:
            rounds.append(cur)
            cur = []
        cur.append(r)
    if cur:
        rounds.append(cur)
    ratio = defaultdict(lambda: [0.0, 0.0])
    for r in recs:
        if r.get("layers", 0) > 0 and r.get("groups", 1) == 1:
            ratio[r["concurrency"]][0] += r["unique_sum"]
            ratio[r["concurrency"]][1] += model_union(r["erows"], r["k"], experts) * r["layers"]
    split_bytes = merged_bytes = all_bytes = committed = 0.0
    n_split = n_eng = 0
    for rd in rounds:
        if not all(r.get("layers", 0) > 0 for r in rd):
            continue
        n_eng += 1
        b = sum(r["bytes_unique"] for r in rd)
        all_bytes += b
        committed += sum(sum(r["committed"]) for r in rd)
        if len(rd) > 1:
            n_split += 1
            u, m = ratio[rd[0]["concurrency"]]
            sc = u / m if m > 0 else 1.0
            est = model_union(sum(r["erows"] for r in rd), rd[0]["k"], experts) * rd[0]["layers"] * sc * rd[0]["blob"]
            split_bytes += b
            merged_bytes += min(b, est)   # a merge never reads more than the split does in this estimate
    saved = split_bytes - merged_bytes
    return {"rounds": n_eng, "split_rounds": n_split, "split_share": round(n_split / n_eng, 4) if n_eng else None,
            "bytes_all_mb": round(all_bytes / 1e6, 2), "bytes_split_rounds_mb": round(split_bytes / 1e6, 2),
            "bytes_if_merged_mb": round(merged_bytes / 1e6, 2), "bytes_saved_share": round(saved / all_bytes, 4) if all_bytes else None,
            "bytes_saved_per_committed_token_mb": round(saved / 1e6 / committed, 4) if committed else None, "max_skip": max_skip}
def arm_rates(recs: list[dict], conc: list[int] | None = None) -> dict:
    """Committed tokens per GPU ms by concurrency, from window records: sum(committed) / sum(window_ms + draft_ms) (a group's verification window and its drafter pass),
    and the mean over the concurrencies present (each weighs the same)."""
    by = defaultdict(lambda: [0.0, 0.0, 0])
    for r in recs:
        if conc and r["concurrency"] not in conc:
            continue
        c = by[r["concurrency"]]
        c[0] += sum(r["committed"])
        c[1] += r["window_ms"] + max(0.0, r.get("draft_ms", 0.0))
        c[2] += 1
    per = {str(k): round(v[0] / v[1], 5) for k, v in sorted(by.items()) if v[1] > 0}
    return {"per_concurrency": per, "mean": round(sum(per.values()) / len(per), 5) if per else None,
            "windows": sum(v[2] for v in by.values()), "committed": sum(v[0] for v in by.values())}
def arms_table(arms: dict[str, list[dict]], control: list[str], min_windows: int = 200, floor: float = 0.01, conc: list[int] | None = None) -> dict:
    """Fixed-vs-adaptive table. `control` names the repeats of the control arm: their spread is the noise (|a-b| / mean of the repeats' means, at least `floor`).
    An arm wins when its mean committed tokens per GPU ms beats the control mean by more than twice the noise and no concurrency cell is more than 2*noise
    below the control's cell (`conc`: only these concurrencies, e.g. the probe's 1 2 4 6 without the ramp's odd ones). The winner is the best such arm, or None. Arms with fewer than min_windows windows are reported invalid and cannot win."""
    rates = {k: arm_rates(v, conc) for k, v in arms.items()}
    cm = [rates[c]["mean"] for c in control if c in rates and rates[c]["mean"]]
    base = sum(cm) / len(cm) if cm else None
    noise = max(floor, (max(cm) - min(cm)) / base) if len(cm) >= 2 and base else floor
    cc = defaultdict(list)
    for c in control:
        for k, v in rates.get(c, {}).get("per_concurrency", {}).items():
            cc[k].append(v)
    out = {"control": control, "control_mean": round(base, 5) if base else None, "noise": round(noise, 4), "arms": {}, "winner": None}
    best = None
    for k, r in rates.items():
        valid = r["windows"] >= min_windows and r["mean"] is not None
        row = dict(r, valid=valid)
        if base and valid:
            row["vs_control_pct"] = round(100 * (r["mean"] / base - 1), 2)
            cells = {c: v / (sum(cc[c]) / len(cc[c])) - 1 for c, v in r["per_concurrency"].items() if cc.get(c)}
            row["worst_cell_pct"] = round(100 * min(cells.values()), 2) if cells else None
            row["beats_noise"] = k not in control and r["mean"] > base * (1 + 2 * noise) and (not cells or min(cells.values()) > -2 * noise)
            if row["beats_noise"] and (best is None or r["mean"] > rates[best]["mean"]):
                best = k
        out["arms"][k] = row
    out["winner"] = best
    return out
def _probe(path, mode):
    return json.loads(pathlib.Path(path).read_text())["modes"][mode]


def equal(paths: list[str], mode: str) -> list[tuple[bool, str]]:
    """spec_probe2 `equivalence`: one fixed prompt a kind at concurrency 1, greedy; the hashes must agree across the probes, and none may be an error."""
    probes = [_probe(p, mode) for p in paths]
    res = [(all(p["loaded"] for p in probes), f"{len(probes)} probes loaded")]
    kinds = sorted(set.intersection(*[set(p["equivalence"]) for p in probes])) if probes else []
    res.append((len(kinds) >= 1, f"kinds compared: {kinds}"))
    for k in kinds:
        shas = [p["equivalence"][k].get("sha") for p in probes]
        res.append((all(shas) and len(set(shas)) == 1, f"{k}: {[s[:12] if s else 'ERROR' for s in shas]}"))
    return res


def equal_conc(ctl: list[str], arm: list[str], mode: str, min_graded: float = 0.5) -> list[tuple[bool, str]]:
    """spec_probe2 --eq-conc: fixed prompts sent N at a time. A cell (kind, N, request i) is graded when every control probe gives one hash for it (control is
    deterministic there); every arm probe must then give that hash. Pass needs at least min_graded of the cells graded, so a control that is never
    deterministic cannot make the check pass by grading nothing."""
    cp, ap_ = [_probe(p, mode).get("equivalence_conc", {}) for p in ctl], [_probe(p, mode).get("equivalence_conc", {}) for p in arm]
    keys = sorted(set.intersection(*[set(x) for x in cp + ap_])) if cp and ap_ else []
    res = [(len(keys) >= 1, f"concurrent cells compared: {keys}")]
    total = graded = 0
    for k in keys:
        cs, as_ = [x[k] for x in cp], [x[k] for x in ap_]
        if any(not isinstance(v, list) for v in cs + as_):
            res.append((False, f"{k}: a request failed"))
            continue
        for i in range(len(cs[0])):
            total += 1
            ref = {v[i] for v in cs if i < len(v)}
            if len(ref) != 1:
                res.append((True, f"{k}[{i}]: control not deterministic, not graded"))
                continue
            graded += 1
            got = {v[i] for v in as_ if i < len(v)}
            res.append((got == ref, f"{k}[{i}]: control {next(iter(ref))[:12]} arm {sorted(h[:12] for h in got)}"))
    res.append((total > 0 and graded >= min_graded * total, f"graded {graded}/{total} concurrent cells"))
    return res
def overhead(off: str, on: str, mode: str) -> dict:
    a, b = _probe(off, mode), _probe(on, mode)
    ca = {(c["kind"], c["conc"]): c["aggregate_tok_s"] for c in a["cells"] if "aggregate_tok_s" in c}
    cb = {(c["kind"], c["conc"]): c["aggregate_tok_s"] for c in b["cells"] if "aggregate_tok_s" in c}
    cells = {f"{k[0]}_c{k[1]}": {"off": ca[k], "on": cb[k], "delta_pct": round(100 * (cb[k] / ca[k] - 1), 2)} for k in sorted(ca) if k in cb}
    deltas = [v["delta_pct"] for v in cells.values()]
    return {"cells": cells, "median_delta_pct": round(statistics.median(deltas), 2) if deltas else None, "n": len(deltas)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("summarize"); s.add_argument("files", nargs="+"); s.add_argument("--experts", type=int, default=256); s.add_argument("--json")
    c = sub.add_parser("check"); c.add_argument("files", nargs="+"); c.add_argument("--min-windows", type=int, default=100)
    c.add_argument("--min-engine-frac", type=float, default=0.9); c.add_argument("--min-conc", type=int, nargs="*", default=[])
    e = sub.add_parser("equal"); e.add_argument("probes", nargs="+"); e.add_argument("--mode", default="dflash8")
    o = sub.add_parser("overhead"); o.add_argument("--off", required=True); o.add_argument("--on", required=True); o.add_argument("--mode", default="dflash8")
    o.add_argument("--json")
    u = sub.add_parser("union-table"); u.add_argument("files", nargs="+"); u.add_argument("--min-n", type=int, default=5); u.add_argument("--out")
    w = sub.add_parser("whatif"); w.add_argument("files", nargs="+"); w.add_argument("--experts", type=int, default=256); w.add_argument("--json")
    m = sub.add_parser("arms"); m.add_argument("arm", nargs="+", help="NAME=stats.jsonl"); m.add_argument("--control", nargs="+", required=True)
    m.add_argument("--min-windows", type=int, default=200); m.add_argument("--json"); m.add_argument("--conc", type=int, nargs="*", default=[])
    q = sub.add_parser("equal-conc"); q.add_argument("--ctl", nargs="+", required=True); q.add_argument("--arm", nargs="+", required=True)
    q.add_argument("--mode", default="dflash8"); q.add_argument("--min-graded", type=float, default=0.5)
    a = ap.parse_args(argv)
    if a.cmd == "equal-conc":
        lines = equal_conc(a.ctl, a.arm, a.mode, a.min_graded)
        for ok, msg in lines:
            print(("ok   " if ok else "FAIL ") + msg)
        return 0 if all(ok for ok, _ in lines) else 1
    if a.cmd == "arms":
        arms = {}
        for x in a.arm:
            n, _, f = x.partition("=")
            arms[n] = load([f]) if pathlib.Path(f).exists() else []
        r = arms_table(arms, a.control, a.min_windows, conc=a.conc or None)
        print(json.dumps(r, indent=1))
        if a.json:
            pathlib.Path(a.json).write_text(json.dumps(r, indent=1))
        return 0 if r["control_mean"] and all(v["valid"] for v in r["arms"].values()) else 1
    if a.cmd == "union-table":
        t = union_table(load(a.files), a.min_n)
        text = "".join(f"{r} {u}\n" for r, u in t)
        if a.out:
            pathlib.Path(a.out).write_text(text)
        print(text, end="")
        return 0 if t else 1
    if a.cmd == "whatif":
        r = whatif(load(a.files), a.experts)
        print(json.dumps(r, indent=1))
        if a.json:
            pathlib.Path(a.json).write_text(json.dumps(r, indent=1))
        return 0 if r["rounds"] > 0 else 1
    if a.cmd == "summarize":
        recs = load(a.files)
        if not recs:
            print("no records", file=sys.stderr)
            return 1
        sm = summarize(recs, a.experts)
        print(render(sm))
        if a.json:
            pathlib.Path(a.json).write_text(json.dumps(sm, indent=1))
        return 0
    if a.cmd == "check":
        lines = check(load(a.files), a.min_windows, a.min_engine_frac, a.min_conc)
    elif a.cmd == "equal":
        lines = equal(a.probes, a.mode)
    else:
        r = overhead(a.off, a.on, a.mode)
        print(json.dumps(r, indent=1))
        if a.json:
            pathlib.Path(a.json).write_text(json.dumps(r, indent=1))
        return 0 if r["n"] > 0 else 1
    for ok, msg in lines:
        print(("ok   " if ok else "FAIL ") + msg)
    return 0 if all(ok for ok, _ in lines) else 1


if __name__ == "__main__":
    sys.exit(main())

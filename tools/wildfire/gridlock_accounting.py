#!/usr/bin/env python3
"""GRIDLOCK timing-boundary accounting (CPU only; reads requests.json and server.stdout of an agent_load burst cell, writes nothing unless asked).
The uncorrected decode-active rate in gridlock_report.py is `completion_tokens / union([first content stamp, t_end])`. The numerator counts every token
the server generated; the interval starts at the first streamed content event. The server does not stream its thinking (reasoning) tokens as content, so
those tokens are generated BEFORE the first stamp, outside the interval that is divided into them. Per request this module keeps three intervals, each with
its own numerator:
  (a) client visible   [first stamp, t_end]            tokens: events - 1 (one content token per event, checked against the server rate), `inferred`
  (b) server decode    [t_end - tg/rate, t_end]        tokens: tg from the server's own done line (inside the interval by construction)
  (c) whole request    [t_submit, t_end]               tokens: completion_tokens (includes queue, prefill, cold initialization, thinking)
Across sessions the interval union is used, never a sum. The canonical implementation is throughput_accounting.py (the `canonical` block of each pattern level
is its burst accounting); this module keeps the three-interval view and the historical `uncorrected` column, which reproduces the original defect on purpose. Flags per request: numerator_outside_interval (tokens counted for (a) exceed the tokens that can
have been generated in it), delivery_not_execution (the stamps run faster than the server decode rate: events carry several tokens, the interval is
delivery, not GPU execution), cold_init (the first request of a cell with more than COLD_S unaccounted seconds). `unaccounted_s` = (t_end - t_submit) - ttft - tg/rate:
queueing, cold initialization or anything the server's own numbers do not cover. Cold requests are reported in their own column and left out of warmed rates.
    python3 tools/wildfire/gridlock_accounting.py --cell DIR [--cell DIR ...] [--out FILE.json] [--markdown FILE.md]"""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import statistics
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import throughput_accounting as ta  # noqa: E402
COLD_S = ta.COLD_S
RATE_TOL = ta.RATE_TOL          # visible rate within 15 percent of the server rate: events are one token each and the interval is execution
SERVER_DONE_RE = ta.SERVER_DONE_RE
def server_lines(text: str) -> list[dict]:
    return [{"slot": d["slot"], "pp": d["prompt"], "tg": d["generated"], "rate": d["decode_tok_s"], "ttft_s": d["ttft_s"], "end": d["end"]} for d in ta.parse_done_lines(text)]
union = ta.union
def match_server(reqs: list[dict], lines: list[dict]) -> dict:
    """Server lines are in completion order. Each completed request takes the first unused line with its prompt and token counts; a request without one is
    unmatched (never a shifted match)."""
    used, out = set(), {}
    for i in sorted(range(len(reqs)), key=lambda i: reqs[i]["t_end"]):
        r = reqs[i]
        for j, ln in enumerate(lines):
            if j not in used and ln["pp"] == r["prompt_tokens"] and ln["tg"] == r["completion_tokens"]:
                used.add(j)
                out[i] = ln
                break
    return out
def request_row(r: dict, ln: dict | None) -> dict:
    st = r.get("stamps") or []
    ct = r["completion_tokens"]
    row = {"key": r.get("key"), "pattern": r.get("pattern"), "level": r.get("level"), "burst": r.get("burst", 0), "agent": r.get("agent"), "item": r.get("item"),
           "completion_tokens": ct, "events": len(st), "t_submit": r["t_submit"], "t_end": r["t_end"], "first_stamp": st[0] if st else None,
           "server": ln, "flags": []}
    row["tokens_per_event_raw"] = ct / len(st) if st else None
    if st and len(st) > 1:
        gaps = [b - a for a, b in zip(st, st[1:])]
        row["median_stamp_gap_ms"] = statistics.median(gaps) * 1000
    row["whole"] = {"start": r["t_submit"], "end": r["t_end"], "tokens": ct, "tok_s": ct / (r["t_end"] - r["t_submit"])}
    if st:
        dur = r["t_end"] - st[0]
        vis = max(len(st) - 1, 0)
        row["client_visible"] = {"start": st[0], "end": r["t_end"], "tokens_counted_uncorrected": ct, "tokens_attributable_inferred": vis,
                                 "tok_s_uncorrected": ct / dur if dur > 0 else None, "tok_s_attributable": vis / dur if dur > 0 else None,
                                 "tokens_generated_before_first_stamp": ct - vis}
        if ct - vis > 1:
            row["flags"].append("numerator_outside_interval")
    if ln:
        dur_s = ln["tg"] / ln["rate"]
        row["server_decode"] = {"start": r["t_end"] - dur_s, "end": r["t_end"], "tokens": ln["tg"], "tok_s": ln["rate"], "ttft_s": ln["ttft_s"], "end_reason": ln["end"]}
        row["unaccounted_s"] = (r["t_end"] - r["t_submit"]) - ln["ttft_s"] - dur_s
        cv = row.get("client_visible")
        if cv and cv["tok_s_attributable"] and cv["tok_s_attributable"] > ln["rate"] * (1 + RATE_TOL):
            row["flags"].append("delivery_not_execution")
        if cv and cv["tok_s_attributable"]:
            row["visible_over_server_rate"] = cv["tok_s_attributable"] / ln["rate"]
    else:
        row["flags"].append("server_line_unmatched")
    return row
def jain(xs: list[float]) -> float | None:
    xs = [x for x in xs if x is not None]
    return (sum(xs) ** 2) / (len(xs) * sum(x * x for x in xs)) if xs and sum(x * x for x in xs) > 0 else None
def common_saturation(accs: list[dict]) -> dict:
    """One burst, counted ONLY inside its common saturation interval (CONVERGENCE; the numerator_outside_interval correction). The interval is [latest decode start, earliest end] over the
    burst's sessions, the span in which every session is decoding (throughput_accounting.saturation). Every figure below counts the tokens a session generated INSIDE it (uniform density over the
    session's own decode interval, throughput_accounting.tokens_in_window) and divides by that interval's length: tokens a session generated before the interval opened or after another
    session finished are listed in `tokens_outside_interval` and never enter a rate. The columns of analyze_cell that divide whole-request tokens by a union of intervals keep their historical
    meaning and are NOT used for a decode rate when this block exists. Sessions without a server done line are listed as `unmatched` and make the block `incomplete` (no rate is invented)."""
    w = ta.saturation(accs)
    out = {"sessions": len(accs), "window": list(w) if w else None, "window_s": (w[1] - w[0]) if w else None, "per_session": [], "incomplete": False, "bases": sorted({a["basis"] for a in accs})}
    if not w or any(a["basis"] != "server_decode_interval" for a in accs):
        out["incomplete"] = True
        out["reason"] = "no common interval (the sessions did not decode at the same time)" if not w else "a session has no matched server done line: its decode interval is not measured"
        return out
    ws = w[1] - w[0]
    rows = []
    for a in sorted(accs, key=lambda a: (a.get("agent", 0), a["t_submit"])):
        inside = ta.tokens_in_window(a, w[0], w[1])
        rows.append({"agent": a.get("agent"), "tokens_total": a["numerator"], "tokens_in_interval": inside, "tokens_outside_interval": a["numerator"] - inside,
                     "tok_s_in_interval": inside / ws, "ttft_s": a.get("server_ttft_s"), "whole_request_tok_s": a["numerator"] / (a["t_end"] - a["t_submit"]) if a["t_end"] > a["t_submit"] else None,
                     "server_decode_tok_s": a.get("server_decode_tok_s")})
    out["per_session"] = rows
    tok = sum(r["tokens_in_interval"] for r in rows)
    out.update(tokens_in_interval=tok, tokens_outside_interval=sum(r["tokens_outside_interval"] for r in rows), aggregate_tok_s=tok / ws,
               fairness_jain=jain([r["tok_s_in_interval"] for r in rows]), min_over_max=(min(r["tok_s_in_interval"] for r in rows) / max(r["tok_s_in_interval"] for r in rows)) if rows else None,
               ttft_s_median=ta.median(r["ttft_s"] for r in rows if r["ttft_s"] is not None), ttft_s_max=max((r["ttft_s"] for r in rows if r["ttft_s"] is not None), default=None))
    return out
def analyze_cell(reqs: list[dict], server_text: str) -> dict:
    ok = [r for r in reqs if r.get("ok") and r.get("completion_tokens") is not None]
    lines = server_lines(server_text)
    mt = match_server(ok, lines)
    rows = [request_row(r, mt.get(i)) for i, r in enumerate(ok)]
    canon = ta.account_cell(ok, server_text)
    first = min(rows, key=lambda x: x["t_submit"]) if rows else None
    for x in rows:
        if x is first and x.get("unaccounted_s") is not None and x["unaccounted_s"] > COLD_S:
            x["flags"].append("cold_init")
            x["cold_init_s_inferred"] = x["unaccounted_s"]
    out = {"requests": len(reqs), "completed": len(ok), "server_lines": len(lines), "matched": len(mt), "per_request": rows, "patterns": {}}
    out["flag_counts"] = {f: sum(1 for x in rows if f in x["flags"]) for f in sorted({f for x in rows for f in x["flags"]})}
    ratios = [x["visible_over_server_rate"] for x in rows if "visible_over_server_rate" in x]
    out["visible_over_server_rate_median"] = statistics.median(ratios) if ratios else None
    for pat in sorted({x["pattern"] for x in rows if x["pattern"] and x["level"] is not None}):   # sustained-load cells (GL-C) have no burst structure: per-request rows only
        levels = {}
        for lv in sorted({x["level"] for x in rows if x["pattern"] == pat}):
            sel = [x for x in rows if x["pattern"] == pat and x["level"] == lv]
            bursts: dict = {}
            for x in sel:
                bursts.setdefault(x["burst"], []).append(x)
            def agg(bs):
                if not bs:
                    return None
                v = [x for b in bs.values() for x in b if "client_visible" in x]
                m = [x for b in bs.values() for x in b if "server_decode" in x]
                tok = sum(x["completion_tokens"] for b in bs.values() for x in b)
                act_a = sum(union([(x["client_visible"]["start"], x["client_visible"]["end"]) for x in b if "client_visible" in x]) for b in bs.values())
                act_b = sum(union([(x["server_decode"]["start"], x["server_decode"]["end"]) for x in b if "server_decode" in x]) for b in bs.values())
                wall = sum(max(x["t_end"] for x in b) - min(x["t_submit"] for x in b) for b in bs.values())
                vis = sum(x["client_visible"]["tokens_attributable_inferred"] for x in v)
                tg = sum(x["server_decode"]["tokens"] for x in m)
                return {"bursts": len(bs), "requests": sum(len(b) for b in bs.values()), "output_tokens": tok,
                        "uncorrected_decode_active": {"tokens": tok, "seconds": act_a, "tok_s": tok / act_a if act_a else None},
                        "visible_decode_active": {"tokens_inferred": vis, "seconds": act_a, "tok_s": vis / act_a if act_a else None},
                        "server_decode_union": {"tokens": tg, "seconds": act_b, "tok_s": tg / act_b if act_b else None},
                        "whole_request_wall": {"tokens": tok, "seconds": wall, "tok_s": tok / wall if wall else None}}
            cold_bursts = {b for b, xs in bursts.items() if any("cold_init" in x["flags"] for x in xs)}
            warm = {b: xs for b, xs in bursts.items() if b not in cold_bursts}
            can = [ta.burst_account([a for a in canon if a.get("pattern") == pat and a.get("level") == lv and a.get("burst", 0) == k], lv) for k in sorted(bursts)]
            cs = [common_saturation([a for a in canon if a.get("pattern") == pat and a.get("level") == lv and a.get("burst", 0) == k]) for k in sorted(bursts)]
            good = [c for c in cs if not c["incomplete"]]
            levels[lv] = {"common_saturation": {"bursts": cs, "aggregate_tok_s_median": ta.median(c["aggregate_tok_s"] for c in good) if good else None,
                                                "fairness_jain_median": ta.median(c["fairness_jain"] for c in good if c["fairness_jain"] is not None) if good else None,
                                                "per_session_tok_s_median": ta.median(r["tok_s_in_interval"] for c in good for r in c["per_session"]) if good else None,
                                                "tokens_outside_interval_total": sum(c["tokens_outside_interval"] for c in good),
                                                "source": "common_saturation(): tokens generated inside [latest decode start, earliest end] only; the headline decode rate of a level"},
                          "canonical": {"bursts": can, "aggregate_tok_s_median": ta.median(b["aggregate_tok_s"] for b in can if b["overlap_ok"]),
                                        "source": "throughput_accounting.burst_account: committed tokens inside the saturation window of the server decode intervals"},
                          "all": agg(bursts), "warmed": agg(warm), "cold_bursts": sorted(cold_bursts),
                          "cold_init_s_inferred": sum(x.get("cold_init_s_inferred", 0.0) for x in sel),
                          "flags": sorted({f for x in sel for f in x["flags"]})}
        out["patterns"][pat] = levels
    return out
def markdown(name: str, doc: dict) -> str:
    f = lambda d, k="tok_s": "n/a" if not d or d.get(k) is None else f"{d[k]:.1f}"    # noqa: E731
    L = [f"## {name}", "", f"requests {doc['completed']}/{doc['requests']}, server done lines {doc['server_lines']}, matched {doc['matched']}", "",
         "| pattern | L | uncorrected active (tok/s) | visible active, inferred | server decode union | whole-request wall | warmed server decode union | cold init s | flags |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for pat, lvs in doc["patterns"].items():
        for lv, r in lvs.items():
            a, w = r["all"], r["warmed"]
            L.append(f"| {pat} | {lv} | {f(a['uncorrected_decode_active'])} | {f(a['visible_decode_active'])} | {f(a['server_decode_union'])} | {f(a['whole_request_wall'])} | "
                     f"{f(w['server_decode_union'] if w else None)} | {r['cold_init_s_inferred']:.1f} | {', '.join(r['flags']) or 'none'} |")
    return "\n".join(L) + "\n\n"
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cell", action="append", required=True)
    ap.add_argument("--out")
    ap.add_argument("--markdown")
    a = ap.parse_args(argv)
    doc = {}
    for d in a.cell:
        p = pathlib.Path(d)
        try:
            doc[p.name] = analyze_cell(json.loads((p / "requests.json").read_text()), (p / "server.stdout").read_text())
        except (OSError, ValueError) as e:
            print(f"gridlock_accounting: {d}: {e}", file=sys.stderr)
            return 2
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    if a.markdown:
        pathlib.Path(a.markdown).write_text("# GRIDLOCK corrected accounting\n\n" + "".join(markdown(k, v) for k, v in doc.items()))
    if not a.out:
        print(json.dumps(doc, indent=1, sort_keys=True))
    return 0
if __name__ == "__main__":
    sys.exit(main())

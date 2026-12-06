#!/usr/bin/env python3
"""GRIDLOCK per-concurrency analysis (CPU only; reads agent_load burst output and, optionally, gridlock_trace.py analyses; never starts anything).
agent_load.py reports each burst; this joins them across concurrency levels, which no single cell report does:
  tools/wildfire/gridlock_report.py --cell DIR [--cell DIR ...] [--trace LEVEL=ANALYSIS.json ...] [--out FILE.json] [--markdown FILE.md]
DIR holds requests.json and report.json of one `agent_load.py --burst ...` cell (one arm: s0 or one MTP depth). Per pattern (decode, arrival) and concurrency level L:
  output tok/s over wall time        tokens / sum of burst wall (first submit to last completion)
  output tok/s over decode-active    committed tokens / sum of per-burst union of the server decode intervals (throughput_accounting; overlap is never summed). Without
                                     the cell's server.stdout only the uncorrected [first token, end] figure exists and it is labelled
  scaling efficiency                 (tok/s at L) / (L x tok/s at level 1 of the SAME pattern in the SAME cell), once per denominator above; never against another arm
  per-session retention              server decode rate p50 at L over the level-1 p50 (`[server] sN done` rates)
  prefill interference (client)      mean time to first token at L over level 1; the GPU prefill share exists only with a trace at that level
  packed vs serialized               from the trace's target_path at that level (batched = packed cross-sequence, per-session = serialized, mixed, unknown); a cell
                                     without a trace at the level says `unobserved`: throughput alone does not decide it
  scheduler idle, host sync, graph   the trace candidates' evidence numbers at that level, else null
  evidence_label                     only for a trace analysis that carries one (gridlock_critical_path.py writes it; profiling_plan.py decides it): a `quantitative` label
                                     without a `label_evidence` of the same label is refused (exit 2); no label means nothing is claimed about the profiler overhead
cause is always `not_inferred_from_throughput`: `supported_candidates` lists what a trace supports, and only that. Exit 0 report written, 2 usage."""
from __future__ import annotations
import argparse
import json
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CAUSE = "not_inferred_from_throughput"


import throughput_accounting as ta  # noqa: E402
_union = ta.union
def level_stats(reqs: list[dict], server_text: str | None = None) -> dict | None:
    """Figures of one (pattern, level): requests grouped by burst. Requests that did not complete (`ok` false) are counted as unfinished, never dropped.
    With the cell's server stdout the decode-active rate is the canonical accounting (throughput_accounting): the server's committed tokens over the union of the
    server decode execution intervals, `accounting` = `canonical_v2`. Without it only the uncorrected figure exists (usage tokens, reasoning included, over the union of
    [first content event, end]: about twice the server rate for a reasoning model); it is kept so old cells reproduce, and is labelled `uncorrected_v1_no_server_lines`."""
    ok = [r for r in reqs if r.get("ok")]
    if not ok:
        return None
    bursts: dict = {}
    for r in ok:
        bursts.setdefault(r["burst"], []).append(r)
    wall = sum(max(r["t_end"] for r in b) - min(r["t_submit"] for r in b) for b in bursts.values())
    tok = sum(r.get("completion_tokens") or 0 for r in ok)
    ttft = [r["stamps"][0] - r["t_submit"] for r in ok if r.get("stamps")]
    out = {"requests": len(reqs), "completed": len(ok), "unfinished": len(reqs) - len(ok), "output_tokens": tok, "burst_wall_s": wall,
           "output_tok_per_wall_s": tok / wall if wall > 0 else None, "ttft_mean_s": statistics.fmean(ttft) if ttft else None}
    if server_text is not None:
        accs = ta.account_cell(ok, server_text)
        out["accounting"] = "canonical_v2"
        out["accounting_bases"] = {b: sum(1 for x in accs if x["basis"] == b) for b in ta.BASES}
        active = sum(ta.union([x["decode_interval"] for x in accs if x["burst"] == k]) for k in bursts)
        gen = sum(x["numerator"] for x in accs)
        out.update(decode_active_s=active, output_tok_per_decode_active_s=gen / active if active > 0 else None)
    else:
        active = sum(_union([(r["stamps"][0], r["t_end"]) for r in b if r.get("stamps")]) for b in bursts.values())
        out.update(accounting="uncorrected_v1_no_server_lines", decode_active_s=active, output_tok_per_decode_active_s=tok / active if active > 0 else None)
    return out
def _ratio(a, b):
    return a / b if a is not None and b else None


def trace_facts(an: dict | None) -> dict:
    """Packed/serialized path and the observed shares at one level, from a gridlock_trace.py analysis; everything null / unobserved without it."""
    if not an:
        return {"target_path": "unobserved", "execution": "unobserved", "scheduler_idle_share": None, "host_sync_share": None, "graph_fraction": None, "prefill_share": None,
                "supported_candidates": [], "source": "no trace at this level"}
    tp = (an.get("target_path") or {}).get("path", "unknown")
    c = an.get("candidates") or {}
    ev = lambda k: (c.get(k) or {}).get("evidence")        # noqa: E731
    lab = {"evidence_label": an["label"]} if an.get("label") else {}
    return {**lab, "target_path": tp, "execution": {"batched": "packed cross-sequence", "per-session": "serialized per-session verification", "mixed": "mixed"}.get(tp, "unknown"),
            "scheduler_idle_share": ev("other"), "host_sync_share": ev("host_sync"), "graph_fraction": ev("lost_cuda_graph_eligibility"), "prefill_share": ev("prefill_blocking_decode"),
            "supported_candidates": list(an.get("supported") or []), "source": "gridlock_trace.py"}


def analyze_cell(requests: list[dict], report: dict | None, traces: dict[int, dict] | None = None, server_text: str | None = None) -> dict:
    traces = traces or {}
    out = {"patterns": {}, "cause": CAUSE}
    for pat in sorted({r.get("pattern") for r in requests if r.get("pattern")}):
        rows = {}
        for lv in sorted({r["level"] for r in requests if r.get("pattern") == pat}):
            st = level_stats([r for r in requests if r.get("pattern") == pat and r["level"] == lv], server_text)
            rates = [x for b in (report or {}).get("bursts", []) if b.get("pattern") == pat and b.get("level") == lv for x in b.get("server_decode_tok_s_per_request") or []]
            rows[lv] = {**(st or {"requests": None, "completed": 0}), "server_decode_tok_s_p50": statistics.median(rates) if rates else None, **trace_facts(traces.get(lv))}
        base = rows.get(1)
        for lv, row in rows.items():
            if base and base.get("output_tok_per_wall_s") and row.get("output_tok_per_wall_s") is not None:
                row["scaling_efficiency_wall"] = _ratio(row["output_tok_per_wall_s"], lv * base["output_tok_per_wall_s"])
                row["scaling_efficiency_decode_active"] = _ratio(row.get("output_tok_per_decode_active_s"), lv * base["output_tok_per_decode_active_s"]) if base.get("output_tok_per_decode_active_s") else None
                row["per_session_retention"] = _ratio(row["server_decode_tok_s_p50"], base["server_decode_tok_s_p50"])
                row["ttft_inflation"] = _ratio(row.get("ttft_mean_s"), base.get("ttft_mean_s"))
            else:
                row.update(scaling_efficiency_wall=None, scaling_efficiency_decode_active=None, per_session_retention=None, ttft_inflation=None,
                           note="no completed level-1 arm in this cell: efficiency is not defined, never borrowed from another arm")
            row["cause"] = CAUSE
        out["patterns"][pat] = {"levels": rows}
    return out


def markdown(doc: dict, title: str) -> str:
    L = [f"# {title}", "", "Cause is never inferred from throughput. `unobserved` means no trace exists at that level.", ""]
    f = lambda v, p=3: "n/a" if v is None else (f"{v:.{p}f}" if isinstance(v, float) else str(v))    # noqa: E731
    for pat, p in doc["patterns"].items():
        L += [f"## Pattern: {pat}", "", "| L | done/req | tok/s wall | tok/s decode-active | eff (wall) | eff (decode-active) | per-session retention | TTFT x | execution | idle | host sync | graph | prefill share | supported by trace |",
              "|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|"]
        for lv, r in p["levels"].items():
            L.append(f"| {lv} | {r.get('completed')}/{r.get('requests')} | {f(r.get('output_tok_per_wall_s'), 1)} | {f(r.get('output_tok_per_decode_active_s'), 1)} | {f(r.get('scaling_efficiency_wall'))} | "
                     f"{f(r.get('scaling_efficiency_decode_active'))} | {f(r.get('per_session_retention'))} | {f(r.get('ttft_inflation'), 2)} | {r['execution']} | {f(r['scheduler_idle_share'])} | "
                     f"{f(r['host_sync_share'])} | {f(r['graph_fraction'])} | {f(r['prefill_share'])} | {', '.join(r['supported_candidates']) or 'none'} |")
        L.append("")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cell", action="append", required=True)
    ap.add_argument("--trace", action="append", default=[], help="LEVEL=gridlock_trace analysis json")
    ap.add_argument("--out")
    ap.add_argument("--markdown")
    ap.add_argument("--accounting", choices=("default", "corrected"), default="default",
                    help="corrected adds `corrected_accounting` per cell (gridlock_accounting.py; needs server.stdout beside requests.json); default output is unchanged")
    try:
        a = ap.parse_args(argv)
        traces = {int(k): json.loads(pathlib.Path(v).read_text()) for k, v in (t.split("=", 1) for t in a.trace)}
    except (SystemExit, ValueError, OSError):
        return 2
    for lv, an in traces.items():                  # a quantitative label needs its overhead and clean-shutdown evidence (profiling_plan.py); never taken on trust
        if an.get("label") == "quantitative" and (an.get("label_evidence") or {}).get("label") != "quantitative":
            print(f"gridlock_report: trace at level {lv} claims `quantitative` without overhead and clean-shutdown evidence", file=sys.stderr)
            return 2
    doc = {}
    for d in a.cell:
        p = pathlib.Path(d)
        try:
            reqs = json.loads((p / "requests.json").read_text())
        except (OSError, ValueError):
            print(f"gridlock_report: no readable requests.json in {d}", file=sys.stderr)
            return 2
        rp = p / "report.json"
        so = p / "server.stdout"
        doc[p.name] = analyze_cell(reqs, json.loads(rp.read_text()) if rp.exists() else None, traces, so.read_text() if so.exists() else None)
        if a.accounting == "corrected":
            try:
                import gridlock_accounting as ga
                doc[p.name]["corrected_accounting"] = ga.analyze_cell(reqs, (p / "server.stdout").read_text())
            except OSError:
                print(f"gridlock_report: --accounting corrected needs server.stdout in {d}", file=sys.stderr)
                return 2
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    if a.markdown:
        pathlib.Path(a.markdown).write_text("".join(markdown(v, f"GRIDLOCK cell {k}") for k, v in doc.items()))
    if not a.out:
        print(json.dumps(doc, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())

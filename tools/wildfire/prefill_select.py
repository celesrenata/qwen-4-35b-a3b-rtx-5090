#!/usr/bin/env python3
"""Plan E selector (WILDFIRE II section 7): which is the SMALLEST prefill chunk that materially reduces long-context latency, given the measured cells. CPU only; reads summaries.
  prefill_select.py summarize --bench bench.json --chunk N --context 32K [--min-free-mib M] [--quality-ok 0|1] [--token-agreement F] [--p99-gap-ms X] --json out.json
  prefill_select.py select --summaries a.json b.json ... --json verdict.json [--reduction 0.25] [--near-best 0.10] [--max-p99-ratio 2.0]     exit 0 = a chunk is selected, 5 = none
Rule (a plan choice stated before any measurement, not a fitted value):
  1. A cell is ELIGIBLE when its minimum free VRAM is at least the 1,024 MiB reserve, quality_ok is true (no task kind below the c256 control) and, when a P99 inter-token gap was measured, it is at most
     `max_p99_ratio` times the c256 control's. A missing gate value is `unmeasured`, and an unmeasured gate never passes.
  2. Per context, the control is chunk 256. A chunk MATERIALLY reduces latency when its median TTFT is at least `reduction` (default 25 %) below the control's.
  3. Per context the candidate is the smallest eligible chunk whose median TTFT is within `near_best` (default 10 %) of the best eligible TTFT; it must also materially reduce latency.
  4. The selected chunk is the largest of the per-context candidates (a chunk that is enough at 32K but not at 128K is not selected for both); contexts without data are reported and block selection.
Token agreement is reported, never a gate: Campaign R/O found greedy ids change with the chunk at 8K and 16K, so quality_ok (task pass rates) is the gate."""
from __future__ import annotations
import argparse
import json
import pathlib
import statistics
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import throughput_accounting as ta  # noqa: E402
RESERVE_MIB = 1024
CONTROL_CHUNK = 256
def summarize(bench: dict, chunk: int, context: str, min_free_mib=None, quality_ok=None, token_agreement=None, p99_gap_ms=None) -> dict:
    accs = [ta.account_bench_request(r) for r in bench.get("requests", []) if r.get("counts_valid", True)]
    ttft = [a["server_ttft_s"] for a in accs if a["server_ttft_s"] is not None]
    pf = [a["server_prefill_tok_s"] for a in accs if a["server_prefill_tok_s"] is not None]
    clean = (bench.get("server_stop") or {}).get("returncode") == 0 and not (bench.get("server_stop") or {}).get("killed_after_grace")
    return {"chunk": chunk, "context": context, "requests": len(accs), "ttft_s_median": statistics.median(ttft) if ttft else None, "prefill_tok_s_median": statistics.median(pf) if pf else None,
            "min_free_mib": min_free_mib, "quality_ok": quality_ok, "token_agreement": token_agreement, "p99_gap_ms": p99_gap_ms, "clean_stop": clean,
            "source": "server done line (throughput_accounting.account_bench_request)"}
def _eligible(s: dict, control: dict | None, max_p99_ratio: float) -> list[str]:
    why = []
    if not s.get("clean_stop", True):
        why.append("unclean server stop")
    if s.get("ttft_s_median") is None:
        why.append("no server TTFT")
    if s.get("min_free_mib") is None:
        why.append("min free VRAM unmeasured")
    elif s["min_free_mib"] < RESERVE_MIB:
        why.append(f"min free VRAM {s['min_free_mib']} MiB below the {RESERVE_MIB} MiB reserve")
    if s.get("quality_ok") is None:
        why.append("quality unmeasured")
    elif not s["quality_ok"]:
        why.append("a task kind is below the c256 control")
    if s["chunk"] != CONTROL_CHUNK and s.get("p99_gap_ms") is not None and control and control.get("p99_gap_ms"):
        if s["p99_gap_ms"] > max_p99_ratio * control["p99_gap_ms"]:
            why.append(f"P99 gap {s['p99_gap_ms']} ms above {max_p99_ratio} x control {control['p99_gap_ms']} ms")
    return why
def select(summaries: list[dict], reduction: float = 0.25, near_best: float = 0.10, max_p99_ratio: float = 2.0) -> dict:
    contexts = sorted({s["context"] for s in summaries})
    per, blockers = {}, []
    for ctx in contexts:
        rows = sorted((s for s in summaries if s["context"] == ctx), key=lambda s: s["chunk"])
        control = next((s for s in rows if s["chunk"] == CONTROL_CHUNK), None)
        if control is None or control.get("ttft_s_median") is None:
            blockers.append(f"{ctx}: no c256 control TTFT")
            per[ctx] = {"candidate": None, "reason": "no control"}
            continue
        ok = [s for s in rows if not _eligible(s, control, max_p99_ratio)]
        notes = {s["chunk"]: _eligible(s, control, max_p99_ratio) for s in rows if _eligible(s, control, max_p99_ratio)}
        if not ok:
            blockers.append(f"{ctx}: no eligible cell")
            per[ctx] = {"candidate": None, "ineligible": notes}
            continue
        best = min(s["ttft_s_median"] for s in ok)
        cand = next((s for s in ok if s["ttft_s_median"] <= best * (1 + near_best)), None)
        gain = 1 - cand["ttft_s_median"] / control["ttft_s_median"]
        material = cand["chunk"] != CONTROL_CHUNK and gain >= reduction
        per[ctx] = {"candidate": cand["chunk"] if material else None, "ttft_reduction_vs_c256": round(gain, 4), "best_eligible_ttft_s": best, "ineligible": notes,
                    "material": material}
        if not material:
            blockers.append(f"{ctx}: smallest near-best chunk {cand['chunk']} reduces TTFT by {gain:.1%}, below {reduction:.0%}")
    chosen = None if blockers or not per else max(v["candidate"] for v in per.values())
    return {"schema": "wildfire2-prefill-select-v1", "verdict": "selected" if chosen else "none", "chunk": chosen, "per_context": per, "blockers": blockers,
            "rule": {"reduction": reduction, "near_best": near_best, "max_p99_ratio": max_p99_ratio, "reserve_mib": RESERVE_MIB, "control_chunk": CONTROL_CHUNK},
            "token_agreement_reported_not_gated": {f"{s['context']}:c{s['chunk']}": s.get("token_agreement") for s in summaries}}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("summarize")
    s.add_argument("--bench", required=True)
    s.add_argument("--chunk", type=int, required=True)
    s.add_argument("--context", required=True)
    s.add_argument("--min-free-mib", type=float)
    s.add_argument("--quality-ok", type=int, choices=(0, 1))
    s.add_argument("--token-agreement", type=float)
    s.add_argument("--p99-gap-ms", type=float)
    s.add_argument("--json", required=True)
    v = sub.add_parser("select")
    v.add_argument("--summaries", nargs="+", required=True)
    v.add_argument("--json", required=True)
    v.add_argument("--reduction", type=float, default=0.25)
    v.add_argument("--near-best", type=float, default=0.10)
    v.add_argument("--max-p99-ratio", type=float, default=2.0)
    a = ap.parse_args(argv)
    if a.cmd == "summarize":
        out = summarize(json.loads(pathlib.Path(a.bench).read_text()), a.chunk, a.context, a.min_free_mib, None if a.quality_ok is None else bool(a.quality_ok), a.token_agreement, a.p99_gap_ms)
        pathlib.Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(a.json).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
        return 0
    out = select([json.loads(pathlib.Path(p).read_text()) for p in a.summaries], a.reduction, a.near_best, a.max_p99_ratio)
    pathlib.Path(a.json).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.json).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(out["verdict"], out["chunk"], out["blockers"])
    return 0 if out["verdict"] == "selected" else 5
if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""FOXFIRE BREAKOUT evidence fix (directive section 8): spec_bench_client.py plus a per-request `throughput` record. spec_bench_client.py is a bound input of earlier frozen plans and
stays unchanged; this entry runs it unchanged and then adds the record to every counts-valid request of its --out file.
  spec_bench_client_v2.py <spec_bench_client.py arguments>      exit code: spec_bench_client's"""
from __future__ import annotations
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import spec_bench_client as sbc  # noqa: E402
RECONCILE_TOL = 0.15      # server rate and the client-clock rate agree when within 15 percent (throughput_accounting.RATE_TOL's order)
def throughput_record(rec: dict) -> dict:
    """The four quantities kept apart, with their bases. The uncorrected client `decode_tok_s` (usage tokens over the content-event span, reasoning tokens counted but never
    streamed) is NOT a decode rate. Reported instead: the server's committed-token decode rate (the `done` line), an independently reconciled rate from the client clock
    (generated tokens over request wall time minus the server's prefill/first-token time, canonical interval of throughput_accounting.account_request), the request wall time
    and the total generated tokens (server done line when matched, else usage)."""
    import throughput_accounting as ta
    wall = rec.get("elapsed_s")
    done = rec.get("done") if rec.get("done_matched") else None
    out = {"generated_tokens": done["generated"] if done else rec.get("completion_tokens"), "generated_source": "server_done_line" if done else "usage_completion_tokens",
           "request_wall_s": wall, "server_decode_tok_s": done["decode_tok_s"] if done else None, "reconciled_decode_tok_s": None, "reconciliation": "no server done line: nothing to reconcile",
           "client_decode_tok_s_uncorrected": rec.get("decode_tok_s"), "client_decode_basis": rec.get("decode_tok_s_basis")}
    if done and isinstance(wall, (int, float)) and wall > 0:
        acc = ta.account_request({"t_submit": 0.0, "t_end": float(wall), "stamps": [], "completion_tokens": rec.get("completion_tokens"), "prompt_tokens": rec.get("prompt_tokens"),
                                  "finish_reason": rec.get("finish_reason")}, done)
        lo, hi = acc["decode_interval"]
        window = float(wall) - done["ttft_s"]
        out.update(canonical_basis=acc["basis"], canonical_decode_interval_s=hi - lo, unaccounted_s=acc.get("unaccounted_s"), flags=acc["flags"])
        if window > 0:
            out["reconciled_decode_tok_s"] = out["generated_tokens"] / window
            sv = out["server_decode_tok_s"]
            agree = bool(sv) and abs(out["reconciled_decode_tok_s"] - sv) <= RECONCILE_TOL * sv
            out["reconciliation"] = "agrees with the server rate within 15 percent" if agree else "DISAGREES with the server rate: queueing, cold initialization or delivery gaps are inside the client window"
    return out
def annotate(path: pathlib.Path) -> None:
    doc = json.loads(path.read_text())
    for r in doc.get("requests", []):
        if r.get("counts_valid"):
            r["throughput"] = throughput_record(r)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    rc = sbc.main(argv)
    head = argv[:argv.index("--")] if "--" in argv else argv
    out = pathlib.Path(head[head.index("--out") + 1]) if "--out" in head else None
    if out is not None and out.exists():
        annotate(out)
    return rc
if __name__ == "__main__":
    sys.exit(main())

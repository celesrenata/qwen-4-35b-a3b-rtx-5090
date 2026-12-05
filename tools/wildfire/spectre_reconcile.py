#!/usr/bin/env python3
"""SPECTRE: reconcile committed tokens, rounds and speculation yield of generate-mode stdout, and rank runs by committed tokens per GPU ms.
Builds on spec_counters.py (parser and the twelve counters). CPU only; reads files.

Identity (load/decode.cpp: `produced` starts empty, teacher forcing; the first window is a width-1 window whose verifier token is the first
generated token, so there is no separate initial token):
    committed (engine) = rounds + drafts accepted          every window commits accepted + 1 tokens (accepted drafts + the verifier's bonus token)
    delivered          = committed - truncated              the last window may be cut by --max-new or by EOS; the cut tokens are never delivered
Cause of the cut: patch 0004's `spectre counters` line (EOS-cut and --max-new-cut tokens) when present; else inferred from --max-new and the
last delivered id (an inference, labelled as such). Throughput: delivered tokens / decode ms as the engine prints it (an unprofiled mean over all rounds,
including the first window), and committed tokens per ms, which counts the tokens the GPU produced even where the run cut them.
    python3 tools/wildfire/spectre_reconcile.py STDOUT [STDOUT ...] [--max-new N] [--eos-ids 248046,248044] [--stop-eos] [--json]
Several inputs print the latency/yield table (one row per run). Exit 1 if any run has a violation.
"""
from __future__ import annotations
import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import spec_counters as sc  # noqa: E402
from server_regress import workload as wl  # noqa: E402


def reconcile(text: str, max_new: int | None = None, stop_eos: bool = False, eos_ids: tuple[int, ...] = (), declared: dict | None = None,
              observed: dict | None = None) -> dict:
    r = sc.parse_report(text)
    c = sc.derive(r)
    out: dict = {"counters": c, "violations": list(c["violations"])}
    if declared:   # amendment 3: a run that is not the declared workload is excluded (server_regress/workload.py, a pure function)
        out["workload"] = wl.check_workload(declared, observed or {})
        out["violations"] += [f"invalid_workload: {m}" for m in out["workload"]["mismatches"]]
    rounds, acc = r.get("rounds"), r.get("drafts_accepted")
    if rounds is None or "delivered" not in c:
        out["violations"].append("report lacks `speculation` or `output  :` lines")
        return out
    committed, delivered = rounds + acc, c["delivered"]
    truncated = committed - delivered
    out["identity"] = {"committed": committed, "rounds": rounds, "accepted": acc, "delivered": delivered, "truncated": truncated,
                       "text": f"{delivered} delivered = {rounds} rounds + {acc} accepted - {truncated} truncated", "initial_tokens": 0}
    sp = r.get("spectre")
    if sp is not None:
        out["truncation_cause"] = {"source": "spectre counters (patch 0004)", "eos_tokens_cut": sp["eos_tokens_cut"], "maxnew_tokens_cut": sp["maxnew_tokens_cut"],
                                   "eos_windows": sp["eos_windows"]}
        if sp["eos_tokens_cut"] + sp["maxnew_tokens_cut"] != truncated:
            out["violations"].append(f"spectre counters cut {sp['eos_tokens_cut'] + sp['maxnew_tokens_cut']} tokens, committed - delivered = {truncated}")
        if sp["lookup_offered"] is not None and r.get("lookup_offered") is not None and (sp["lookup_offered"], sp["lookup_accepted"]) != (r["lookup_offered"], r["lookup_accepted"]):
            out["violations"].append("lookup drafts differ between `suffix drafts` and `spectre counters`")
        out["per_source"] = {"nonlookup": {"windows": sp["nonlookup_windows"], "offered": sp["nonlookup_offered"], "accepted": sp["nonlookup_accepted"]},
                             "lookup": {"windows": sp["lookup_windows"], "offered": sp["lookup_offered"], "accepted": sp["lookup_accepted"]}}
    else:
        ids = r["output_ids"]
        if truncated == 0:
            cause = "none"
        elif stop_eos and ids and ids[-1] in eos_ids:
            cause = "eos"
        elif max_new is not None and delivered == max_new:
            cause = "max-new"
        else:
            cause = "unknown"
        out["truncation_cause"] = {"source": "inferred from --max-new and the last delivered id (no `spectre counters` line)", "cause": cause}
        if truncated > 0 and cause == "unknown":
            out["violations"].append("tokens were cut but neither EOS nor --max-new explains it")
        out["per_source"] = {"drafter": {"offered": c.get("proposals_drafter"), "accepted": c.get("accepted_drafter")},
                             "lookup": {"windows": r.get("lookup_windows"), "offered": r.get("lookup_offered"), "accepted": r.get("lookup_accepted")}}
    if truncated < 0:
        out["violations"].append("delivered exceeds committed")
    ms = r.get("decode_ms")
    if ms:
        out["yield"] = {"decode_ms": ms, "ms_per_round_mean": ms / rounds, "committed_per_ms": committed / ms, "delivered_per_ms": delivered / ms,
                        "delivered_tok_per_s": delivered / ms * 1000.0, "committed_per_round": committed / rounds,
                        "label": "unprofiled mean over every round of the run, from the engine's own decode time"}
        if r.get("decode_tokens") is not None and r["decode_tokens"] != delivered:
            out["violations"].append(f"decode line counts {r['decode_tokens']} tokens, output has {delivered}")
    out["width"] = {"cap": r.get("verify_width_cap"), "mean": c.get("verify_width_mean"), "hist": c.get("verify_width_hist"),
                    "accepted_hist": r.get("accepted_hist")}
    return out


def table(rows: list[tuple[str, dict]]) -> str:
    head = f"{'run':<28}{'cap':>4}{'mean T':>8}{'rounds':>8}{'acc/off':>10}{'commit/rnd':>11}{'ms/round':>9}{'commit/ms':>10}{'deliv tok/s':>12}"
    lines = [head]
    for name, o in rows:
        y, w, i = o.get("yield", {}), o.get("width", {}), o.get("identity", {})
        c = o["counters"]
        lines.append(f"{name:<28}{w.get('cap') or 0:>4}{(w.get('mean') or 0):>8.2f}{i.get('rounds', 0):>8}"
                     f"{str(i.get('accepted', '?')) + '/' + str(c.get('proposals_total', '?')):>10}{y.get('committed_per_round', 0):>11.3f}"
                     f"{y.get('ms_per_round_mean', 0):>9.3f}{y.get('committed_per_ms', 0):>10.4f}{y.get('delivered_tok_per_s', 0):>12.2f}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stdout", nargs="+")
    ap.add_argument("--max-new", type=int)
    ap.add_argument("--eos-ids", default="")
    ap.add_argument("--stop-eos", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--declare-json", help="declared workload (prompt_tokens, max_tokens, generated_tokens, end, spec, ...); needs --observe-json")
    ap.add_argument("--observe-json", help="observed workload of the run (same keys)")
    a = ap.parse_args(argv)
    decl, obs = (json.loads(a.declare_json) if a.declare_json else None), (json.loads(a.observe_json) if a.observe_json else None)
    eos = tuple(int(x) for x in a.eos_ids.split(",") if x)
    rows = [(pathlib.Path(p).name, reconcile(pathlib.Path(p).read_text(), a.max_new, a.stop_eos, eos, decl, obs)) for p in a.stdout]
    if a.json:
        print(json.dumps({n: o for n, o in rows}, indent=1, sort_keys=True))
    else:
        for n, o in rows:
            print(f"{n}: {o.get('identity', {}).get('text', 'NOT RECONCILED')}  cause {o.get('truncation_cause', {}).get('cause', o.get('truncation_cause', {}).get('source'))}")
            for v in o["violations"]:
                print("  VIOLATION", v)
        print(table(rows))
    return 1 if any(o["violations"] for _, o in rows) else 0


if __name__ == "__main__":
    sys.exit(main())

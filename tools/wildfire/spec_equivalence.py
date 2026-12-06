#!/usr/bin/env python3
"""End-to-end speculative correctness against the same target configuration (CPU only; reads files, starts nothing). WILDFIRE II section 6.
  spec_equivalence.py check --reference outputs.json --candidate outputs.json [--control outputs.json] [--proposals proposals.jsonl] [--json OUT]
An arithmetic replay of the drafter (dflash2_oracle.py) shows that the drafter computes what the specification says. It does not show that a speculative server returns what the target alone
would return. Speculative decoding is correct when the verifier's own picks are what is committed, so this check has two independent parts:
  1. Verification invariants of every window in the proposal log (the candidate's): committed == target_rows[:accepted+1]; the accepted drafts are the longest prefix on which proposals and
     target_rows agree; the first rejected draft differs from the row that replaces it; reject_row is null only when the whole window was accepted.
  2. Output equality with direct decoding on the same pack, KV precision, context, prefill chunk, expert residency, sampler (temperature 0) and prompts: reference (`--spec 0`) against
     candidate (speculative). The control is a second reference run of the same configuration: if the reference does not reproduce itself, equality with it proves nothing
     (`control_unstable`), and the comparison is reported as inconclusive, never as a pass.
Verdicts: `equivalent` (every output equal, invariants hold, control reproducible), `divergent` (an output differs: the first differing character and the prompts are listed; a divergence is a
finding for review, never averaged away as a near tie), `incorrect` (an invariant is violated), `inconclusive` (control unstable, missing or empty input). Exit 0 only for `equivalent`."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys
def window_violations(proposals: str) -> list[str]:
    out = []
    for n, line in enumerate(proposals.splitlines()):
        if not line.strip():
            continue
        w = json.loads(line)
        if "ev" in w:
            continue
        p, t, a, c = w["proposals"], w["target_rows"], int(w["accepted"]), w["committed"]
        lab = f"window {w.get('window', n)}"
        m = 0
        while m < len(p) and m < len(t) and p[m] == t[m]:
            m += 1
        if a != m:
            out.append(f"{lab}: accepted {a} but proposals and target rows agree on the first {m}")
        if c != t[:a + 1]:
            out.append(f"{lab}: committed {c} is not the verifier's picks {t[:a + 1]}")
        rr = w.get("reject_row")
        if (rr is None) != (a == len(p)):
            out.append(f"{lab}: reject_row {rr} with {a} of {len(p)} drafts accepted")
        elif rr is not None and (rr != a or p[a] == t[a]):
            out.append(f"{lab}: the draft at the reject row {rr} equals the verifier's pick")
    return out
def first_divergence(a: str, b: str) -> int | None:
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return None if len(a) == len(b) else min(len(a), len(b))
def compare(reference: dict, candidate: dict, control: dict | None = None, proposals: str | None = None) -> dict:
    res: dict = {"requests": len(reference), "missing_in_candidate": sorted(set(reference) - set(candidate)), "extra_in_candidate": sorted(set(candidate) - set(reference)),
                 "divergent": {}, "equal": 0, "control": None, "window_violations": None}
    why: list[str] = []
    if not reference or not candidate:
        why.append("an empty output set")
    for k in sorted(set(reference) & set(candidate)):
        i = first_divergence(reference[k], candidate[k])
        if i is None:
            res["equal"] += 1
        else:
            res["divergent"][k] = {"first_difference_char": i, "reference_chars": len(reference[k]), "candidate_chars": len(candidate[k]),
                                   "reference_at": reference[k][max(0, i - 20):i + 20], "candidate_at": candidate[k][max(0, i - 20):i + 20]}
    if control is not None:
        unstable = {k: first_divergence(reference[k], control[k]) for k in reference if k in control and first_divergence(reference[k], control[k]) is not None}
        res["control"] = {"requests": len(control), "unstable": unstable}
    if proposals is not None:
        res["window_violations"] = window_violations(proposals)
    if res["missing_in_candidate"]:
        why.append(f"{len(res['missing_in_candidate'])} reference request(s) have no candidate output")
    if control is None:
        why.append("no control run: equality with a reference that was never shown to reproduce itself is not evidence")
    if proposals is None:
        why.append("no proposal log: the verification invariants were not checked")
    if res["window_violations"]:
        verdict = "incorrect"
    elif why or (res["control"] and res["control"]["unstable"]):
        verdict = "inconclusive"
        if res["control"] and res["control"]["unstable"]:
            why.append(f"the control run differs from the reference on {len(res['control']['unstable'])} request(s): the reference does not reproduce itself")
    elif res["divergent"] or res["extra_in_candidate"]:
        verdict = "divergent"
    else:
        verdict = "equivalent"
    res["verdict"], res["reasons"], res["pass"] = verdict, why, verdict == "equivalent"
    return res
def _outputs(path: str | None) -> dict | None:
    if not path:
        return None
    f = pathlib.Path(path)
    if not f.is_file():
        return None
    d = json.loads(f.read_text())
    if isinstance(d, dict) and "requests" in d and isinstance(d["requests"], list):        # spec_bench_client bench.json
        return {r["id"]: r.get("completion_text") or r.get("text") or "" for r in d["requests"]}
    return {k: v if isinstance(v, str) else json.dumps(v) for k, v in d.items()}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--reference", required=True)
    c.add_argument("--candidate", required=True)
    c.add_argument("--control")
    c.add_argument("--proposals")
    c.add_argument("--json")
    a = ap.parse_args(argv)
    ref, cand, ctl = _outputs(a.reference), _outputs(a.candidate), _outputs(a.control)
    prop = pathlib.Path(a.proposals).read_text() if a.proposals and pathlib.Path(a.proposals).is_file() else None
    res = {"verdict": "inconclusive", "pass": False, "reasons": ["missing reference or candidate output file"]} if ref is None or cand is None else compare(ref, cand, ctl, prop)
    text = json.dumps(res, indent=1, sort_keys=True)
    if a.json:
        out = pathlib.Path(a.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n")
    print(text)
    return 0 if res["pass"] else 1
if __name__ == "__main__":
    sys.exit(main())

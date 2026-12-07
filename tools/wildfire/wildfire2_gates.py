#!/usr/bin/env python3
"""Gate helpers of the WILDFIRE II DFlash2 plans (CPU only; reads small files, starts nothing).
  wildfire2_gates.py write-c-verdict --requests REQ.json --compare CMP.json --repr R.json [R.json ...] --out FILE [--plan PLAN_ID]
        the Plan C verdict (proposal accounting): `proceed` only when dflash2_reconcile.py `requests` passed in v2 mode, `compare` passed and every loader check passed
  wildfire2_gates.py write-numerical --weights bf16|nvfp4 --replay REPLAY.json --scope TEXT --out FILE
        the numerical qualification of one drafter weight representation, from an independent NumPy replay (dflash2_oracle.py replay): `proceed` only for a `complete` replay with no earliest divergence
  wildfire2_gates.py d3-gate --equivalence EQ.json [EQ.json ...] --bench BENCH.json [BENCH.json ...]
        the first step of the optional 128K stage: exit 0 only when every shorter-context equivalence verdict is `equivalent` and every shorter-context bench has valid counts on every request, matched
        server done lines, and a clean server stop; else exit 5
  wildfire2_gates.py precondition --c-verdict FILE --numerical FILE --weights bf16|nvfp4 [--plan ID] [--c-plan PLAN_ID]
        the first step of Plans D1 and D2: exit 0 only when the Plan C verdict is `proceed` and the numerical qualification names THIS weight representation and is `proceed`; else exit 5
Exit 0 pass, 5 refused, 2 usage. Nothing here consumes or references the held F-03/F-04 authorizations or the F-02 verdict file."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import sys
EXIT_OK, EXIT_REFUSED, EXIT_USAGE = 0, 5, 2
C_SCHEMA, N_SCHEMA = "foxfire-wildfire2-c-verdict-v1", "foxfire-wildfire2-numerical-v1"
def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()
def decide_c(requests: dict, compare: dict, reprs: list[dict]) -> tuple[str, list[str]]:
    why = []
    if requests.get("mode") != "v2":
        why.append(f"requests reconciliation mode {requests.get('mode')!r}, not 'v2'")
    if not requests.get("pass"):
        why.append("per-request reconciliation did not pass: " + "; ".join((requests.get("reasons") or ["no reason recorded"])[:3]))
    if not compare.get("pass"):
        why.append("the drafter is not token-for-token identical with the identities off and on")
    if not reprs:
        why.append("no loader check supplied")
    for r in reprs:
        if r.get("verdict") != "pass":
            why.append(f"loader check want={r.get('want')}: {r.get('verdict')}")
    return ("proceed" if not why else "stop"), why
def decide_numerical(replay: dict) -> tuple[str, list[str]]:
    why = []
    if replay.get("status") != "complete":
        why.append(f"replay status {replay.get('status')!r}, not 'complete'")
    if replay.get("earliest_divergence") is not None:
        why.append(f"earliest divergence {replay.get('earliest_divergence')}")
    if not replay.get("calls"):
        why.append("the replay holds no call")
    return ("proceed" if not why else "stop"), why
def d3_gate(equivalence: list[dict], benches: list[dict]) -> list[str]:
    why = []
    if not equivalence or not benches:
        why.append("the 8K and 32K equivalence and bench files are all required")
    for i, e in enumerate(equivalence):
        if e.get("verdict") != "equivalent":
            why.append(f"equivalence file {i}: verdict {e.get('verdict')!r}")
    for i, b in enumerate(benches):
        reqs = b.get("requests") or []
        stop = b.get("server_stop") or {}
        if not reqs or not all(r.get("counts_valid") and r.get("done_matched") and not r.get("error") for r in reqs):
            why.append(f"bench file {i}: a request has invalid counts, no matched done line or an error")
        if stop.get("returncode") != 0 or stop.get("killed_after_grace"):
            why.append(f"bench file {i}: the server did not stop cleanly ({stop})")
    return why
def write(out: pathlib.Path, doc: dict) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
def precondition(c_path: pathlib.Path, n_path: pathlib.Path, weights: str, c_plan: str | None = None) -> tuple[bool, list[str]]:
    why = []
    for label, p, schema in (("Plan C verdict", c_path, C_SCHEMA), ("numerical qualification", n_path, N_SCHEMA)):
        if not p.is_file():
            why.append(f"{label} {p} is absent")
            continue
        try:
            d = json.loads(p.read_text())
        except ValueError:
            why.append(f"{label} {p} is not JSON")
            continue
        if d.get("schema") != schema:
            why.append(f"{label} {p} has schema {d.get('schema')!r}, expected {schema!r}")
        elif d.get("verdict") != "proceed":
            why.append(f"{label} {p} is `{d.get('verdict')}`: {'; '.join(d.get('reasons') or [])}")
        elif label.startswith("Plan C") and c_plan is not None and d.get("plan") != c_plan:
            why.append(f"the Plan C verdict {p} is for plan {d.get('plan')!r}, this plan requires the verdict of {c_plan!r} (an earlier or foreign verdict is not accepted)")
        elif label.startswith("numerical") and d.get("weights") != weights:
            why.append(f"the numerical qualification is for weights {d.get('weights')!r}, this plan runs {weights!r}")
    return not why, why
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("write-c-verdict")
    c.add_argument("--requests", required=True)
    c.add_argument("--compare", required=True)
    c.add_argument("--repr", nargs="+", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--plan")
    n = sub.add_parser("write-numerical")
    n.add_argument("--weights", required=True, choices=("bf16", "nvfp4"))
    n.add_argument("--replay", required=True)
    n.add_argument("--scope", required=True)
    n.add_argument("--out", required=True)
    g = sub.add_parser("d3-gate")
    g.add_argument("--equivalence", nargs="+", required=True)
    g.add_argument("--bench", nargs="+", required=True)
    p = sub.add_parser("precondition")
    p.add_argument("--c-verdict", required=True)
    p.add_argument("--numerical", required=True)
    p.add_argument("--weights", required=True, choices=("bf16", "nvfp4"))
    p.add_argument("--plan")
    p.add_argument("--c-plan")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "write-c-verdict":
            paths = [pathlib.Path(x) for x in [a.requests, a.compare, *a.repr]]
            docs = [json.loads(x.read_text()) for x in paths]
            verdict, why = decide_c(docs[0], docs[1], docs[2:])
            write(pathlib.Path(a.out), {"schema": C_SCHEMA, "gate": "WF2-C", **({"plan": a.plan} if a.plan else {}), "verdict": verdict, "reasons": why, "evidence_sha256": {str(x): sha(x) for x in paths}})
            print(f"Plan C verdict: {verdict}")
            return EXIT_OK
        if a.cmd == "write-numerical":
            rp = pathlib.Path(a.replay)
            verdict, why = decide_numerical(json.loads(rp.read_text()))
            write(pathlib.Path(a.out), {"schema": N_SCHEMA, "weights": a.weights, "scope": a.scope, "verdict": verdict, "reasons": why, "evidence_sha256": {str(rp): sha(rp)}})
            print(f"numerical qualification ({a.weights}): {verdict}")
            return EXIT_OK
        if a.cmd == "d3-gate":
            why = d3_gate([json.loads(pathlib.Path(x).read_text()) for x in a.equivalence], [json.loads(pathlib.Path(x).read_text()) for x in a.bench])
            for w in why:
                print("REFUSED:", w)
            return EXIT_OK if not why else EXIT_REFUSED
        ok, why = precondition(pathlib.Path(a.c_verdict), pathlib.Path(a.numerical), a.weights, a.c_plan)
    except (OSError, ValueError, KeyError) as e:
        print(f"wildfire2_gates: {e}", file=sys.stderr)
        return EXIT_USAGE
    for w in why:
        print("REFUSED:", w)
    return EXIT_OK if ok else EXIT_REFUSED
if __name__ == "__main__":
    sys.exit(main())

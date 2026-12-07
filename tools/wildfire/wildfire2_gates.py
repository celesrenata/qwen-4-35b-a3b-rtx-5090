#!/usr/bin/env python3
"""Gate helpers of the WILDFIRE II DFlash2 plans (CPU only; reads small files, starts nothing).
  wildfire2_gates.py write-c-verdict --requests REQ.json --compare CMP.json --repr R.json [R.json ...] --out FILE [--plan PLAN_ID]
        the Plan C verdict (proposal accounting): `proceed` only when dflash2_reconcile.py `requests` passed in v2 mode, `compare` passed and every loader check passed
  wildfire2_gates.py write-numerical --weights bf16|nvfp4 --replay REPLAY.json --scope TEXT --out FILE
        the numerical qualification of one drafter weight representation, from an independent NumPy replay (dflash2_oracle.py replay): `proceed` only for a `complete` replay with no earliest divergence
  wildfire2_gates.py d3-gate --equivalence EQ.json [EQ.json ...] --bench BENCH.json [BENCH.json ...]
        the first step of the optional 128K stage: exit 0 only when every shorter-context equivalence verdict is `equivalent` and every shorter-context bench has valid counts on every request, matched
        server done lines, and a clean server stop; else exit 5
  wildfire2_gates.py precondition --c-verdict FILE --numerical FILE --weights bf16|nvfp4 [--plan ID] [--c-plan PLAN_ID] [--provenance FILE --c-plan-sha256 SHA]
        the first step of Plans D1 and D2: exit 0 only when the Plan C verdict is `proceed` and the numerical qualification names THIS weight representation and is `proceed`; else exit 5.
        With --provenance (ASCENSION E1) the staged copies must be the files the staging record names, byte for byte, and the record's Plan C plan sha256 must be --c-plan-sha256
  wildfire2_gates.py stage-d1 --run-root DIR [--host-run-root PATH] --campaign-result FILE --host-frozen FILE --c-plan ID --numerical FILE --repo-root DIR --out-dir DIR
        ASCENSION E1: stage the GENUINE Plan C verdict and the BF16 numerical qualification for D1 with their provenance. Copies bytes (never writes a verdict), and only after checking: the
        verdict is `proceed` for --c-plan; the controller's campaign-result says that plan ran (`evidence_complete`) with the plan sha256 the host-frozen manifest names; every evidence file the
        verdict hashes is present in the run root with that hash; the numerical file is `proceed` for bf16 and its evidence hashes match the repository. Exit 0 staged, 5 refused, 2 usage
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
PROV_SCHEMA = "foxfire-d1-staging-provenance-v1"
STAGED_C, STAGED_N, STAGED_PROV = "wf2c-v2-verdict.json", "numerical-bf16.json", "d1-staging-provenance.json"
def _load(p: pathlib.Path, label: str, why: list[str]) -> dict | None:
    if not p.is_file():
        why.append(f"{label} {p} is absent")
        return None
    try:
        return json.loads(p.read_text())
    except ValueError:
        why.append(f"{label} {p} is not JSON")
        return None
def stage_d1(run_root: pathlib.Path, host_run_root: str, campaign_result: pathlib.Path, host_frozen: pathlib.Path, c_plan: str, numerical: pathlib.Path, repo_root: pathlib.Path,
             out_dir: pathlib.Path) -> tuple[bool, list[str], dict | None]:
    """Stage the genuine Plan C verdict of `c_plan` and the numerical qualification (copies, never rewritten) with a provenance record. Refuses on any doubt; writes nothing then."""
    why: list[str] = []
    src = run_root / "wf2c-verdict" / "verdict.json"
    v = _load(src, "Plan C verdict", why)
    cr = _load(campaign_result, "controller campaign result", why)
    hf = _load(host_frozen, "host-frozen manifest", why)
    n = _load(numerical, "numerical qualification", why)
    if why:
        return False, why, None
    if v.get("schema") != C_SCHEMA:
        why.append(f"the verdict has schema {v.get('schema')!r}, expected {C_SCHEMA!r} (an offline replay or another record is not a Plan C verdict)")
    if v.get("verdict") != "proceed":
        why.append(f"the Plan C verdict is `{v.get('verdict')}`: nothing to stage (a PROCEED is never manufactured)")
    if v.get("plan") != c_plan:
        why.append(f"the verdict names plan {v.get('plan')!r}, not {c_plan!r}")
    host_rec = [x for x in hf.get("plans") or [] if x.get("experiment_id") == c_plan]
    run_rec = [x for x in cr.get("plans") or [] if x.get("experiment_id") == c_plan]
    if len(host_rec) != 1 or not hf.get("host_frozen", True):
        why.append(f"the host-frozen manifest has {len(host_rec)} record(s) of {c_plan} (exactly one host-frozen record required)")
    if len(run_rec) != 1:
        why.append(f"the campaign result has {len(run_rec)} record(s) of {c_plan}")
    plan_sha = None
    if len(host_rec) == 1 and len(run_rec) == 1:
        plan_sha = host_rec[0].get("plan_sha256")
        if not plan_sha or run_rec[0].get("plan_sha256") != plan_sha:
            why.append(f"the plan that ran ({run_rec[0].get('plan_sha256')}) is not the host-frozen plan ({plan_sha})")
        if run_rec[0].get("status") != "evidence_complete" or run_rec[0].get("child_rc") != 0:
            why.append(f"the controller result of {c_plan} is {run_rec[0].get('status')!r} rc {run_rec[0].get('child_rc')!r}, not evidence_complete rc 0")
        if host_rec[0].get("run_root") and host_rec[0]["run_root"].rstrip("/") != host_run_root.rstrip("/"):
            why.append(f"the plan's run root is {host_rec[0]['run_root']}, the staged run root is {host_run_root}")
    ev = v.get("evidence_sha256") or {}
    if not ev:
        why.append("the verdict hashes no evidence file")
    for hp, h in sorted(ev.items()):
        if not hp.startswith(host_run_root.rstrip("/") + "/"):
            why.append(f"verdict evidence {hp} is outside the plan's run root {host_run_root}")
            continue
        lp = run_root / hp[len(host_run_root.rstrip("/")) + 1:]
        if not lp.is_file():
            why.append(f"verdict evidence {hp} is absent from the run root")
        elif sha(lp) != h:
            why.append(f"verdict evidence {hp} has sha256 {sha(lp)}, the verdict recorded {h}")
    if n.get("schema") != N_SCHEMA or n.get("verdict") != "proceed" or n.get("weights") != "bf16":
        why.append(f"the numerical qualification is {n.get('schema')!r} / {n.get('verdict')!r} / weights {n.get('weights')!r}, not a bf16 `proceed`")
    for rp, h in sorted((n.get("evidence_sha256") or {}).items()):
        q = repo_root / rp
        if not q.is_file() or sha(q) != h:
            why.append(f"numerical evidence {rp} is absent or differs from the recorded sha256 {h}")
    if not (n.get("evidence_sha256") or {}):
        why.append("the numerical qualification hashes no evidence")
    if why:
        return False, why, None
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = {STAGED_C: src, STAGED_N: numerical}
    for name in (STAGED_C, STAGED_N, STAGED_PROV):
        if (out_dir / name).exists():
            return False, [f"{out_dir / name} exists: staging is append-only (choose a new directory)"], None
    for name, from_ in targets.items():
        (out_dir / name).write_bytes(from_.read_bytes())
    prov = {"schema": PROV_SCHEMA, "c_plan": c_plan, "c_plan_sha256": plan_sha, "host_run_root": host_run_root,
            "c_verdict": {"source": f"{host_run_root.rstrip('/')}/wf2c-verdict/verdict.json", "source_sha256": sha(src), "staged": STAGED_C, "staged_sha256": sha(out_dir / STAGED_C),
                          "evidence_sha256_verified": dict(sorted(ev.items()))},
            "campaign_result": {"sha256": sha(campaign_result), "status": run_rec[0]["status"], "child_rc": run_rec[0]["child_rc"], "duration_s": run_rec[0].get("duration_s")},
            "host_frozen_manifest_sha256": sha(host_frozen),
            "numerical": {"source": str(numerical), "source_sha256": sha(numerical), "staged": STAGED_N, "staged_sha256": sha(out_dir / STAGED_N), "weights": n["weights"], "scope": n.get("scope"),
                          "evidence_sha256_verified": n.get("evidence_sha256")},
            "note": "copies only: the verdict and the numerical file are the bytes of their sources; nothing here decides or writes a verdict"}
    write(out_dir / STAGED_PROV, prov)
    return True, [], prov
def precondition(c_path: pathlib.Path, n_path: pathlib.Path, weights: str, c_plan: str | None = None, provenance: pathlib.Path | None = None,
                 c_plan_sha256: str | None = None) -> tuple[bool, list[str]]:
    why = []
    if provenance is not None:
        pv = _load(provenance, "staging provenance", why)
        if pv is not None:
            if pv.get("schema") != PROV_SCHEMA:
                why.append(f"staging provenance {provenance} has schema {pv.get('schema')!r}")
            else:
                if c_plan is not None and pv.get("c_plan") != c_plan:
                    why.append(f"the staging record is for plan {pv.get('c_plan')!r}, this plan requires {c_plan!r}")
                if not c_plan_sha256 or pv.get("c_plan_sha256") != c_plan_sha256:
                    why.append(f"the staged verdict comes from plan sha256 {pv.get('c_plan_sha256')}, this plan requires the host-frozen Plan C identity {c_plan_sha256}")
                for label, p, rec in (("Plan C verdict", c_path, pv.get("c_verdict") or {}), ("numerical qualification", n_path, pv.get("numerical") or {})):
                    if p.is_file() and sha(p) != rec.get("staged_sha256"):
                        why.append(f"the {label} {p} (sha256 {sha(p)}) is not the staged copy {rec.get('staged_sha256')} of {rec.get('source')}")
    elif c_plan_sha256 is not None:
        why.append("a Plan C plan sha256 is required but no staging provenance was given: the verdict's origin cannot be checked")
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
    p.add_argument("--provenance")
    p.add_argument("--c-plan-sha256")
    st = sub.add_parser("stage-d1")
    for f in ("--run-root", "--campaign-result", "--host-frozen", "--c-plan", "--numerical", "--repo-root", "--out-dir"):
        st.add_argument(f, required=True)
    st.add_argument("--host-run-root")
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
        if a.cmd == "stage-d1":
            ok, why, _ = stage_d1(pathlib.Path(a.run_root), a.host_run_root or a.run_root, pathlib.Path(a.campaign_result), pathlib.Path(a.host_frozen), a.c_plan, pathlib.Path(a.numerical),
                                  pathlib.Path(a.repo_root), pathlib.Path(a.out_dir))
            for w in why:
                print("REFUSED:", w)
            print("staged" if ok else "not staged")
            return EXIT_OK if ok else EXIT_REFUSED
        ok, why = precondition(pathlib.Path(a.c_verdict), pathlib.Path(a.numerical), a.weights, a.c_plan,
                               pathlib.Path(a.provenance) if a.provenance else None, a.c_plan_sha256)
    except (OSError, ValueError, KeyError) as e:
        print(f"wildfire2_gates: {e}", file=sys.stderr)
        return EXIT_USAGE
    for w in why:
        print("REFUSED:", w)
    return EXIT_OK if ok else EXIT_REFUSED
if __name__ == "__main__":
    sys.exit(main())

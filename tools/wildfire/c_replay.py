#!/usr/bin/env python3
"""Offline replay of the WILDFIRE II Plan C evidence through reconciler v3 (CPU only, read-only on the evidence).
  c_replay.py --run <results/wildfire2-c-r1/raw/run> --manifest <MANIFEST.sha256> --json OUT
Every established figure is recomputed from the files and checked; a replay is never a formal PROCEED."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import dflash2_reconcile as rc

ESTABLISHED = {"delivered": 844, "wrapup_tokens": 16, "windows": 191, "decisions": 186, "accepted": 645, "offered": 719,
               "raw_acceptance_pct": 89.7, "kept_adjusted_pct": 88.6, "tasks": "3/3", "requests": 3}


def manifest_ok(raw: pathlib.Path, manifest: pathlib.Path) -> dict:
    bad, n = [], 0
    for line in manifest.read_text().splitlines():
        if not line.strip():
            continue
        h, p = line.split(None, 1)
        p = p.strip().lstrip("*")
        n += 1
        f = raw / p
        if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != h:
            bad.append(p)
    return {"files": n, "mismatched": bad, "ok": not bad and n > 0}


def replay(run: pathlib.Path, manifest: pathlib.Path | None = None) -> dict:
    on, off = run / "wf2c-ids-on-upw2", run / "wf2c-ids-off-upw2"
    rep = json.loads((on / "report.json").read_text())
    req = rc.reconcile_requests((on / "proposals.jsonl").read_text(), rep, (on / "server.stdout").read_text(), (on / "reasons.jsonl").read_text())
    cmp_ = rc.compare_runs((off / "proposals.jsonl").read_text(), (on / "proposals.jsonl").read_text())
    t = req["totals"]
    rq = req["requests"]
    out_same = json.loads((on / "outputs.json").read_text()) == json.loads((off / "outputs.json").read_text())
    recs = [json.loads(line) for line in (on / "proposals.jsonl").read_text().splitlines() if line.strip()]
    ids = [r["window"] for r in recs if "window" in r and "ev" not in r]
    kept_adj = sum(r["accepted_kept"] for r in rq.values())
    got = {"requests": len(rq), "delivered": t["delivered_client"], "wrapup_tokens": t["injected"], "windows": t["windows"],
           "decisions": req["log"]["window_decision_records"], "accepted": t["accepted"], "offered": t["offered"],
           "raw_acceptance_pct": round(100 * t["accepted"] / t["offered"], 1), "kept_adjusted_pct": round(100 * kept_adj / t["offered"], 1),
           "tasks": f"{rep['grade']['passed']}/{rep['grade']['n']}"}
    checks = {
        "reconciler_pass_every_request": bool(req["pass"]) and all(r["pass"] for r in rq.values()),
        "client_server_model_equal_per_request": all(r["delivered_client"] == r["delivered_server"] == r["delivered_model"] for r in rq.values()),
        "delivered_sum_matches_totals": sum(r["delivered_client"] for r in rq.values()) == t["delivered_client"],
        "windows_contiguous": ids == list(range(len(ids))),
        "identity_off_on_windows_identical": bool(cmp_["pass"]) and bool(cmp_["identical"]),
        "identity_off_on_outputs_identical": out_same,
    }
    for k, v in ESTABLISHED.items():
        checks[f"figure_{k}"] = got[k] == v
    m = None
    if manifest is not None:
        m = manifest_ok(run.parent, manifest)
        checks["evidence_manifest_verified"] = m["ok"]
    keys = ("client_name", "delivered_client", "delivered_server", "delivered_model", "injected", "truncation", "windows", "accepted", "offered", "accepted_kept")
    ok = all(checks.values())
    return {"kind": "plan-c-offline-replay", "reconcile_version": req["reconcile_version"], "figures": got, "established": ESTABLISHED,
            "checks": checks, "all_checks_pass": ok, "manifest": m,
            "per_request": {k: {x: r[x] for x in keys} for k, r in rq.items()},
            "direct_decode_fallback_windows": t["direct_decode_fallback_windows"], "prefill_windows": t["prefill_windows"],
            "verdict": "OFFLINE_RECONCILED_NOT_PROCEED" if ok else "OFFLINE_REPLAY_FAILED",
            "original_verdict": {"preserved": True, "gate": "wf2c-requests rc 1 (reconciler v2)", "file": "results/wildfire2-c-r1/analysis/c_reconcile.json"},
            "limitations": ["one run, three requests, one engine build; the replay is not a PROCEED",
                            "the engine was not rerun; log field fidelity under v3 is checked on this log only",
                            "identity on/off equality is from one pair of arms on three greedy tasks",
                            "the formal PROCEED needs the corrected Plan C GPU rerun"],
            "smallest_gpu_rerun": "re-execute the existing C cell set once (ids-on and ids-off UPW2 arms, 3 greedy coding tasks, repr/prov checks) with reconciler v3 in wf2c-requests; no engine rebuild, no extra cells"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--manifest")
    ap.add_argument("--json", required=True)
    a = ap.parse_args(argv)
    r = replay(pathlib.Path(a.run), pathlib.Path(a.manifest) if a.manifest else None)
    pathlib.Path(a.json).write_text(json.dumps(r, indent=1, sort_keys=True) + "\n")
    for k, v in r["checks"].items():
        print(("ok   " if v else "FAIL ") + k)
    print(r["verdict"])
    return 0 if r["all_checks_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""FOXFIRE FLIGHTCHECK: read-only audit of an execution ledger copy (never writes a ledger).
  ledger_audit.py LEDGER [--prefix-of FILE ...] [--prefix-check FILE ...] [--local FILE] [--host-manifests DIR] [--out JSON]
Parses the `## Entry` blocks, then checks the append history: timestamps never go backwards, every consumption names one earlier scoped authorization (auth_id, step, experiment, plan hash),
no authorization is consumed twice, no consumption exists without an authorization. Reports the Campaign H (`gpu:h-0N-*`) and WILDFIRE II (`gpu:wf2-*`) authorization and consumption records, the
unconsumed authorizations, whether LEDGER extends each --prefix-check file byte for byte (older snapshots), and how a separate --local ledger relates (shared entries, entries only in one of them).
With --host-manifests every WILDFIRE II authorization's plan hash is compared with the host manifest plan hash of the same experiment id."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import re
import sys

HEAD = re.compile(r"^## Entry (\S+) \((\w+)\)$")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def parse(raw: bytes) -> list[dict]:
    out = []
    for block in re.split(r"\n(?=## Entry )", raw.decode("utf-8")):
        first = block.split("\n", 1)[0]
        m = HEAD.match(first)
        if not m:
            continue
        j = re.search(r"```json\n(.*?)\n```", block, re.S)
        if not j:
            raise ValueError(f"entry {first!r} has no json block")
        e = json.loads(j.group(1))
        out.append({"heading_ts": m.group(1), "heading_kind": m.group(2), "entry": e, "canon": json.dumps(e, sort_keys=True)})
    return out


def audit(entries: list[dict]) -> dict:
    problems: list[str] = []
    auths: dict[str, dict] = {}
    by_key: dict[tuple, dict] = {}
    consumed: dict[str, str] = {}
    last_ts = ""
    scoped, cons_n = 0, 0
    for i, w in enumerate(entries):
        e = w["entry"]
        ts = e.get("timestamp", w["heading_ts"])
        if ts != w["heading_ts"] or e.get("kind", w["heading_kind"]) != w["heading_kind"]:
            problems.append(f"entry {i}: heading {w['heading_ts']} ({w['heading_kind']}) differs from its body")
        if ts < last_ts:
            problems.append(f"entry {i}: timestamp {ts} is before the previous {last_ts}")
        last_ts = max(last_ts, ts)
        kind = e.get("kind", w["heading_kind"])
        if kind == "authorization" and e.get("single_use"):
            scoped += 1
            aid = e["auth_id"]
            if aid in auths:
                problems.append(f"entry {i}: duplicate auth_id {aid}")
            auths[aid] = {"index": i, **{k: e[k] for k in ("timestamp", "step", "experiment_id", "plan_sha256", "approved_by")}}
            by_key[(e["timestamp"], e["plan_sha256"])] = auths[aid]
        elif kind == "consumption":
            cons_n += 1
            a = auths.get(e.get("authorization_id")) or by_key.get((e.get("authorization_timestamp"), e.get("plan_sha256")))
            if a is None:
                problems.append(f"entry {i}: consumption of {e.get('authorization_id')} has no earlier authorization")
                continue
            aid = e.get("authorization_id") or f"{a['timestamp']}/{a['plan_sha256']}"
            for k in ("step", "experiment_id", "plan_sha256"):
                if e.get(k) != a[k]:
                    problems.append(f"entry {i}: consumption {k} {e.get(k)!r} differs from its authorization {a[k]!r}")
            if aid in consumed:
                problems.append(f"entry {i}: authorization {aid} consumed twice (first at {consumed[aid]})")
            consumed[aid] = e["timestamp"]
    unconsumed = [{"auth_id": a, **{k: v[k] for k in ("timestamp", "step", "plan_sha256")}} for a, v in auths.items() if a not in consumed]
    return {"entries": len(entries), "scoped_authorizations": scoped, "consumptions": cons_n, "consumed_authorizations": len(consumed), "unconsumed": unconsumed,
            "problems": problems, "last_timestamp": last_ts, "auths": auths, "consumed": consumed}


def campaign_records(entries: list[dict], auths: dict, consumed: dict, pattern: str) -> list[dict]:
    rx = re.compile(pattern)
    rows = []
    for aid, a in auths.items():
        if rx.fullmatch(a["step"]):
            runs = [w["entry"] for w in entries[a["index"] + 1:] if w["entry"].get("kind") == "run"]
            rows.append({"step": a["step"], "auth_id": aid, "plan_sha256": a["plan_sha256"], "authorized_at": a["timestamp"], "consumed_at": consumed.get(aid),
                         "approved_by": a["approved_by"]})
    return rows


def run_after_consumption(entries: list[dict], consumed_at: str | None) -> dict | None:
    """The run entry appended right after a consumption (the executor appends consumption then its run record)."""
    if consumed_at is None:
        return None
    for w in entries:
        e = w["entry"]
        if e.get("kind") == "run" and e["timestamp"] >= consumed_at:
            return {"timestamp": e["timestamp"], "outcome": e.get("outcome"), "command": str(e.get("command"))[:80]}
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ledger")
    ap.add_argument("--prefix-check", nargs="*", default=[], help="older ledger snapshots the ledger must extend byte for byte")
    ap.add_argument("--local", help="a separate local ledger to relate (never modified)")
    ap.add_argument("--host-manifests", help="directory with wf2-*-host-frozen-plans.json")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    raw = pathlib.Path(a.ledger).read_bytes()
    entries = parse(raw)
    res = audit(entries)
    auths, consumed = res.pop("auths"), res.pop("consumed")
    rec = {"schema": "foxfire-ledger-audit/1", "sha256": sha256_bytes(raw), "bytes": len(raw), "lines": raw.count(b"\n"), **res}
    rec["campaign_h"] = campaign_records(entries, auths, consumed, r"gpu:h-0\d-.*")
    for r in rec["campaign_h"]:
        r["run_after"] = run_after_consumption(entries, r["consumed_at"])
    wf = campaign_records(entries, auths, consumed, r"gpu:wf2-.*")
    rec["wildfire2"] = wf
    for r in wf:
        r["run_after"] = run_after_consumption(entries, r["consumed_at"])
    rec["wildfire2_unconsumed_steps"] = sorted({r["step"] for r in wf if r["consumed_at"] is None})
    if a.host_manifests:
        plans = {}
        for f in sorted(pathlib.Path(a.host_manifests).glob("wf2-*-host-frozen-plans.json")):
            for p in json.loads(f.read_text())["plans"]:
                plans[p["experiment_id"]] = p["plan_sha256"]
        rec["wildfire2_plan_hash_matches_host_manifest"] = {r["step"]: plans.get(r["step"].removeprefix("gpu:")) == r["plan_sha256"] for r in wf}
    rec["extends"] = {}
    for p in a.prefix_check:
        old = pathlib.Path(p).read_bytes()
        rec["extends"][pathlib.Path(p).name] = {"sha256": sha256_bytes(old), "bytes": len(old), "ledger_extends_it_byte_for_byte": raw.startswith(old)}
    if a.local:
        lraw = pathlib.Path(a.local).read_bytes()
        lent = parse(lraw)
        hs, ls = {w["canon"] for w in entries}, {w["canon"] for w in lent}
        common = 0
        for x, y in zip(raw, lraw):
            if x != y:
                break
            common += 1
        rec["local_ledger"] = {"sha256": sha256_bytes(lraw), "bytes": len(lraw), "entries": len(lent), "common_byte_prefix": common, "entries_in_both": len(hs & ls),
                               "entries_only_in_local": len(ls - hs), "entries_only_in_host": len(hs - ls), "local_audit_problems": audit(lent)["problems"],
                               "treated_as": "separate; not merged, not rewritten, not an execution authority"}
    text = json.dumps(rec, indent=1, sort_keys=True) + "\n"
    if a.out:
        pathlib.Path(a.out).write_text(text)
    else:
        sys.stdout.write(text)
    return 1 if rec["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())

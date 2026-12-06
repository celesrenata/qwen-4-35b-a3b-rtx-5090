#!/usr/bin/env python3
"""H-02 reconciliation of one natural DFlash 2 run (CPU only; reads files, starts nothing):
  dflash2_reconcile.py check --draft-log LOG --report report.json [--stdout server.stdout] [--proposals proposals.jsonl] [--reasons reasons.jsonl] [--json OUT]
The identities it checks come from the engine's own per-window draft log (`W <T> <accepted> <from_lookup> <pre_ms> <window_ms> <post_ms> ...`, one line per verifier window):
  offered   = sum(T - 1)        draft tokens put in a window (proposals the verifier consumed)
  accepted  = sum(accepted)     drafts the verifier kept
  committed = accepted + windows  every window commits its accepted drafts plus one token of its own
  delivered = sum(usage.completion_tokens) over the requests (the client's count; the server's `tg=` of every done line must equal it)
  EOS truncation = committed - delivered: tokens a window committed past the end of a request (EOS or the token budget); it is never negative and never larger than
  sum over requests of (widest window - 1), because only the last window of a request can overshoot, by at most T - 1 tokens.
Prompt lookup: the third column of every window must be 0 (a lookup window is not a natural DFlash 2 window), and the proposal log, when it has records, may name only the
`dflash2` source and no corrupted proposal. The log has no per-request markers, so the reconciliation is over the whole run; the surplus is not attributed to a request or to a window.
Exit 0 `pass`, 1 `fail` (reasons listed). Only the draft log and the report are required; a missing optional file is reported, not failed."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import spec_counters as sc  # noqa: E402


def parse_windows(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        p = line.split()
        if len(p) >= 7 and p[0] == "W":
            out.append({"T": int(p[1]), "accepted": int(p[2]), "from_lookup": int(p[3])})
    return out


def _requests(report: dict) -> dict:
    return report.get("requests") or {}


def reconcile(draft_log: str, report: dict, stdout: str | None = None, proposals: str | None = None, reasons: str | None = None) -> dict:
    w = parse_windows(draft_log)
    res: dict = {"windows": len(w), "windows_wider_than_1": sum(1 for x in w if x["T"] > 1)}
    offered, accepted = sum(x["T"] - 1 for x in w), sum(x["accepted"] for x in w)
    committed = accepted + len(w)
    reqs = _requests(report)
    delivered = sum(int((r.get("usage") or {}).get("completion_tokens") or 0) for r in reqs.values())
    finish = {k: r.get("finish_reason") for k, r in reqs.items()}
    max_t = max((x["T"] for x in w), default=0)
    bound = len(reqs) * max(0, max_t - 1)
    res.update(offered=offered, accepted=accepted, committed=committed, delivered=delivered, requests=len(reqs), finish_reasons=finish, widest_window=max_t,
               acceptance=(accepted / offered) if offered else None, eos_truncation=committed - delivered, eos_truncation_bound=bound,
               lookup_windows=sum(1 for x in w if x["from_lookup"]), lookup_accepted=sum(x["accepted"] for x in w if x["from_lookup"]),
               drafter_windows=sum(1 for x in w if not x["from_lookup"]), drafter_offered=sum(x["T"] - 1 for x in w if not x["from_lookup"]),
               drafter_accepted=sum(x["accepted"] for x in w if not x["from_lookup"]))
    why: list[str] = []
    if not w:
        why.append("the draft log has no window line")
    if offered <= 0:
        why.append("no draft token was offered: there is no natural proposal to reconcile")
    if accepted > offered:
        why.append(f"accepted {accepted} > offered {offered}")
    if res["lookup_windows"]:
        why.append(f"{res['lookup_windows']} window(s) came from prompt lookup (third column 1): not natural DFlash 2 windows")
    if not reqs:
        why.append("report.json has no request")
    if reqs and not (0 <= res["eos_truncation"] <= bound):
        why.append(f"committed {committed} - delivered {delivered} = {res['eos_truncation']} is outside 0..{bound} (the most the last windows can overshoot)")
    if stdout is not None:
        tg = [d["generated"] for d in (sc.parse_server_done_line(x) for x in stdout.splitlines()) if d]
        res["server_done_lines"] = len(tg)
        res["server_tg_total"] = sum(tg)
        if tg and sum(tg) != delivered:
            why.append(f"server done lines deliver {sum(tg)} tokens, the client counted {delivered}")
        if len(tg) != len(reqs):
            why.append(f"{len(tg)} server done lines for {len(reqs)} requests")
    else:
        res["server_done_lines"] = None
    if proposals is not None:
        recs = [json.loads(x) for x in proposals.splitlines() if x.strip()]
        srcs = sorted({r.get("source") for r in recs})
        res["proposal_log"] = {"records": len(recs), "sources": srcs, "corrupted": sum(1 for r in recs if r.get("corrupted")),
                               "windows_with_proposals": sum(1 for r in recs if r.get("proposals")),
                               "accepted": sum(int(r.get("accepted") or 0) for r in recs), "committed": sum(len(r.get("committed") or []) for r in recs)}
        if any(s != "dflash2" for s in srcs):
            why.append(f"proposal log names source(s) {srcs}: only dflash2 windows are natural DFlash 2 evidence")
        if res["proposal_log"]["corrupted"]:
            why.append("proposal log holds corrupted proposals")
        res["proposal_log"]["equals_draft_log"] = recs and res["proposal_log"]["accepted"] == accepted and res["proposal_log"]["committed"] == committed
    if reasons is not None:
        res["reasons_records"] = len([x for x in reasons.splitlines() if x.strip()])
    res["pass"] = not why
    res["reasons"] = why
    res["note"] = ("the surplus is the tokens committed past EOS or the token budget; the log has no per-request marker, so it is not attributed to a window and the accepted drafts "
                   "cut by it are not separated from the kept ones")
    return res


def _read(p: str | None) -> str | None:
    if not p:
        return None
    f = pathlib.Path(p)
    return f.read_text(errors="replace") if f.is_file() else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--draft-log", required=True)
    c.add_argument("--report", required=True)
    c.add_argument("--stdout")
    c.add_argument("--proposals")
    c.add_argument("--reasons")
    c.add_argument("--json")
    a = ap.parse_args(argv)
    dl, rp = _read(a.draft_log), _read(a.report)
    if dl is None or rp is None:
        res = {"pass": False, "reasons": [f"missing input: {'draft log' if dl is None else 'report.json'}"]}
    else:
        res = reconcile(dl, json.loads(rp), _read(a.stdout), _read(a.proposals), _read(a.reasons))
    text = json.dumps(res, indent=1, sort_keys=True)
    if a.json:
        out = pathlib.Path(a.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n")
    print(text)
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

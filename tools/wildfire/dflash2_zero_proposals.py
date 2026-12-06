#!/usr/bin/env python3
"""DFlash 2 zero-proposal investigation (CPU only). G-01 loaded the BF16 drafter and dispatched the first draft but its proposal log held one window
with no proposals. This tool states from the run's own files what the drafter did, reads the engine sources for why the log was empty, joins the
engine's reasons log (patch 0016) with the proposal log, and decides PROCEED / REPAIR / INCONCLUSIVE.
  dflash2_zero_proposals.py g01 --run DIR [--source work/upstream/basalt] [--patches patches/basalt] [--json OUT]
  dflash2_zero_proposals.py natural --proposals FILE [--reasons FILE] [--min-windows 3] [--json OUT]
  dflash2_zero_proposals.py decide --natural JSON [--dump-replay JSON] [--residency JSON] [--engine-started] [--json OUT]
Natural window: source `dflash2`, not corrupted, T > 1, T - 1 proposals, T verifier rows (target_rows), committed = accepted + 1 ids. Windows from the
prompt-lookup drafter, teacher-forced or oracle windows and placeholder windows are not natural and are never counted. Nothing here forces a proposal.
"""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import spec_counters as sc  # noqa: E402

MIN_NATURAL = 3


def is_natural(r: dict) -> tuple[bool, str]:
    """(natural, why not) for one proposal-log record."""
    if r.get("source") != "dflash2":
        return False, f"source {r.get('source')}"
    if r.get("corrupted"):
        return False, "corrupted"
    T = r.get("T", 1)
    if T <= 1 or not r.get("proposals"):
        return False, "no proposals (T = 1)"
    if len(r["proposals"]) != T - 1:
        return False, "proposals != T - 1"
    if len(r.get("target_rows", [])) != T:
        return False, "no verifier row for every window row"
    if len(r.get("committed", [])) != r.get("accepted", -2) + 1:
        return False, "committed != accepted + 1"
    return True, ""


def natural_windows(records: list[dict]) -> dict:
    nat, rejected = [], {}
    for r in records:
        ok, why = is_natural(r)
        if ok:
            nat.append(r)
        else:
            rejected[why] = rejected.get(why, 0) + 1
    return {"records": len(records), "natural": len(nat), "rejected": rejected, "offered": sum(r["T"] - 1 for r in nat), "accepted": sum(r["accepted"] for r in nat),
            "consumed_rows": sum(len(r["target_rows"]) for r in nat), "windows": [{"window": r["window"], "session": r["session"], "pos": r["pos"], "T": r["T"],
                                                                                    "accepted": r["accepted"]} for r in nat]}


def load_jsonl(path) -> list[dict]:
    p = pathlib.Path(path)
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def reasons_summary(records: list[dict]) -> dict:
    """The engine's reasons log (BASALT_QWEN4_DFLASH2_REASONS): verdicts per window decision, the drafter's calls and what they saw."""
    dec = [r for r in records if r.get("ev") == "window_decision"]
    calls = [r for r in records if r.get("ev") == "draft_call"]
    takes = [r for r in records if r.get("ev") == "drafts"]
    skipped = [r for r in records if r.get("ev") == "draft_skipped"]
    by: dict[str, int] = {}
    for d in dec:
        by[d["reason"]] = by.get(d["reason"], 0) + 1
    conf = [c for t in takes for c in t["conf"]]
    return {"decisions": len(dec), "by_reason": dict(sorted(by.items())), "submitted_windows": sum(1 for d in dec if d["submitted"] > 0),
            "early_terminated": sum(1 for d in dec if d["early_terminated"]), "draft_calls": len(calls), "draft_skipped": len(skipped),
            "history_rows_at_first_call": calls[0]["history_rows"] if calls else None, "history_short_calls": sum(1 for c in calls if c["history_short"]),
            "conf_first_draft": [t["conf"][0] for t in takes if t["conf"]][:16], "conf_min": min(conf) if conf else None, "conf_max": max(conf) if conf else None,
            "truncated_by_max_n": sum(1 for t in takes if t["truncated_by_max_n"])}


def source_sites(source: pathlib.Path | None, patches: pathlib.Path | None) -> dict:
    """H1 from the code: which window sites write a `W` line and which write a proposal record. Read from the pinned tree (plus the 0013 patch text, which is
    what the G-01 engine had) and, when present, from 0016."""
    out: dict = {}
    if source and (source / "src/program/serve/batch_round.cpp").exists():
        br = (source / "src/program/serve/batch_round.cpp").read_text()
        out["pin_batch_round_writes_W_line"] = bool(re.search(r'"W %d %d %d', br))
        out["pin_batch_round_calls_proposal_record"] = "proposal_record" in br
    if patches and (patches / "0013-qwen4exp-proposal-log.patch").exists():
        p13 = (patches / "0013-qwen4exp-proposal-log.patch").read_text()
        files = re.findall(r"^\+\+\+ b/(\S+)", p13, re.M)
        out["0013_call_sites"] = [f for f in files if re.search(r"^\+.*(?<!\w)proposal_record\(", _hunk(p13, f), re.M)]
        out["0013_touches_batch_round"] = "src/program/serve/batch_round.cpp" in files
    if patches and (patches / "0016-qwen4exp-dflash2-reasons-and-batched-proposal-log.patch").exists():
        p16 = (patches / "0016-qwen4exp-dflash2-reasons-and-batched-proposal-log.patch").read_text()
        out["0016_adds_batch_round_proposal_record"] = bool(re.search(r"^\+.*r\.window = plog\.next_window\(\)", p16, re.M))
    out["H1_supported_by_source"] = bool(out.get("pin_batch_round_writes_W_line") and out.get("pin_batch_round_calls_proposal_record") is False and
                                         not out.get("0013_touches_batch_round", True))
    return out


def _hunk(text: str, f: str) -> str:
    m = re.search(r"^\+\+\+ b/" + re.escape(f) + r"\n(.*?)(?=^diff --git|\Z)", text, re.M | re.S)
    return m.group(1) if m else ""


def g01(run: pathlib.Path, source: pathlib.Path | None = None, patches: pathlib.Path | None = None) -> dict:
    draft_p = next(iter(sorted(run.glob("*.draft.log"))), None)
    draft = sc.parse_draft_log(draft_p.read_text()) if draft_p else {"windows": 0}
    props = load_jsonl(run / "proposals.jsonl")
    done = sc.parse_done_lines((run / "server.stdout").read_text()) if (run / "server.stdout").exists() else []
    nat = natural_windows(props)
    res: dict = {"run": str(run), "draft_log_windows": draft["windows"], "draft_log_drafter_windows": draft.get("drafter", {}).get("windows"),
                 "draft_log_drafts_offered": draft.get("drafter", {}).get("drafts_offered"), "draft_log_drafts_accepted": draft.get("drafter", {}).get("drafts_accepted"),
                 "width_hist": draft.get("width_hist"), "proposal_records": len(props), "proposal_record_T": [r["T"] for r in props],
                 "proposal_record_sources": sorted({r["source"] for r in props}), "natural": nat, "server_done": done}
    wide = sum(1 for k, v in (draft.get("width_hist") or {}).items() if int(k) > 1 for _ in range(v))
    res["draft_windows_wider_than_1"] = wide
    res["source_sites"] = source_sites(source, patches)
    res["verifier_consumption_evidenced"] = nat["natural"] >= MIN_NATURAL
    res["what_the_draft_log_does_not_prove"] = ("W lines carry window width, accepted count and chances, not token ids: they show the drafter ran and its drafts were "
                                                "verified, but they are not proposal-and-verifier-row evidence, and no window is counted natural from them")
    indicated = wide >= 1 and (res["draft_log_drafts_accepted"] or 0) > 0
    res["drafting_indicated_by_draft_log"] = indicated
    res["verdict"] = "REPAIR" if indicated and nat["natural"] < MIN_NATURAL else ("PROCEED" if nat["natural"] >= MIN_NATURAL else "INCONCLUSIVE")
    res["verdict_reason"] = ("the draft log and the server line show drafting (windows wider than 1 with accepted drafts) while the proposal log holds "
                             f"{len(props)} record(s) and {nat['natural']} natural window(s): the proposal log did not cover the windows the batch rounds ran "
                             "(source-derived, batch_round.cpp writes the W line and never calls proposal_record); REPAIR = log coverage plus a natural-window run, "
                             "not a drafter defect") if res["verdict"] == "REPAIR" else "see natural"
    return res


def summarize_replay(replay: dict) -> dict:
    """dflash2_oracle.py replay's JSON in the shape `decide` reads: its status, the earliest stage over tolerance, and whether the oracle's first proposal on any
    candidate feature definition matched the verifier's row for every call that has target rows attached (None when no call had them: not a disagreement)."""
    calls = replay.get("calls") or []
    with_defs = [c for c in calls if c.get("defs")]
    eq = None
    if with_defs:
        eq = all(any(d.get("first_matches") for d in c["defs"].values()) for c in with_defs)
    return {"status": replay.get("status", "no_evidence"), "earliest_divergence": replay.get("earliest_divergence"), "first_proposals_equal": eq,
            "tolerance": replay.get("tolerance"), "calls": len(calls)}
def opportunity(reasons: dict, workload: dict, generated: list[int] | None = None) -> dict:
    """Whether the run gave the drafter enough chances for its natural-window count to mean something (the workload's `opportunity_floor`)."""
    f = workload["opportunity_floor"]
    why = []
    if reasons.get("draft_calls", 0) < f["min_draft_calls"]:
        why.append(f"{reasons.get('draft_calls', 0)} draft calls, at least {f['min_draft_calls']} required")
    first = reasons.get("history_rows_at_first_call")
    if first is None or first < f["min_history_rows_at_first_call"]:
        why.append(f"feature history at the first call {first}, at least {f['min_history_rows_at_first_call']} rows required")
    if generated is not None and any(g < f["min_generated_tokens_per_request"] for g in generated):
        why.append(f"a request generated fewer than {f['min_generated_tokens_per_request']} tokens: {generated}")
    return {"pass": not why, "why": why}
def decide(natural: dict, dump_replay: dict | None, residency: dict | None, engine_started: bool, min_windows: int = MIN_NATURAL, tol: float = 2.0 ** -7) -> dict:
    """PROCEED: the engine started with the verification tier resident, >= `min_windows` natural windows with verifier consumption, and the first-draft dump
    replayed by the independent NumPy oracle `complete` with every stage within tolerance and the first proposals equal.
    REPAIR: the engine ran and produced evidence that shows a defect in the engine, the gate or the logs (an oracle stage over tolerance, proposals that
    differ from the oracle's, or drafting indicated with fewer than `min_windows` natural windows and a reason log naming a cause the code controls).
    INCONCLUSIVE: evidence is missing or does not decide (engine did not start, residency not verified, dump absent or partial, too few windows with no reason)."""
    why: list[str] = []
    if not engine_started:
        return {"decision": "INCONCLUSIVE", "why": ["the engine did not start: nothing was measured"]}
    if not residency or not residency.get("pass"):
        return {"decision": "INCONCLUSIVE", "why": ["expert residency not verified (engine lines `expert cache N slots`, `pre-filled N of N slots`, `100% VRAM resident` required)"]}
    n = natural.get("natural", 0)
    reasons = natural.get("reasons") or {}
    rep = dump_replay or {}
    status = rep.get("status", "no_evidence")
    stage_bad = bool(rep.get("earliest_divergence")) or (rep.get("worst_stage_error") is not None and rep["worst_stage_error"] > tol)
    if status == "complete" and (stage_bad or rep.get("first_proposals_equal") is False):
        return {"decision": "REPAIR", "why": ["the independent NumPy replay disagrees with the engine's first draft" +
                                              (f" (earliest divergent stage {rep.get('earliest_divergence')})" if rep.get("earliest_divergence") else "")]}
    if n >= min_windows and status == "complete":
        return {"decision": "PROCEED", "why": [f"{n} natural dflash2 windows with verifier consumption; first-draft replay complete and within tolerance"]}
    if n >= min_windows:
        why.append(f"{n} natural windows but the first-draft dump replay is `{status}`")
        return {"decision": "INCONCLUSIVE", "why": why}
    if reasons.get("by_reason"):
        # fewer than min natural windows: the reasons log says why. A cause the code controls is a repair; a workload that never offered the chance is not.
        controllable = {k for k in reasons["by_reason"] if k in ("draft_keep_rejected_first_draft", "round_share_limit", "no_draft_available", "policy_cost_rejected")}
        if controllable and reasons.get("draft_calls", 0) >= min_windows:
            return {"decision": "REPAIR", "why": [f"only {n} natural windows after {reasons['draft_calls']} draft calls; windows were held at one row by {sorted(controllable)}"]}
    return {"decision": "INCONCLUSIVE", "why": [f"{n} natural windows (< {min_windows}) and no reason that separates a defect from a short workload"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("g01")
    g.add_argument("--run", required=True)
    g.add_argument("--source")
    g.add_argument("--patches")
    g.add_argument("--json")
    n = sub.add_parser("natural")
    n.add_argument("--proposals", required=True)
    n.add_argument("--reasons")
    n.add_argument("--min-windows", type=int, default=MIN_NATURAL)
    n.add_argument("--json")
    d = sub.add_parser("decide")
    d.add_argument("--natural", required=True)
    d.add_argument("--dump-replay")
    d.add_argument("--residency")
    d.add_argument("--engine-started", action="store_true")
    d.add_argument("--json")
    a = ap.parse_args(argv)
    if a.cmd == "g01":
        res = g01(pathlib.Path(a.run), pathlib.Path(a.source) if a.source else None, pathlib.Path(a.patches) if a.patches else None)
    elif a.cmd == "natural":
        res = natural_windows(load_jsonl(a.proposals))
        if a.reasons:
            res["reasons"] = reasons_summary(load_jsonl(a.reasons))
        res["min_windows"] = a.min_windows
        res["pass"] = res["natural"] >= a.min_windows
    else:
        rj = lambda p: json.loads(pathlib.Path(p).read_text()) if p else None  # noqa: E731
        res = decide(rj(a.natural), rj(a.dump_replay), rj(a.residency), a.engine_started)
    text = json.dumps(res, indent=1, sort_keys=True)
    if a.json:
        pathlib.Path(a.json).write_text(text + "\n")
    print(text)
    return 0 if res.get("pass", True) else 1


if __name__ == "__main__":
    sys.exit(main())

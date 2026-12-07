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
Exit 0 `pass`, 1 `fail` (reasons listed). Only the draft log and the report are required; a missing optional file is reported, not failed.
Per-request reconciliation (WILDFIRE II, the cause of the H-02 gap):
  dflash2_reconcile.py requests --proposals proposals.jsonl --report report.json [--stdout server.stdout] [--reasons reasons.jsonl] [--json OUT]
  dflash2_reconcile.py compare --off proposals-ids-off.jsonl --on proposals-ids-on.jsonl [--json OUT]
The H-02 gap (1076 committed + 14 - 1 - 7 = 1082 delivered) was not a logging-only defect. The server serves one request as several engine passes (a thinking budget ends a pass on
max_new, the server appends its wrap-up tokens to the prompt, a second pass continues the reply). Three things follow: (1) tokens the server injects are delivered (counted in
completion_tokens) but are prefilled, not decoded in a window, so no window record has them; (2) the window that ends a pass keeps only the picks it sent, but the log wrote all `accepted+1`
picks, and the dropped picks are derived again by the next pass, so they are logged twice; (3) the last window of a request is cut the same way by EOS or the token budget. Per request:
  delivered = sum(emitted) + injected, emitted = sum(committed) - pass_cut - end_cut, injected = (anchor position of the next pass) - (last window position + rows kept).
With engine identities (BASALT_QWEN4_PROPOSAL_IDS=1, patch 0019) every term is recorded and the identity is exact.
Reconciler version 3 (FOXFIRE FLIGHTCHECK; the version-2 verdict of WILDFIRE II Plan C, `wf2c-requests` rc 1, stays on record unedited): the engine's real lifecycle has two SUB-PASSES per logical pass.
  Logical pass  = (req, pass). It has exactly one `pass_begin`.
  prefill sub-pass  the mini-pass: one window (T=1, entry=true, ends=true, no proposals: the first sampled token) closed by `pass_end` with batch=false (produced 1, windows 1, offered 0).
  decode sub-pass   the batch pass: its first window is the decode entry (T=1, entry=true, no proposals), the last window has ends=true, closed by `pass_end` with batch=true. That event
                    counts the whole logical pass in `produced` (prefill token included), its decode windows in `windows`, and its proposals in `offered`/`accepted`.
                    Absent only when the request ended at the prefill token (the logical pass is the request's last).
  Windows belong to the sub-pass by file order: before the batch=false `pass_end` -> prefill, after it -> decode. Window decisions exist for every window except the prefill windows
  (191 windows - 5 prefill = 186 in Plan C); a direct-decode fallback window is a non-entry decode window with no proposals (fallback=true). Thinking-budget transitions: the next logical
  pass anchors at (end of the previous pass + the server's injected wrap-up tokens); injected tokens are delivered but not decoded. The last window of a request is cut by EOS
  (finish stop) or the output budget (finish length); the last window of a non-final pass by the thinking budget.
A log whose pass_end events are all batch=false (the version-2 shape of the H-02 reconstruction) keeps the version-2 reading (`lifecycle: single_pass`). A log without them (`legacy`) can only be segmented from position and anchor
continuity; it never passes the gate, and the thinking-budget line of the server log is used to derive the cut of a budget-ended pass."""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import spec_counters as sc  # noqa: E402
RECONCILE_VERSION = 3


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


# ---------------------------------------------------------------------------------------------------------------------------------------------------
# per-request reconciliation
def split_records(text: str) -> tuple[list[dict], list[dict], list[str]]:
    """(window records, pass events, unparsable lines) of a proposal log in file order. A pass event carries `ev`; a v1 window line has no `ev`."""
    wins, evs, bad = [], [], []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except ValueError:
            bad.append(line[:80])
            continue
        r["_ix"] = len(wins) + len(evs) + len(bad)             # position in the file: the sub-pass of a window is decided by file order
        (evs if "ev" in r else wins).append(r)
    return wins, evs, bad
def _kept(w: dict) -> int:
    return int(w["kept"]) if w.get("kept") is not None and int(w["kept"]) >= 0 else len(w.get("committed") or [])
def _is_v2(wins: list[dict]) -> bool:
    return bool(wins) and all(w.get("v") == 2 for w in wins)
def _window_checks(pass_wins: list[dict], issues: list[str], label: str) -> None:
    """Continuity inside one pass: each window starts where the previous one's kept rows end, fed by the last token it kept."""
    for a, b in zip(pass_wins, pass_wins[1:]):
        k = _kept(a)
        if b["pos"] != a["pos"] + k:
            issues.append(f"{label}: window {b['window']} starts at {b['pos']}, the previous window ({a['window']}) ends at {a['pos'] + k}")
        elif k and b["anchor"] != a["committed"][k - 1]:
            issues.append(f"{label}: window {b['window']} is fed {b['anchor']}, the previous window's last kept token is {a['committed'][k - 1]}")
def _pass_summary(wins: list[dict], begin: dict | None, end: dict | None, issues: list[str], label: str) -> dict:
    _window_checks(wins, issues, label)
    last = wins[-1]
    kept_last = _kept(last)
    entry = [w for w in wins if w.get("entry")]
    body = [w for w in wins if not w.get("entry")]
    logged = sum(len(w["committed"]) for w in wins)
    kept = sum(_kept(w) for w in wins)
    emitted = sum(int(w["emitted"]) if w.get("emitted") is not None and int(w["emitted"]) >= 0 else _kept(w) for w in wins)
    cut = logged - kept
    ends = bool(last.get("ends"))
    stray = sum(len(w["committed"]) - _kept(w) for w in wins if not w.get("ends"))
    if stray:
        issues.append(f"{label}: {stray} logged token(s) were not kept by a window that did not end the pass")
    if not ends and cut:
        issues.append(f"{label}: {cut} logged token(s) were not kept and no window ended the pass")
    if any(w.get("ends") for w in wins[:-1]):
        issues.append(f"{label}: a window that ends the pass is not the last one")
    if end is not None and int(end.get("produced", emitted)) != emitted:
        issues.append(f"{label}: pass_end says {end['produced']} tokens produced, the windows sent {emitted}")
    return {"windows": len(wins), "first_window": wins[0]["window"], "last_window": last["window"], "start_pos": wins[0]["pos"], "end_pos": last["pos"] + kept_last,
            "n": begin.get("n") if begin else None, "fold_p0": begin.get("fold_p0") if begin else wins[0]["pos"], "finish": end.get("finish") if end else None,
            "entry_windows": len(entry), "fallback_windows": sum(1 for w in body if w.get("fallback")), "logged": logged, "kept": kept, "emitted": emitted,
            "cut": cut, "ends": ends, "offered": sum(len(w["proposals"]) for w in body), "accepted": sum(int(w["accepted"]) for w in body),
            "accepted_kept": sum(max(0, min(int(w["accepted"]), _kept(w) - 1)) for w in body), "sources": sorted({w["source"] for w in wins}),
            "corrupted": sum(1 for w in wins if w.get("corrupted")), "_last": last, "_first": wins[0]}
def _chain(passes: list[dict], issues: list[str], label: str) -> tuple[int, int]:
    """Between the passes of one request: the injected tokens, and whether a cut pick came back (derived again) in the next pass. -> (injected, rederived)"""
    injected = rederived = 0
    for a, b in zip(passes, passes[1:]):
        inj = b["fold_p0"] - a["end_pos"]
        if inj < 0:
            issues.append(f"{label}: pass {b['pass']} anchors at {b['fold_p0']}, before the previous pass's end {a['end_pos']}: overlapping passes")
            continue
        a["injected_after"] = inj
        injected += inj
        last = a["_last"]
        k = _kept(last)
        if inj == 0 and k < len(last["committed"]):
            if b["_first"]["committed"] and b["_first"]["committed"][0] == last["committed"][k]:
                rederived += 1
            else:
                issues.append(f"{label}: the pick cut at the end of pass {a['pass']} ({last['committed'][k]}) is not what pass {b['pass']} derives first")
    return injected, rederived
def _finish_request(label: str, passes: list[dict], usage: dict | None, server_tg: int | None, assumption: str | None, issues: list[str]) -> dict:
    injected, rederived = _chain(passes, issues, label)
    logged = sum(x["logged"] for x in passes)
    pass_cut = sum(x["cut"] for x in passes[:-1])
    end_cut = passes[-1]["cut"]
    emitted = sum(x["emitted"] for x in passes)
    delivered_model = emitted + injected
    delivered = int((usage or {}).get("completion_tokens")) if usage and usage.get("completion_tokens") is not None else None
    offered, accepted = sum(x["offered"] for x in passes), sum(x["accepted"] for x in passes)
    if delivered is not None and delivered != delivered_model:
        issues.append(f"{label}: windows sent {emitted} + {injected} injected = {delivered_model}, the client was delivered {delivered}")
    if server_tg is not None and delivered is not None and server_tg != delivered:
        issues.append(f"{label}: the server done line says {server_tg}, the client counted {delivered}")
    if accepted > offered:
        issues.append(f"{label}: accepted {accepted} > offered {offered}")
    srcs = sorted({s for x in passes for s in x["sources"]})
    if any(s != "dflash2" for s in srcs):
        issues.append(f"{label}: proposal source(s) {srcs}: only dflash2 windows are natural DFlash 2 evidence")
    if sum(x["corrupted"] for x in passes):
        issues.append(f"{label}: corrupted proposals in the log")
    for x in passes:
        x.pop("_last", None), x.pop("_first", None)
    return {"passes": passes, "pass_count": len(passes), "windows": sum(x["windows"] for x in passes), "logged_committed": logged, "pass_boundary_cut": pass_cut,
            "end_cut": end_cut, "cut_rederived_by_next_pass": rederived, "emitted": emitted, "injected": injected, "delivered_model": delivered_model,
            "delivered_client": delivered, "delivered_server": server_tg, "offered": offered, "accepted": accepted, "accepted_kept": sum(x["accepted_kept"] for x in passes),
            "acceptance": (accepted / offered) if offered else None, "direct_decode_fallback_windows": sum(x["fallback_windows"] for x in passes),
            "entry_windows": sum(x["entry_windows"] for x in passes), "attribution": assumption or "recorded", "issues": issues, "pass": not issues}
def _global_checks(wins: list[dict], evs: list[dict], bad: list[str], reasons: str | None, subs: dict | None = None) -> tuple[dict, list[str]]:
    """Log-wide checks. `subs` (window id -> "prefill"|"decode", from _assign_sub) selects the version-3 reading of the window-decision count."""
    why: list[str] = []
    ids = [w["window"] for w in wins]
    dup = len(ids) - len(set(ids))
    missing = (max(ids) - min(ids) + 1 - len(set(ids))) if ids else 0
    out_of_order = sum(1 for a, b in zip(ids, ids[1:]) if b <= a)
    g = {"records": len(wins), "pass_events": len(evs), "unparsable_lines": len(bad), "duplicate_window_ids": dup, "skipped_window_ids": missing, "out_of_order_window_ids": out_of_order}
    if bad:
        why.append(f"{len(bad)} unparsable log line(s)")
    if dup:
        why.append(f"{dup} duplicate window id(s): overlapping records")
    if missing:
        why.append(f"{missing} window id(s) missing between the first and the last: skipped records")
    if out_of_order:
        why.append(f"{out_of_order} window id(s) not increasing in file order")
    if subs is not None:
        g["prefill_windows"] = sum(1 for w in wins if subs.get(w["window"]) == "prefill")
        g["decode_windows"] = sum(1 for w in wins if subs.get(w["window"]) == "decode")
    if reasons is not None:
        dec = [json.loads(x) for x in reasons.splitlines() if x.strip()]
        kinds: dict = {}
        for d in dec:
            kinds[d.get("ev")] = kinds.get(d.get("ev"), 0) + 1
        dec = [d for d in dec if d.get("ev") == "window_decision"]
        g["window_decision_records"] = len(dec)
        g["reasons_events"] = kinds
        if subs is not None:
            g["windows_without_decision_expected"] = g["prefill_windows"]
            if len(dec) != len(wins) - g["prefill_windows"]:
                why.append(f"{len(dec)} window_decision records for {len(wins)} windows with {g['prefill_windows']} prefill windows: expected {len(wins) - g['prefill_windows']} (every window but the prefill mini-pass windows)")
        else:
            entries = sum(1 for w in wins if w.get("entry")) if _is_v2(wins) else None
            if entries is not None:
                g["windows_without_decision_expected"] = entries
                if len(wins) - len(dec) != entries:
                    why.append(f"{len(dec)} window_decision records for {len(wins)} windows with {entries} entry windows: expected {len(wins) - entries}")
    return g, why
def _is_sub_pass_log(wins: list[dict], evs: list[dict]) -> bool:
    """The engine's mini-pass lifecycle: a version-2 log in which a logical pass closes with a pass_end of the decode pass (batch=true) after the prefill mini-pass's (batch=false)."""
    return _is_v2(wins) and any(e.get("ev") == "pass_end" and e.get("batch") is True for e in evs)
def _assign_sub(wins: list[dict], evs: list[dict]) -> dict:
    """window id -> "prefill" | "decode". A window is in the prefill sub-pass when it precedes, in file order, its logical pass's batch=false pass_end; without that event the first window of the pass is
    taken as the prefill window (and the missing event is reported by the pass check)."""
    first_end: dict = {}
    for e in evs:
        if e.get("ev") == "pass_end" and e.get("batch") is False:
            first_end.setdefault((e["req"], e["pass"]), e["_ix"])
    first_win: dict = {}
    for w in wins:
        first_win.setdefault((w["req"], w["pass"]), w["_ix"])
    out = {}
    for w in wins:
        k = (w["req"], w["pass"])
        out[w["window"]] = "prefill" if (w["_ix"] < first_end[k] if k in first_end else w["_ix"] == first_win[k]) else "decode"
    return out
def _sub_summary(ws: list[dict]) -> dict | None:
    if not ws:
        return None
    return {"windows": len(ws), "first_window": ws[0]["window"], "last_window": ws[-1]["window"], "start_pos": ws[0]["pos"], "end_pos": ws[-1]["pos"] + _kept(ws[-1]),
            "emitted": sum(int(w["emitted"]) if w.get("emitted") is not None and int(w["emitted"]) >= 0 else _kept(w) for w in ws), "logged": sum(len(w["committed"]) for w in ws),
            "kept": sum(_kept(w) for w in ws), "entry_windows": sum(1 for w in ws if w.get("entry")), "ends_windows": sum(1 for w in ws if w.get("ends")),
            "fallback_windows": sum(1 for w in ws if w.get("fallback")), "offered": sum(len(w["proposals"]) for w in ws), "accepted": sum(int(w["accepted"]) for w in ws)}
def _sub_pass_summary(rid, pn: int, wins: list[dict], subs: dict, begins: list[dict], ends: list[dict], issues: list[str], is_last_pass: bool) -> dict:
    """One logical pass of a mini-pass log: checks both sub-passes and their boundaries, returns the summary `_chain` and `_finish_request` read, plus `sub`."""
    lab = f"req {rid} pass {pn}"
    pre = [w for w in wins if subs[w["window"]] == "prefill"]
    dec = [w for w in wins if subs[w["window"]] == "decode"]
    pre_end = [e for e in ends if e.get("batch") is False]
    dec_end = [e for e in ends if e.get("batch") is True]
    if len(begins) != 1:
        issues.append(f"{lab}: {'no pass_begin' if not begins else f'{len(begins)} pass_begin events (duplicate)'}")
    if len(pre_end) != 1:
        issues.append(f"{lab}: {'no pass_end for the prefill mini-pass (batch=false)' if not pre_end else f'{len(pre_end)} pass_end events for the prefill mini-pass (duplicate)'}")
    if len(dec_end) > 1:
        issues.append(f"{lab}: {len(dec_end)} pass_end events for the decode pass (duplicate)")
    if dec and not dec_end:
        issues.append(f"{lab}: no pass_end for the decode pass (batch=true): the pass did not finish, or the record was lost")
    if not dec and dec_end:
        issues.append(f"{lab}: a decode pass_end without a decode window")
    if len(pre) != 1:
        issues.append(f"{lab}: {len(pre)} prefill mini-pass window(s), exactly one is required")
    elif not (pre[0].get("entry") and pre[0].get("ends")) or pre[0]["T"] != 1 or pre[0]["proposals"] or pre[0].get("fallback"):
        issues.append(f"{lab}: the prefill mini-pass window must be entry=true, ends=true, T=1 with no proposals (the first sampled token)")
    if begins and wins and begins[0]["_ix"] > min(w["_ix"] for w in wins):
        issues.append(f"{lab}: pass_begin comes after its first window")
    if pre and pre_end and not (pre[-1]["_ix"] < pre_end[0]["_ix"] and (not dec or pre_end[0]["_ix"] < dec[0]["_ix"])):
        issues.append(f"{lab}: the prefill pass_end is not between the prefill window and the first decode window")
    if dec and dec_end and dec_end[0]["_ix"] < dec[-1]["_ix"]:
        issues.append(f"{lab}: the decode pass_end comes before its last window")
    if dec:
        if not dec[0].get("entry") or dec[0]["T"] != 1 or dec[0]["proposals"]:
            issues.append(f"{lab}: the decode pass must start with its entry window (entry=true, T=1, no proposals)")
        if any(w.get("entry") for w in dec[1:]):
            issues.append(f"{lab}: {sum(1 for w in dec[1:] if w.get('entry'))} further entry window(s) inside the decode pass")
        if not dec[-1].get("ends") or any(w.get("ends") for w in dec[:-1]):
            issues.append(f"{lab}: the decode pass ends at its last window and only there (ends=true)")
        for w in dec[1:]:
            if not w["proposals"] and not w.get("fallback"):
                issues.append(f"{lab}: decode window {w['window']} has no proposals and is not marked as a direct-decode fallback")
            if w.get("fallback") and (w["proposals"] or w["T"] != 1):
                issues.append(f"{lab}: fallback window {w['window']} has proposals or T != 1")
    elif not is_last_pass:
        issues.append(f"{lab}: the pass ended at its prefill token but the request continues in a later pass")
    allw = pre + dec
    _window_checks(allw, issues, lab)
    pre_s, dec_s = _sub_summary(pre), _sub_summary(dec)
    last = allw[-1]
    logged, kept = sum(len(w["committed"]) for w in allw), sum(_kept(w) for w in allw)
    emitted = sum(int(w["emitted"]) if w.get("emitted") is not None and int(w["emitted"]) >= 0 else _kept(w) for w in allw)
    if pre_end and pre_s:
        e = pre_end[0]
        if int(e.get("end_p", pre_s["end_pos"])) != pre_s["end_pos"] or int(e.get("produced", pre_s["emitted"])) != pre_s["emitted"] or int(e.get("windows", 1)) != 1 or int(e.get("offered", 0)) or int(e.get("accepted", 0)):
            issues.append(f"{lab}: the prefill pass_end disagrees with its window (end_p {e.get('end_p')} vs {pre_s['end_pos']}, produced {e.get('produced')} vs {pre_s['emitted']})")
    if dec_end and dec_s:
        e = dec_end[0]
        want = {"end_p": dec_s["end_pos"], "produced": emitted, "windows": dec_s["windows"], "offered": dec_s["offered"], "accepted": dec_s["accepted"]}
        got = {k: int(e[k]) for k in want if e.get(k) is not None}
        if got != {k: want[k] for k in got}:
            issues.append(f"{lab}: the decode pass_end says {got}, its windows add up to {want} (`produced` counts the whole logical pass)")
    sub_finish = {"prefill": pre_end[0].get("finish") if pre_end else None, "decode": dec_end[0].get("finish") if dec_end else None}
    ends_flag = bool(last.get("ends"))
    cut = logged - kept
    if cut and not (dec[-1:] and dec[-1]["window"] == last["window"] or not dec):
        issues.append(f"{lab}: logged tokens were cut outside the last window of the pass")
    return {"windows": len(allw), "first_window": allw[0]["window"], "last_window": last["window"], "start_pos": allw[0]["pos"], "end_pos": last["pos"] + _kept(last),
            "n": begins[0].get("n") if begins else None, "fold_p0": begins[0].get("fold_p0") if begins else allw[0]["pos"], "finish": sub_finish["decode"] or sub_finish["prefill"],
            "entry_windows": (pre_s or {"entry_windows": 0})["entry_windows"] + (dec_s or {"entry_windows": 0})["entry_windows"], "fallback_windows": (dec_s or {"fallback_windows": 0})["fallback_windows"],
            "logged": logged, "kept": kept, "emitted": emitted, "cut": cut, "ends": ends_flag, "offered": (dec_s or {"offered": 0})["offered"], "accepted": (dec_s or {"accepted": 0})["accepted"],
            "accepted_kept": sum(max(0, min(int(w["accepted"]), _kept(w) - 1)) for w in dec[1:]), "sources": sorted({w["source"] for w in allw}), "corrupted": sum(1 for w in allw if w.get("corrupted")),
            "sub": {"prefill": pre_s, "decode": dec_s, "finish": sub_finish, "reply_from": begins[0].get("reply_from") if begins else None}, "_last": last, "_first": allw[0]}
def _sub_pass_request_facts(rid, r: dict, passes: list[dict], issues: list[str]) -> None:
    """How each logical pass and the request end: a non-final pass ends on the thinking/pass budget (finish length) and the injected wrap-up tokens are recorded; the final pass ends on EOS
    (stop) or the output budget (length). The truncation is the number of logged tokens its last window dropped."""
    for x in passes[:-1]:
        if x["finish"] != "length":
            issues.append(f"req {rid} pass {x['pass']}: a pass that continues in pass {x['pass'] + 1} ended with finish {x['finish']!r}, expected 'length' (thinking or pass budget)")
    fin = passes[-1]["finish"]
    if fin not in ("stop", "length"):
        issues.append(f"req {rid}: the last pass finished with {fin!r}, expected 'stop' (EOS) or 'length' (output budget)")
    r["finish"] = fin
    r["truncation"] = "eos" if fin == "stop" else "output_budget" if fin == "length" else None
    r["wrapup_injected"] = [{"after_pass": x["pass"], "tokens": x["injected_after"]} for x in passes if x.get("injected_after")]
    r["issues"] = issues
def _server_tgs(stdout: str | None) -> list[dict] | None:
    if stdout is None:
        return None
    return [d for d in (sc.parse_server_done_line(x) for x in stdout.splitlines()) if d]
def _budget_lines(stdout: str | None) -> list[int]:
    return [int(m.group(1)) for m in re.finditer(r"thinking budget (\d+) tokens", stdout or "")]
def _match_requests(first_n: dict, report_reqs: dict, dones: list[dict] | None = None) -> dict:
    """request id -> report request name by prompt length, in order of first appearance (the engine log has no client names). Where the server's done lines are present, the i-th
    engine request's done line (same arrival order) also names its completion count, which separates requests that share a prompt length."""
    used, out = set(), {}
    for ordinal, rid in enumerate(sorted(first_n)):
        want = dones[ordinal]["generated"] if dones is not None and ordinal < len(dones) else None
        cands = [name for name, r in report_reqs.items() if name not in used and int((r.get("usage") or {}).get("prompt_tokens") or -1) == first_n[rid]]
        pick = next((n for n in cands if want is not None and (report_reqs[n].get("usage") or {}).get("completion_tokens") == want), cands[0] if cands else None)
        if pick is not None:
            used.add(pick)
            out[rid] = pick
    return out
def reconcile_requests(proposals: str, report: dict, stdout: str | None = None, reasons: str | None = None) -> dict:
    wins, evs, bad = split_records(proposals)
    sub_pass = _is_sub_pass_log(wins, evs)
    subs = _assign_sub(wins, evs) if sub_pass else None
    res: dict = {"mode": "v2" if _is_v2(wins) else "legacy", "requests": {}, "reconcile_version": RECONCILE_VERSION,
                 "lifecycle": "sub_pass" if sub_pass else ("single_pass" if _is_v2(wins) else "legacy")}
    glob, why = _global_checks(wins, evs, bad, reasons, subs)
    res["log"] = glob
    reqs = _requests(report)
    dones = _server_tgs(stdout)
    if not wins:
        why.append("the proposal log has no window record")
    elif res["mode"] == "legacy":
        why.append("the proposal log carries no request/pass identities (engine patch 0019, BASALT_QWEN4_PROPOSAL_IDS=1): per-request attribution is derived, never recorded, so it cannot close the gate")
        res["requests"] = _legacy_requests(wins, reqs, dones, _budget_lines(stdout))
    else:
        begins = {(e["req"], e["pass"]): e for e in evs if e["ev"] == "pass_begin"}
        ends = {(e["req"], e["pass"]): e for e in evs if e["ev"] == "pass_end"}
        begin_l: dict = {}
        end_l: dict = {}
        for e in evs:
            (begin_l if e["ev"] == "pass_begin" else end_l if e["ev"] == "pass_end" else {}).setdefault((e["req"], e["pass"]), []).append(e)
        by: dict = {}
        for w in wins:
            by.setdefault(w["req"], {}).setdefault(w["pass"], []).append(w)
        first_n = {rid: (begins.get((rid, min(ps))) or {}).get("n", -1) for rid, ps in by.items()}
        names = _match_requests(first_n, reqs, dones)
        for k in list(begins) + list(ends):
            if k[0] not in by or k[1] not in by[k[0]]:
                why.append(f"pass_begin/pass_end for req {k[0]} pass {k[1]} has no window record")
        for ordinal, rid in enumerate(sorted(by)):
            issues: list[str] = []
            passes = []
            for pn in sorted(by[rid]):
                lab = f"req {rid} pass {pn}"
                if sub_pass:
                    ps = _sub_pass_summary(rid, pn, by[rid][pn], subs, begin_l.get((rid, pn), []), end_l.get((rid, pn), []), issues, pn == max(by[rid]))
                    ps["pass"] = pn
                    passes.append(ps)
                    continue
                if (rid, pn) not in begins:
                    issues.append(f"{lab}: no pass_begin")
                if (rid, pn) not in ends:
                    issues.append(f"{lab}: no pass_end (the pass did not finish, or the record was lost)")
                ps = _pass_summary(by[rid][pn], begins.get((rid, pn)), ends.get((rid, pn)), issues, lab)
                ps["pass"] = pn
                if ps["entry_windows"] != 1 or not by[rid][pn][0].get("entry"):
                    issues.append(f"{lab}: {ps['entry_windows']} entry window(s), the first window must be the only one")
                passes.append(ps)
            name = names.get(rid)
            usage = reqs[name].get("usage") if name else None
            if name is None and reqs:
                issues.append(f"req {rid}: no report request has its prompt length {first_n[rid]}")
            tg = None
            if dones is not None and name is not None:
                # the i-th done line belongs to the i-th ENGINE request (requests run one at a time, so completion order is arrival order); the report lists requests in the
                # order of its own keys (task_eval sorts them by id), which is not the execution order (FLIGHTCHECK certification finding, D1-A)
                tg = dones[ordinal]["generated"] if ordinal < len(dones) else None
            r = _finish_request(f"req {rid}", passes, usage, tg, None, issues)
            if sub_pass:
                _sub_pass_request_facts(rid, r, passes, issues)
                r["pass"] = not issues
            r["client_name"] = name
            res["requests"][str(rid)] = r
        if reqs and len(names) != len(reqs):
            why.append(f"{len(reqs)} report requests, {len(names)} matched to an engine request by prompt length")
    for rid, r in res["requests"].items():
        for i in r["issues"]:
            why.append(i)
    tot = res["requests"].values()
    res["totals"] = {"requests": len(res["requests"]), "windows": len(wins), "logged_committed": sum(r["logged_committed"] for r in tot), "injected": sum(r["injected"] for r in tot),
                     "pass_boundary_cut": sum(r["pass_boundary_cut"] for r in tot), "end_cut": sum(r["end_cut"] for r in tot), "emitted": sum(r["emitted"] for r in tot),
                     "delivered_client": sum(r["delivered_client"] or 0 for r in tot), "offered": sum(r["offered"] for r in tot), "accepted": sum(r["accepted"] for r in tot),
                     "direct_decode_fallback_windows": sum(r["direct_decode_fallback_windows"] for r in tot)}
    if sub_pass:
        res["totals"].update(prefill_windows=glob["prefill_windows"], decode_windows=glob["decode_windows"],
                             wrapup_transitions=sum(1 for r in tot for x in r["passes"] if x.get("injected_after")),
                             eos_truncated_requests=sum(1 for r in tot if r.get("truncation") == "eos"), output_budget_truncated_requests=sum(1 for r in tot if r.get("truncation") == "output_budget"))
        if stdout is not None:
            reached = len(re.findall(r"thinking budget reached", stdout))
            res["totals"]["thinking_budget_reached_lines"] = reached
            if reached != res["totals"]["wrapup_transitions"]:
                why.append(f"the server log has {reached} `thinking budget reached` line(s), the proposal log shows {res['totals']['wrapup_transitions']} pass boundary(ies) with injected wrap-up tokens")
    res["reasons"], res["pass"] = why, not why
    return res
def _legacy_requests(wins: list[dict], reqs: dict, dones: list[dict] | None, budgets: list[int]) -> dict:
    """Segment a log without identities (assumes the requests ran one after another, as in H-02): a break is a window whose position or anchor does not continue the previous
    one. A break whose position is the next report request's prompt length - 1 starts a request; any other break continues the request in a new pass. The cut of a
    pass that ended on the thinking budget is derived from the budget line (emitted so far in the request is `budget`), then checked against the anchor of the next pass."""
    prompts = [int((r.get("usage") or {}).get("prompt_tokens") or 0) for r in reqs.values()]
    names = list(reqs)
    segs: list[list[dict]] = [[]]
    for w in wins:
        if segs[-1]:
            a = segs[-1][-1]
            if w["pos"] != a["pos"] + len(a["committed"]) or w["anchor"] != a["committed"][-1]:
                segs.append([])
        segs[-1].append(w)
    reqsegs: list[list[list[dict]]] = []
    for sg in segs:
        if not reqsegs or (len(reqsegs) < len(prompts) and sg[0]["pos"] == prompts[len(reqsegs)] - 1):
            reqsegs.append([sg])
        else:
            reqsegs[-1].append(sg)
    out = {}
    for i, rs in enumerate(reqsegs):
        issues: list[str] = []
        passes = []
        budget = budgets[i] if i < len(budgets) else None
        sent_before = 0
        for j, sg in enumerate(rs):
            for w in sg:
                w.setdefault("entry", w is sg[0])
                w.setdefault("fallback", len(w["proposals"]) == 0 and w is not sg[0])
                w.pop("kept", None)
            last_pass = j == len(rs) - 1
            if not last_pass and budget is not None:
                emit_before = sum(len(w["committed"]) for w in sg[:-1]) - 1 + 1 - 1 if False else sum(len(w["committed"]) for w in sg[:-1])
                # picks sent before the last window = positions covered by it (the first window's anchor is the prompt's last token)
                emit_before = sg[-1]["pos"] - sg[0]["pos"]
                sg[-1]["kept"] = max(0, min(len(sg[-1]["committed"]), budget - sent_before - emit_before))
                sg[-1]["ends"] = True
            ps = _pass_summary(sg, None, None, issues, f"request {i} pass {j}")
            ps["pass"] = j
            if not last_pass and ps["emitted"] + sent_before == budget:
                pass
            sent_before += ps["emitted"]
            passes.append(ps)
        name = names[i] if i < len(names) else None
        usage = reqs[name].get("usage") if name else None
        tg = dones[i]["generated"] if dones is not None and i < len(dones) else None
        # the tail window of the request: its cut is the free term (EOS or max_new), bounded by one window
        last = passes[-1]
        r_end = rs[-1][-1]
        delivered = int((usage or {}).get("completion_tokens") or 0) if usage else None
        injected = sum(b["fold_p0"] - a["end_pos"] for a, b in zip(passes, passes[1:]))
        if delivered is not None:
            free = (sum(x["emitted"] for x in passes[:-1]) + injected + sum(len(w["committed"]) for w in rs[-1])) - delivered
            if not 0 <= free <= max(0, r_end["T"] - 1):
                issues.append(f"request {i}: the free end cut is {free}, outside 0..{max(0, r_end['T'] - 1)}")
            r_end["kept"] = len(r_end["committed"]) - max(0, free)
            r_end["ends"] = True
            passes[-1] = _pass_summary(rs[-1], None, None, issues, f"request {i} pass {len(rs) - 1}") | {"pass": len(rs) - 1}
        out[str(i)] = _finish_request(f"request {i}", passes, usage, tg, "derived from position/anchor continuity and the server's thinking-budget line (no recorded identities)", issues)
        out[str(i)]["client_name"] = name
    return out
def compare_runs(off: str, on: str) -> dict:
    """The drafter's behaviour with the identity instrumentation off and on, window by window: proposals, target rows, accepted count and committed tokens must be equal
    token for token (the identity fields are the only difference). Same prompts, temperature 0, same engine arguments; the first difference is reported."""
    a, _, bad_a = split_records(off)
    b, _, bad_b = split_records(on)
    res: dict = {"windows_off": len(a), "windows_on": len(b), "unparsable": len(bad_a) + len(bad_b), "first_difference": None}
    for i, (x, y) in enumerate(zip(a, b)):
        for k in ("pos", "T", "source", "anchor", "proposals", "target_rows", "accepted", "committed"):
            if x.get(k) != y.get(k):
                res["first_difference"] = {"window_index": i, "field": k, "off": x.get(k), "on": y.get(k)}
                break
        if res["first_difference"]:
            break
    res["identical"] = not res["first_difference"] and len(a) == len(b) and len(a) > 0 and not res["unparsable"]
    res["v1_fields_only_off"] = all("v" not in w for w in a)
    res["pass"] = res["identical"] and res["v1_fields_only_off"]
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
    q = sub.add_parser("requests")
    q.add_argument("--proposals", required=True)
    q.add_argument("--report", required=True)
    q.add_argument("--stdout")
    q.add_argument("--reasons")
    q.add_argument("--json")
    m = sub.add_parser("compare")
    m.add_argument("--off", required=True)
    m.add_argument("--on", required=True)
    m.add_argument("--json")
    a = ap.parse_args(argv)
    if a.cmd in ("requests", "compare"):
        if a.cmd == "requests":
            pr, rp = _read(a.proposals), _read(a.report)
            res = ({"pass": False, "reasons": [f"missing input: {'proposals' if pr is None else 'report.json'}"]} if pr is None or rp is None
                   else reconcile_requests(pr, json.loads(rp), _read(a.stdout), _read(a.reasons)))
        else:
            o, n = _read(a.off), _read(a.on)
            res = {"pass": False, "reasons": ["missing input"]} if o is None or n is None else compare_runs(o, n)
        text = json.dumps(res, indent=1, sort_keys=True)
        if a.json:
            out = pathlib.Path(a.json)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text + "\n")
        print(text)
        return 0 if res["pass"] else 1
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

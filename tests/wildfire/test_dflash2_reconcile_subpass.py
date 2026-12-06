"""Reconciler version 3: the engine's logical pass = prefill mini-pass + decode pass (FOXFIRE FLIGHTCHECK). Positive cases run on the REAL Plan C evidence (fixtures/wildfire2_c_r1) and on small
constructed logs; every negative mutates one fact of a good log and must fail with its own reason. The version-2 shape (all pass_end batch=false) keeps its version-2 reading."""
import copy
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import dflash2_reconcile as dr  # noqa: E402

F = ROOT / "tests/wildfire/fixtures/wildfire2_c_r1"


def real():
    on = F / "on"
    recs = [json.loads(x) for x in (on / "proposals.jsonl").read_text().splitlines()]
    return recs, json.loads((on / "report.json").read_text()), (on / "server.stdout").read_text(), (on / "reasons.jsonl").read_text()


def dump(recs):
    return "\n".join(json.dumps(x, separators=(",", ":")) for x in recs) + "\n"


def run(recs, rep=None, stdout=None, reasons=None):
    _, r0, so, rs = real()
    return dr.reconcile_requests(dump(recs), rep or r0, so if stdout is None else stdout, rs if reasons is None else reasons)


def wins(recs):
    return [r for r in recs if "ev" not in r]


def evs(recs, kind, **kw):
    return [r for r in recs if r.get("ev") == kind and all(r.get(k) == v for k, v in kw.items())]


# ------------------------------------------------------------------------------------------------------------ the real Plan C evidence
def test_real_plan_c_evidence_reconciles_per_request_with_the_documented_totals():
    recs, rep, so, rs = real()
    r = dr.reconcile_requests(dump(recs), rep, so, rs)
    assert r["pass"] is True, r["reasons"]
    assert r["reconcile_version"] == 3 and r["lifecycle"] == "sub_pass" and r["mode"] == "v2"
    t, g = r["totals"], r["log"]
    assert (t["delivered_client"], t["emitted"] + t["injected"], t["injected"], t["windows"]) == (844, 844, 16, 191)
    assert (t["offered"], t["accepted"]) == (719, 645) and round(645 / 719, 3) == 0.897
    assert (g["prefill_windows"], g["decode_windows"], g["window_decision_records"], g["windows_without_decision_expected"]) == (5, 186, 186, 5)
    assert t["direct_decode_fallback_windows"] == 8 and t["wrapup_transitions"] == 1 == t["thinking_budget_reached_lines"]
    assert t["eos_truncated_requests"] == 3 and t["output_budget_truncated_requests"] == 0
    for rid, q in r["requests"].items():
        assert q["delivered_model"] == q["delivered_client"] == q["delivered_server"] and q["pass"] is True and q["issues"] == []
    kept_adjusted = sum(q["accepted_kept"] for q in r["requests"].values())
    assert round(kept_adjusted / t["offered"], 3) == 0.886, "88.6 % kept-adjusted acceptance"


def test_every_logical_pass_has_one_prefill_and_at_most_one_decode_sub_pass_with_distinct_boundaries():
    recs, rep, so, rs = real()
    r = run(recs)
    for rid, q in r["requests"].items():
        for ps in q["passes"]:
            pre, dec = ps["sub"]["prefill"], ps["sub"]["decode"]
            assert pre["windows"] == 1 and pre["entry_windows"] == 1 and pre["emitted"] == 1 and pre["offered"] == 0
            assert dec["entry_windows"] == 1 and dec["start_pos"] == pre["end_pos"], "the decode pass continues where the mini-pass ended"
            assert pre["last_window"] < dec["first_window"] and ps["entry_windows"] == 2
    assert [len(q["passes"]) for q in r["requests"].values()] == [1, 2, 2]
    q1 = r["requests"]["1"]
    assert q1["injected"] == 16 and q1["wrapup_injected"] == [{"after_pass": 0, "tokens": 16}] and q1["passes"][0]["sub"]["finish"]["decode"] == "length"
    assert r["requests"]["2"]["injected"] == 0 and r["requests"]["2"]["cut_rederived_by_next_pass"] == 1


def test_off_arm_v1_log_is_still_compared_token_for_token():
    on = json.loads(json.dumps([json.loads(x) for x in (F / "on" / "proposals.jsonl").read_text().splitlines()]))
    off = (F / "off" / "proposals.jsonl").read_text()
    c = dr.compare_runs(off, dump(on))
    assert c["pass"] is True and c["windows_on"] == c["windows_off"] == 191


def test_cli_exit_code_and_json_for_the_real_evidence(tmp_path):
    on = F / "on"
    out = tmp_path / "r.json"
    rc = dr.main(["requests", "--proposals", str(on / "proposals.jsonl"), "--report", str(on / "report.json"), "--stdout", str(on / "server.stdout"), "--reasons", str(on / "reasons.jsonl"),
                  "--json", str(out)])
    assert rc == 0 and json.loads(out.read_text())["reconcile_version"] == 3


def test_the_version_2_reading_of_the_same_evidence_is_the_recorded_failure():
    """The unrepaired reading (entries counted as windows without a decision, one entry per pass) is what failed in WILDFIRE II; its reasons are not reproduced by v3 on the same log."""
    recs, *_ = real()
    old = [r for r in recs if r.get("ev") != "pass_end" or r.get("batch") is False]       # a log without the decode pass_end is the version-2 shape: single pass
    r = run(old)
    assert r["lifecycle"] == "single_pass" and r["pass"] is False and any("entry window(s), the first window must be the only one" in x for x in r["reasons"])


# ------------------------------------------------------------------------------------------------------------ negatives on the real log
def test_a_missing_pass_begin_fails():
    recs, *_ = real()
    recs.remove(evs(recs, "pass_begin", req=1, **{"pass": 1})[0])
    r = run(recs)
    assert r["pass"] is False and any("req 1 pass 1: no pass_begin" in x for x in r["reasons"])


def test_a_duplicate_prefill_or_decode_pass_end_fails():
    recs, *_ = real()
    e = evs(recs, "pass_end", req=0, batch=False)[0]
    recs.insert(recs.index(e) + 1, copy.deepcopy(e))
    r = run(recs)
    assert r["pass"] is False and any("pass_end events for the prefill mini-pass (duplicate)" in x for x in r["reasons"])
    recs, *_ = real()
    e = evs(recs, "pass_end", req=0, batch=True)[0]
    recs.insert(recs.index(e) + 1, copy.deepcopy(e))
    assert any("pass_end events for the decode pass (duplicate)" in x for x in run(recs)["reasons"])


def test_a_missing_prefill_or_decode_pass_end_fails():
    recs, *_ = real()
    recs.remove(evs(recs, "pass_end", req=2, batch=False, **{"pass": 1})[0])
    assert any("no pass_end for the prefill mini-pass (batch=false)" in x for x in run(recs)["reasons"])
    recs, *_ = real()
    recs.remove(evs(recs, "pass_end", req=2, batch=True, **{"pass": 1})[0])
    assert any("no pass_end for the decode pass (batch=true)" in x for x in run(recs)["reasons"])


def test_the_window_decision_count_is_windows_minus_prefill_windows():
    recs, rep, so, rs = real()
    lines = rs.splitlines()
    i = next(k for k, x in enumerate(lines) if '"window_decision"' in x)
    r = run(recs, reasons="\n".join(lines[:i] + lines[i + 1:]) + "\n")
    assert r["pass"] is False and any("185 window_decision records for 191 windows with 5 prefill windows: expected 186" in x for x in r["reasons"])
    extra = run(recs, reasons=rs + lines[i] + "\n")
    assert any("187 window_decision records" in x for x in extra["reasons"])


def test_a_decode_window_without_proposals_must_be_marked_as_a_fallback():
    recs, *_ = real()
    w = next(w for w in wins(recs) if w.get("fallback"))
    w["fallback"] = False
    r = run(recs)
    assert r["pass"] is False and any(f"decode window {w['window']} has no proposals and is not marked as a direct-decode fallback" in x for x in r["reasons"])


def test_a_fallback_window_with_proposals_fails():
    recs, *_ = real()
    w = next(w for w in wins(recs) if w.get("fallback"))
    w["proposals"] = [1]
    assert any("fallback window" in x and "has proposals" in x for x in run(recs)["reasons"])


def test_the_prefill_window_must_be_the_one_entry_window_that_ends_the_mini_pass():
    recs, *_ = real()
    w = wins(recs)[0]
    w["ends"] = False
    assert any("prefill mini-pass window must be entry=true, ends=true, T=1" in x for x in run(recs)["reasons"])
    recs, *_ = real()
    wins(recs)[1]["entry"] = False                                                       # the decode entry window lost its flag
    assert any("the decode pass must start with its entry window" in x for x in run(recs)["reasons"])
    recs, *_ = real()
    wins(recs)[5]["entry"] = True
    assert any("further entry window(s) inside the decode pass" in x for x in run(recs)["reasons"])


def test_the_decode_pass_must_end_at_its_last_window_only():
    recs, *_ = real()
    ws = [w for w in wins(recs) if w["req"] == 0]
    ws[-1]["ends"] = False
    assert any("the decode pass ends at its last window and only there" in x for x in run(recs)["reasons"])


def test_a_decode_pass_end_that_does_not_add_up_fails():
    recs, *_ = real()
    e = evs(recs, "pass_end", req=0, batch=True)[0]
    e["produced"] -= 1                                                                   # `produced` counts the whole logical pass, prefill token included
    assert any("the decode pass_end says" in x and "`produced` counts the whole logical pass" in x for x in run(recs)["reasons"])
    recs, *_ = real()
    evs(recs, "pass_end", req=0, batch=True)[0]["windows"] += 1
    assert run(recs)["pass"] is False


def test_an_untracked_injection_fails_the_delivered_identity_and_the_budget_line_count():
    recs, *_ = real()
    evs(recs, "pass_begin", req=1, **{"pass": 1})[0]["fold_p0"] -= 4
    r = run(recs)
    assert r["pass"] is False and any("the client was delivered 430" in x for x in r["reasons"])
    recs, rep, so, rs = real()
    r = run(recs, stdout=so + "[server] thinking budget reached (240 tokens), wrapping up\n")
    assert r["pass"] is False and any("2 `thinking budget reached` line(s)" in x for x in r["reasons"])


def test_a_non_final_pass_must_end_on_a_budget_and_the_last_pass_on_stop_or_length():
    recs, *_ = real()
    evs(recs, "pass_end", req=1, batch=True, **{"pass": 0})[0]["finish"] = "stop"
    assert any("a pass that continues in pass 1 ended with finish 'stop'" in x for x in run(recs)["reasons"])
    recs, *_ = real()
    evs(recs, "pass_end", req=0, batch=True)[0]["finish"] = "error"
    assert any("the last pass finished with 'error'" in x for x in run(recs)["reasons"])


def test_a_skipped_window_or_a_wrong_client_count_still_fails():
    recs, rep, so, rs = real()
    recs.remove(wins(recs)[60])
    assert any("skipped records" in x for x in run(recs)["reasons"])
    recs, rep, *_ = real()
    rep["requests"]["co-fizz"]["usage"]["completion_tokens"] += 1
    assert any("the client was delivered" in x for x in run(recs, rep)["reasons"])


# ------------------------------------------------------------------------------------------------------------ constructed logs: the cases the real run does not have
def logical_pass(req, pn, n, decode, first_tok=100, end_finish="stop", reply_from=-1):
    """decode: list of (committed, kept, proposals) for the decode windows after the entry window; the entry window commits one token. Builds one logical pass (real field set)."""
    out, wid = [], 0
    out.append({"ev": "pass_begin", "req": req, "seq": 0, "pass": pn, "session": 0, "t_ns": 1, "batch": False, "n": n, "fold_p0": n - 1, "reply_from": reply_from})
    pos, anchor, tok = n - 1, 7, first_tok
    ws = [{"window": 0, "pos": pos, "T": 1, "source": "dflash2", "corrupted": False, "anchor": anchor, "proposals": [], "target_rows": [tok], "sampled": [tok], "accepted": 0, "reject_row": None,
           "committed": [tok], "verify_rows": [0], "v": 2, "req": req, "seq": 0, "pass": pn, "iter": 1, "t_ns": 2, "kept": 1, "emitted": 1, "ends": True, "entry": True, "fallback": False}]
    out.append(ws[0])
    out.append({"ev": "pass_end", "req": req, "seq": 0, "pass": pn, "session": 0, "t_ns": 3, "batch": False, "end_p": pos + 1, "produced": 1, "windows": 1, "offered": 0, "accepted": 0,
                "finish": end_finish if not decode else "length"})
    if decode:
        pos, anchor = pos + 1, tok
        dws = []
        entry = {"window": 1, "pos": pos, "T": 1, "source": "dflash2", "corrupted": False, "anchor": anchor, "proposals": [], "target_rows": [first_tok + 1], "sampled": [first_tok + 1], "accepted": 0,
                 "reject_row": None, "committed": [first_tok + 1], "verify_rows": [0], "v": 2, "req": req, "seq": 0, "pass": pn, "iter": 2, "t_ns": 4, "kept": 1, "emitted": 1, "ends": False,
                 "entry": True, "fallback": False}
        dws.append(entry)
        pos, anchor = pos + 1, first_tok + 1
        for i, (committed, kept, props) in enumerate(decode):
            T = len(props) + 1
            acc = len(committed) - 1
            dws.append({"window": 2 + i, "pos": pos, "T": T, "source": "dflash2", "corrupted": False, "anchor": anchor, "proposals": props, "target_rows": committed + [0] * (T - len(committed)),
                        "sampled": committed, "accepted": acc, "reject_row": None, "committed": committed, "verify_rows": list(range(T)), "v": 2, "req": req, "seq": 0, "pass": pn, "iter": 3 + i,
                        "t_ns": 5 + i, "kept": kept, "emitted": kept, "ends": i == len(decode) - 1, "entry": False, "fallback": not props})
            pos, anchor = pos + kept, committed[kept - 1]
        if not decode:
            entry["ends"] = True
        out += dws
        total = 1 + sum(w["emitted"] for w in dws)
        out.append({"ev": "pass_end", "req": req, "seq": 0, "pass": pn, "session": 0, "t_ns": 9, "batch": True, "end_p": pos, "produced": total, "windows": len(dws),
                    "offered": sum(len(w["proposals"]) for w in dws), "accepted": sum(w["accepted"] for w in dws), "finish": end_finish})
    return out


def report(n, delivered):
    return {"requests": {"t": {"usage": {"prompt_tokens": n, "completion_tokens": delivered}}}}


def renumber(recs):
    i = 0
    for r in recs:
        if "ev" not in r:
            r["window"] = i
            i += 1
    return recs


def decisions(recs):
    n = sum(1 for r in recs if "ev" not in r and not (r["entry"] and r["ends"]))
    return "".join(json.dumps({"ev": "window_decision", "t_ns": 1}) + "\n" for _ in range(n))


def test_eos_at_the_first_token_is_a_prefill_only_logical_pass():
    # request 0 ended on its first sampled token (no decode sub-pass); request 1 is an ordinary pass (a log made only of prefill-only passes is indistinguishable from the version-2 shape)
    recs = renumber(logical_pass(0, 0, 20, [], end_finish="stop") + logical_pass(1, 0, 25, [([201, 202], 2, [202])], end_finish="stop"))
    rep = {"requests": {"a": {"usage": {"prompt_tokens": 20, "completion_tokens": 1}}, "b": {"usage": {"prompt_tokens": 25, "completion_tokens": 4}}}}
    r = dr.reconcile_requests(dump(recs), rep, None, decisions(recs))
    assert r["pass"] is True, r["reasons"]
    q = r["requests"]["0"]
    assert q["passes"][0]["sub"]["decode"] is None and q["truncation"] == "eos" and q["delivered_model"] == 1
    assert r["log"]["prefill_windows"] == 2 and r["log"]["decode_windows"] == 2 and r["log"]["window_decision_records"] == 2


def test_a_prefill_only_pass_that_the_request_continues_is_rejected():
    recs = logical_pass(0, 0, 20, [], end_finish="length") + logical_pass(0, 1, 30, [([201, 202], 2, [202])], reply_from=20)
    renumber(recs)
    r = dr.reconcile_requests(dump(recs), report(20, 5), None, decisions(recs))
    assert r["lifecycle"] == "sub_pass"
    assert r["pass"] is False and any("the pass ended at its prefill token but the request continues in a later pass" in x for x in r["reasons"])


def test_eos_truncation_the_last_window_commits_past_the_end():
    # one decode window of T=3 commits 3 tokens, the request keeps 2 (EOS is the second): 1 logged token past the end
    recs = logical_pass(0, 0, 20, [([201, 202, 203], 2, [202, 203])], end_finish="stop")
    r = dr.reconcile_requests(dump(recs), report(20, 1 + 1 + 2), None, decisions(recs))
    q = r["requests"]["0"]
    assert r["pass"] is True, r["reasons"]
    assert q["end_cut"] == 1 and q["truncation"] == "eos" and q["emitted"] == 4 == q["delivered_client"]


def test_output_budget_truncation_finish_length():
    recs = logical_pass(0, 0, 20, [([201, 202, 203], 3, [202, 203]), ([204, 205, 206], 1, [205, 206])], end_finish="length")
    r = dr.reconcile_requests(dump(recs), report(20, 1 + 1 + 3 + 1), None, decisions(recs))
    q = r["requests"]["0"]
    assert r["pass"] is True, r["reasons"]
    assert q["truncation"] == "output_budget" and q["end_cut"] == 2 and q["finish"] == "length"


def test_thinking_budget_transition_with_wrapup_tokens_between_two_logical_passes():
    first = logical_pass(0, 0, 20, [([201, 202], 2, [202])], end_finish="length")
    end_p = next(e for e in first if e.get("ev") == "pass_end" and e["batch"])["end_p"]
    second = logical_pass(0, 1, end_p + 16 + 1, [([301, 302], 2, [302])], end_finish="stop", first_tok=300, reply_from=20)
    recs = renumber(first + second)
    delivered = (1 + 1 + 2) + 16 + (1 + 1 + 2)
    so = "[server] thinking budget reached (240 tokens), wrapping up\n[server] s1 done  pp=20/0c 0.1s  tg=%d 100.0t/s  ttft=0.1s  end=stop\n" % delivered
    r = dr.reconcile_requests(dump(recs), report(20, delivered), so, decisions(recs))
    assert r["pass"] is True, r["reasons"]
    q = r["requests"]["0"]
    assert q["injected"] == 16 and q["wrapup_injected"] == [{"after_pass": 0, "tokens": 16}] and r["totals"]["wrapup_transitions"] == 1


def test_direct_decode_fallback_windows_are_counted_and_do_not_need_proposals():
    recs = logical_pass(0, 0, 20, [([201, 202], 2, [202]), ([203], 1, []), ([204, 205], 2, [205])], end_finish="stop")
    r = dr.reconcile_requests(dump(recs), report(20, 1 + 1 + 2 + 1 + 2), None, decisions(recs))
    assert r["pass"] is True, r["reasons"]
    assert r["requests"]["0"]["direct_decode_fallback_windows"] == 1 and r["totals"]["direct_decode_fallback_windows"] == 1

"""Per-request DFlash 2 reconciliation (dflash2_reconcile.py `requests` and `compare`) on the real H-02 run and on a v2 log reconstructed from it.
The H-02 engine wrote no identities, so the legacy reading derives them; the v2 log below is the same windows with the identities patch 0019 records
(request, pass, kept, emitted, ends, entry, fallback, pass_begin and pass_end lines), built from the facts the legacy reading established."""
import copy
import json
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import dflash2_reconcile as dr  # noqa: E402
F = ROOT / "tests/wildfire/fixtures/wildfire2_h02"
STARTS = [0, 17, 112, 148]          # first window of co-fizz, co-merge, co-roman, co-wordfreq
PASS_BREAKS = {78: 6, 215: 7}       # a second pass starts here; the window before it was cut to this many kept rows (thinking budget 240)
END_CUT = [2, 2, 2, 1]


def texts():
    return (F / "proposals.jsonl").read_text(), json.loads((F / "report.json").read_text()), (F / "server.stdout").read_text(), (F / "reasons-decisions.jsonl").read_text()


def build_v2():
    """-> (list of records, the report): the identities the engine would have written for H-02."""
    prop, report, _, _ = texts()
    wins = [json.loads(x) for x in prop.splitlines()]
    names = list(report["requests"])
    lines, req, pn = [], -1, 0
    bounds = sorted(set(STARTS) | set(PASS_BREAKS))
    begins = []
    it = 0
    for i, w in enumerate(wins):
        if i in STARTS:
            req += 1
            pn = 0
        elif i in PASS_BREAKS:
            pn += 1
        is_entry = i in bounds
        nxt = i + 1
        last_of_pass = nxt in bounds or nxt == len(wins)
        w = dict(w)
        kept = len(w["committed"])
        if last_of_pass:
            kept = PASS_BREAKS[nxt] if nxt in PASS_BREAKS else len(w["committed"]) - END_CUT[req]
        it += 1
        w.update(v=2, req=req, seq=req, iter=it, t_ns=1000 + it, kept=kept, emitted=kept, ends=last_of_pass, entry=is_entry,
                 fallback=bool(not is_entry and w["T"] == 1))
        w["pass"] = pn
        if is_entry:
            begins.append({"ev": "pass_begin", "req": req, "seq": req, "pass": pn, "session": 0, "t_ns": 1, "batch": False,
                           "n": report["requests"][names[req]]["usage"]["prompt_tokens"] if pn == 0 else w["pos"] + 1, "fold_p0": w["pos"],
                           "reply_from": -1 if pn == 0 else 1})
        lines.append(w)
    by = {}
    for w in lines:
        by.setdefault((w["req"], w["pass"]), []).append(w)
    out = []
    for w in lines:
        if w["entry"]:
            out.append(next(b for b in begins if b["req"] == w["req"] and b["pass"] == w["pass"]))
        out.append(w)
        if w["ends"]:
            g = by[(w["req"], w["pass"])]
            last_pass = max(p for (r, p) in by if r == w["req"])
            out.append({"ev": "pass_end", "req": w["req"], "seq": w["req"], "pass": w["pass"], "session": 0, "t_ns": 2, "batch": False, "end_p": w["pos"] + w["kept"],
                        "produced": sum(x["emitted"] for x in g), "windows": len(g), "offered": 0, "accepted": 0,
                        "finish": "stop" if w["pass"] == last_pass else "length"})
    return out, report


def dump(recs):
    return "\n".join(json.dumps(x, separators=(",", ":")) for x in recs) + "\n"


def test_legacy_h02_derives_the_cause_per_request():
    prop, rep, so, rs = texts()
    r = dr.reconcile_requests(prop, rep, so, rs)
    assert r["mode"] == "legacy" and r["pass"] is False and any("no request/pass identities" in x for x in r["reasons"])
    t = r["totals"]
    assert (t["logged_committed"], t["pass_boundary_cut"], t["end_cut"], t["injected"], t["delivered_client"]) == (1076, 3, 7, 16, 1082)
    assert t["logged_committed"] - t["pass_boundary_cut"] - t["end_cut"] + t["injected"] == t["delivered_client"]
    assert 1076 + 14 - 1 - 7 == 1082                                         # the directive's arithmetic: 14 = 16 injected - 2 cut, 1 = the cut pick logged twice
    rq = r["requests"]
    assert [(rq[k]["injected"], rq[k]["pass_boundary_cut"], rq[k]["end_cut"], rq[k]["pass_count"]) for k in "0123"] == [(0, 0, 2, 1), (16, 2, 2, 2), (0, 0, 2, 1), (0, 1, 1, 2)]
    assert all(rq[k]["delivered_model"] == rq[k]["delivered_client"] == rq[k]["delivered_server"] for k in "0123")
    assert rq["3"]["cut_rederived_by_next_pass"] == 1                        # the dropped pick 8868 is derived again as the first token of the continuation pass
    assert rq["1"]["attribution"].startswith("derived")
    assert r["log"]["window_decision_records"] == 221 and r["log"]["duplicate_window_ids"] == 0


def test_v2_log_closes_every_request_exactly():
    recs, rep = build_v2()
    _, _, so, rs = texts()
    r = dr.reconcile_requests(dump(recs), rep, so, rs)
    assert r["mode"] == "v2" and r["pass"] is True, r["reasons"]
    assert r["totals"]["emitted"] + r["totals"]["injected"] == r["totals"]["delivered_client"] == 1082
    assert [r["requests"][k]["injected"] for k in "0123"] == [0, 16, 0, 0]
    assert [r["requests"][k]["pass_count"] for k in "0123"] == [1, 2, 1, 2]
    assert r["requests"]["1"]["direct_decode_fallback_windows"] == 5 and r["requests"]["1"]["entry_windows"] == 2
    assert r["log"]["windows_without_decision_expected"] == 6               # four request starts and two pass re-entries


def mutate(fn):
    recs, rep = build_v2()
    fn(recs, rep)
    _, _, so, rs = texts()
    return dr.reconcile_requests(dump(recs), rep, so, rs)


def wins_of(recs):
    return [x for x in recs if "ev" not in x]


def test_a_skipped_window_record_fails():
    r = mutate(lambda recs, rep: recs.remove(wins_of(recs)[50]))
    assert r["pass"] is False and any("skipped records" in x for x in r["reasons"])


def test_an_overlapping_duplicate_record_fails():
    def f(recs, rep):
        w = wins_of(recs)[50]
        recs.insert(recs.index(w) + 1, copy.deepcopy(w))
    r = mutate(f)
    assert r["pass"] is False and any("duplicate window id" in x for x in r["reasons"])


def test_a_missing_pass_end_or_begin_fails():
    r = mutate(lambda recs, rep: recs.remove(next(x for x in recs if x.get("ev") == "pass_end" and x["req"] == 1 and x["pass"] == 0)))
    assert r["pass"] is False and any("no pass_end" in x for x in r["reasons"])
    r = mutate(lambda recs, rep: recs.remove(next(x for x in recs if x.get("ev") == "pass_begin" and x["req"] == 3 and x["pass"] == 1)))
    assert r["pass"] is False and any("no pass_begin" in x for x in r["reasons"])


def test_an_untracked_injection_fails_the_delivered_identity():
    def f(recs, rep):
        b = next(x for x in recs if x.get("ev") == "pass_begin" and x["req"] == 1 and x["pass"] == 1)
        b["fold_p0"] -= 4                                                       # the injected tokens shrink by 4: delivered no longer closes
    r = mutate(f)
    assert r["pass"] is False and any("the client was delivered 430" in x for x in r["reasons"])


def test_a_wrong_client_count_fails():
    def f(recs, rep):
        rep["requests"]["co-roman"]["usage"]["completion_tokens"] = 239
    r = mutate(f)
    assert r["pass"] is False and any("req 2" in x and "delivered 239" in x for x in r["reasons"])


def test_a_cut_window_that_does_not_end_the_pass_fails():
    def f(recs, rep):
        w = wins_of(recs)[10]
        w["kept"] = w["emitted"] = len(w["committed"]) - 1
    r = mutate(f)
    assert r["pass"] is False and any("did not end the pass" in x for x in r["reasons"])


def test_pass_end_produced_must_equal_what_the_windows_sent():
    def f(recs, rep):
        next(x for x in recs if x.get("ev") == "pass_end" and x["req"] == 0)["produced"] += 1
    r = mutate(f)
    assert r["pass"] is False and any("pass_end says" in x for x in r["reasons"])


def test_a_non_dflash2_source_fails():
    r = mutate(lambda recs, rep: wins_of(recs)[3].__setitem__("source", "lookup"))
    assert r["pass"] is False and any("only dflash2" in x for x in r["reasons"])


def test_a_continuity_break_inside_a_pass_fails():
    r = mutate(lambda recs, rep: wins_of(recs)[40].__setitem__("pos", wins_of(recs)[40]["pos"] + 3))
    assert r["pass"] is False and any("starts at" in x for x in r["reasons"])


def test_instrumentation_leaves_the_drafter_untouched_token_for_token():
    recs, _ = build_v2()
    on = dump(recs)
    off = (F / "proposals.jsonl").read_text()                                    # the v1 log: what the same windows wrote without identities
    c = dr.compare_runs(off, on)
    assert c["windows_off"] == c["windows_on"] == 227 and c["identical"] is True
    assert c["v1_fields_only_off"] is True and c["pass"] is True
    bad = [json.loads(x) for x in on.splitlines() if '"ev"' not in x]
    bad[100]["proposals"][2] += 1
    c = dr.compare_runs(off, dump(bad))
    assert c["pass"] is False and c["first_difference"]["window_index"] == 100 and c["first_difference"]["field"] == "proposals"
    assert dr.compare_runs(off, "")["pass"] is False


def test_the_cpp_golden_identity_line_parses():
    line = ('{"window":7,"session":0,"pos":4096,"T":4,"source":"dflash2","corrupted":false,"anchor":11,"proposals":[5,6,9],"target_rows":[5,6,7,8],'
            '"sampled":[5,6,7,8],"accepted":2,"reject_row":2,"committed":[5,6,7],"verify_rows":[0,1,2,3],"v":2,"req":3,"seq":2,"pass":1,"iter":41,"t_ns":99,'
            '"kept":3,"emitted":3,"ends":true,"entry":false,"fallback":false}')
    wins, evs, bad = dr.split_records(line + '\n{"ev":"pass_begin","req":3,"seq":2,"pass":1,"session":0,"t_ns":7,"batch":false,"n":341,"fold_p0":340,"reply_from":325}\n')
    assert len(wins) == 1 and len(evs) == 1 and not bad and dr._is_v2(wins) and dr._kept(wins[0]) == 3


def test_cli_requests_and_compare(tmp_path):
    out = tmp_path / "r.json"
    assert dr.main(["requests", "--proposals", str(F / "proposals.jsonl"), "--report", str(F / "report.json"), "--stdout", str(F / "server.stdout"), "--json", str(out)]) == 1
    assert json.loads(out.read_text())["mode"] == "legacy"
    recs, rep = build_v2()
    (tmp_path / "v2.jsonl").write_text(dump(recs))
    (tmp_path / "rep.json").write_text(json.dumps(rep))
    assert dr.main(["requests", "--proposals", str(tmp_path / "v2.jsonl"), "--report", str(tmp_path / "rep.json"), "--stdout", str(F / "server.stdout"),
                    "--reasons", str(F / "reasons-decisions.jsonl")]) == 0
    assert dr.main(["compare", "--off", str(F / "proposals.jsonl"), "--on", str(tmp_path / "v2.jsonl")]) == 0
    assert dr.main(["requests", "--proposals", str(tmp_path / "nope"), "--report", str(tmp_path / "rep.json")]) == 1
def test_done_lines_follow_execution_order_not_the_order_of_the_report():
    """FLIGHTCHECK certification finding (D1-A): task_eval writes report.json requests sorted by task id while it executes in task-list order, so the i-th server done line belongs to
    the i-th ENGINE request, not to the i-th report entry. Closing a request against the wrong done line failed every reconciliation of a graded run whose ids sort differently."""
    recs, rep = build_v2()
    _, _, so, rs = texts()
    shuffled = dict(rep, requests=dict(reversed(list(rep["requests"].items()))))
    r = dr.reconcile_requests(dump(recs), shuffled, so, rs)
    assert r["pass"] is True, r["reasons"]
    assert [r["requests"][k]["client_name"] for k in "0123"] == list(rep["requests"])
    assert all(r["requests"][k]["delivered_server"] == r["requests"][k]["delivered_client"] for k in "0123")
def test_a_done_line_that_belongs_to_another_prompt_is_refused():
    recs, rep = build_v2()
    _, _, so, rs = texts()
    lines = so.splitlines()
    idx = [i for i, x in enumerate(lines) if " done " in x]
    lines[idx[0]], lines[idx[1]] = lines[idx[1]], lines[idx[0]]
    r = dr.reconcile_requests(dump(recs), rep, "\n".join(lines) + "\n", rs)
    assert r["pass"] is False and any("done line" in x for x in r["reasons"])

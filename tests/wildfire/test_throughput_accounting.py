"""Canonical throughput accounting: synthetic fixtures for the five failure modes of the ~2x defect, and the real Campaign H cells (fixtures/campaign_h)."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import agent_load as al  # noqa: E402
import gridlock_report as gr  # noqa: E402
import h_evidence as he  # noqa: E402
import throughput_accounting as ta  # noqa: E402
FX = ROOT / "tests" / "wildfire" / "fixtures" / "campaign_h"
def synth(key, t_submit, *, reasoning, content, rate, ttft=0.2, per_event=1.0, level=1, burst=0, pattern="conc", finish="length", pp=50):
    """One request of a thinking model: `reasoning` tokens are generated first and never streamed, then `content` tokens streamed `per_event` tokens per event, all at
    the server decode rate `rate`. Returns (record, done line)."""
    tg = reasoning + content
    t_dec = t_submit + ttft
    t_end = t_dec + tg / rate
    first = t_dec + reasoning / rate
    n_ev = max(1, round(content / per_event))
    step = (t_end - first) / n_ev
    stamps = [first + step * i for i in range(n_ev)]
    rec = {"agent": 0, "level": level, "burst": burst, "key": key, "pattern": pattern, "item": "x", "t_submit": t_submit, "t_end": t_end, "stamps": stamps,
           "completion_tokens": tg, "prompt_tokens": pp, "finish_reason": finish, "ok": True}
    done = f"[server] s1 done  pp={pp}/0c {ttft}s  tg={tg} {rate}t/s  ttft={ttft}s  end={'length' if finish == 'length' else 'stop'}\n"
    return rec, done
def cell(*reqs):
    return [r for r, _ in reqs], "".join(d for _, d in sorted(reqs, key=lambda x: x[0]["t_end"]))
def v1_rate(rec):
    """The retired figure: usage tokens over [first content event, end]."""
    return rec["completion_tokens"] / (rec["t_end"] - rec["stamps"][0])
# 1. thinking-token timing ------------------------------------------------------------------------------------------------------------------------------
def test_thinking_tokens_before_the_first_event_are_inside_the_server_interval_not_the_stream_interval():
    r, d = synth("a", 0.0, reasoning=200, content=200, rate=250.0)
    assert v1_rate(r) == pytest.approx(500.0, rel=0.01)                      # the retired figure: twice the server rate
    out = ta.cell_report([r], d)
    assert out["levels"]["conc:1"]["aggregate_tok_s_median"] == pytest.approx(250.0, rel=0.01)
    a = ta.account_cell([r], d)[0]
    assert a["basis"] == "server_decode_interval" and a["generated_tokens"] == 400 and a["generated_source"] == "server_done_line"
    assert a["decode_interval"][0] == pytest.approx(0.2) and a["decode_interval"][1] == pytest.approx(r["t_end"])
    assert a["prefill_interval"] == (0.0, 0.2) and a["prefill_tokens"] == 50
def test_the_defect_is_not_a_constant_factor_of_two():
    ratios = []
    for reasoning, content in ((200, 200), (100, 300), (0, 400), (300, 100)):
        r, d = synth("a", 0.0, reasoning=reasoning, content=content, rate=250.0)
        ratios.append(v1_rate(r) / ta.cell_report([r], d)["levels"]["conc:1"]["aggregate_tok_s_median"])
    assert ratios == pytest.approx([2.0, 400 / 300, 1.0, 4.0], rel=0.02)     # tg / content tokens: dividing by two would be wrong for three of the four
def test_reasoning_count_sources_are_labelled():
    r, d = synth("a", 0.0, reasoning=200, content=200, rate=250.0, ttft=0.2)
    one = ta.account_cell([r], d, one_token_per_event=True)[0]
    assert one["reasoning_tokens"] == 200 and one["reasoning_source"] == "generated_minus_events_exact" and one["visible_tokens"] == 200
    est = ta.account_cell([r], d)[0]
    assert est["reasoning_source"].endswith("inferred") and est["reasoning_tokens"] == pytest.approx(200, abs=2)
    usage = ta.account_cell([r], d, reasoning={"a": 190})[0]
    assert usage["reasoning_tokens"] == 190 and usage["reasoning_source"] == "usage_field" and usage["delivered_tokens"] == 210
    bare = ta.account_cell([r], None)[0]                                    # no server line, no reasoning count: visible is the event count, a labelled lower bound
    assert bare["basis"] == "stream_visible" and bare["visible_tokens"] == 200 and "visible_is_event_count_lower_bound" in bare["flags"]
# 2. streamed-event coalescing --------------------------------------------------------------------------------------------------------------------------
def test_coalesced_events_do_not_change_the_server_basis_rate():
    one, d1 = synth("a", 0.0, reasoning=200, content=200, rate=400.0, per_event=1.0)
    many, d2 = synth("a", 0.0, reasoning=200, content=200, rate=400.0, per_event=2.5)    # MTP: a round delivers several tokens in one event
    for r, d in ((one, d1), (many, d2)):
        assert ta.cell_report([r], d)["levels"]["conc:1"]["aggregate_tok_s_median"] == pytest.approx(400.0, rel=0.01)
    a = ta.account_cell([many], d2)[0]
    assert a["stream_events"] == 80 and a["tokens_per_event"] == pytest.approx(2.5, rel=0.05) and a["generated_tokens"] == 400
    assert "delivery_not_execution" in a["flags"] or a["stream_events"] < a["visible_tokens"]
def test_without_a_server_line_coalescing_makes_the_event_count_a_lower_bound_never_an_overcount():
    many, _ = synth("a", 0.0, reasoning=200, content=200, rate=400.0, per_event=2.5)
    a = ta.account_cell([many], None)[0]
    assert a["numerator"] == 80 < 200 and "visible_is_event_count_lower_bound" in a["flags"]
# 3. multiple requests, warmup and drain cohorts ----------------------------------------------------------------------------------------------------------
def test_multiple_requests_clip_to_the_window_and_report_cohorts():
    reqs = [synth(f"r{i}", t, reasoning=100, content=100, rate=200.0, level=1, burst=i) for i, t in enumerate((0.0, 5.0, 10.0, 15.0))]
    rs, text = cell(*reqs)
    accs = ta.account_cell(rs, text)
    w = ta.aggregate(accs, 5.0, 15.0)                                        # r0 is warmup (before), r1 and r2 measured, r3 drain
    assert w["cohorts"]["measured"] == 2 and w["cohorts"]["drain"] == 0 and w["requests_overlapping"] == 2
    assert w["committed_tokens_in_window"] == pytest.approx(400.0)
    assert w["tok_per_decode_active_s"] == pytest.approx(200.0, rel=0.01)    # tokens over the union of the two decode intervals (2 x 1.0 s), not the 10 s window
    assert w["tok_per_window_s"] == pytest.approx(40.0, rel=0.01)
    w2 = ta.aggregate(accs, 4.0, 11.0)                                       # r0 ended before; r1 fully inside; r2 starts at 10.0, 0.8 s of its 1.0 s decode inside
    assert w2["cohorts"] == {"warmup": 0, "measured": 2, "drain": 0}
    assert w2["committed_tokens_in_window"] == pytest.approx(200.0 + 200 * 0.8 / 1.0, rel=0.02)
    assert w2["numerators_whole_requests"]["completions"] == 2 and w2["numerators_whole_requests"]["generated"] == 400
def test_a_cohort_straddling_the_boundary_is_counted_once_and_clipped():
    rs, text = cell(synth("a", 8.0, reasoning=100, content=100, rate=100.0))        # decode 8.2 .. 10.2
    accs = ta.account_cell(rs, text)
    assert ta.aggregate(accs, 0.0, 9.2)["committed_tokens_in_window"] == pytest.approx(100.0, rel=0.01)
    assert ta.aggregate(accs, 9.2, 20.0)["committed_tokens_in_window"] == pytest.approx(100.0, rel=0.01)
    assert ta.aggregate(accs, 0.0, 9.2)["cohorts"]["measured"] == 1 and ta.aggregate(accs, 9.2, 20.0)["cohorts"]["warmup"] == 1
def test_a_cold_first_request_is_flagged_and_unmatched_lines_never_shift():
    cold, _ = synth("a", 0.0, reasoning=100, content=100, rate=200.0)
    cold["t_end"] += 8.0                                                    # 8 s the server's own numbers do not cover
    cold["stamps"] = [t + 8.0 for t in cold["stamps"]]
    warm, _ = synth("b", 20.0, reasoning=100, content=100, rate=200.0, burst=1)
    text = "[server] s1 done  pp=50/0c 0.2s  tg=200 200.0t/s  ttft=0.2s  end=length\n" * 2
    accs = ta.account_cell([cold, warm], text)
    assert "cold_init" in [f for f in accs[0]["flags"]] and "cold_init" not in accs[1]["flags"] and accs[0]["unaccounted_s"] == pytest.approx(8.0, abs=0.05)
    wrong = dict(warm, completion_tokens=199)
    assert "server_line_unmatched" in ta.account_cell([wrong], text)[0]["flags"] and ta.account_cell([wrong], text)[0]["basis"] == "stream_visible"
# 4. EOS truncation ---------------------------------------------------------------------------------------------------------------------------------------
def test_eos_before_the_budget_uses_the_servers_generated_count_not_max_tokens():
    r, d = synth("a", 0.0, reasoning=120, content=17, rate=250.0, finish="stop")    # 137 tokens, EOS well under the 512 budget
    assert "end=stop" in d
    a = ta.account_cell([r], d)[0]
    assert a["generated_tokens"] == 137 and a["end_reason"] == "stop" and a["numerator"] == 137
    assert ta.cell_report([r], d)["levels"]["conc:1"]["aggregate_tok_s_median"] == pytest.approx(250.0, rel=0.02)
def test_length_truncation_and_eos_requests_in_one_burst_share_the_union():
    full, d1 = synth("a", 0.0, reasoning=100, content=100, rate=200.0, level=2)
    eos, d2 = synth("b", 0.0, reasoning=60, content=20, rate=200.0, level=2, finish="stop")
    rs, text = cell((full, d1), (eos, d2))
    b = ta.cell_report(rs, text)["bursts"][0]
    assert b["tokens_in_saturation_window"] == pytest.approx(80.0 + 80 * 0 + 200 * (0.4 / 1.0), rel=0.03)     # window = the shorter request's whole decode (0.4 s)
    assert b["aggregate_tok_s"] == pytest.approx(b["tokens_in_saturation_window"] / b["saturation_window_s"])
# 5. overlapping sessions ---------------------------------------------------------------------------------------------------------------------------------
def test_overlapping_sessions_share_one_union_of_seconds():
    rs, text = cell(*(synth(f"s{i}", 0.0, reasoning=200, content=200, rate=250.0, level=4, burst=0) for i in range(4)))
    rs = [dict(r, agent=i) for i, r in enumerate(rs)]
    b = ta.cell_report(rs, text)["bursts"][0]
    assert b["overlap"] == pytest.approx(1.0) and b["overlap_ok"] and b["aggregate_tok_s"] == pytest.approx(4 * 250.0, rel=0.01)    # 4 x 250, not 4 x 500
    assert ta.aggregate(ta.account_cell(rs, text), 0.0, 10.0)["decode_active_s"] == pytest.approx(1.6, rel=0.01)                     # one 1.6 s union, not 4 x 1.6
def test_staggered_sessions_fail_the_overlap_gate_whatever_the_nominal_count():
    a, da = synth("a", 0.0, reasoning=100, content=100, rate=100.0, level=2)         # decode 0.2 .. 2.2
    b, db = synth("b", 1.6, reasoning=100, content=100, rate=100.0, level=2)         # decode 1.8 .. 3.8: 0.4 s together of 3.6 s
    rs, text = cell((a, da), (b, db))
    bb = ta.cell_report(rs, text)["bursts"][0]
    assert bb["saturation_window_s"] == pytest.approx(0.4, abs=0.01) and bb["overlap"] == pytest.approx(0.4 / 3.6, abs=0.01) and not bb["overlap_ok"]
    lv = ta.cell_report(rs, text)["levels"]["conc:2"]
    assert lv["valid_bursts"] == 0 and lv["aggregate_tok_s_median"] is None and lv["aggregate_tok_s_all_median"] is not None
def test_sessions_that_never_overlap_have_no_saturation_window():
    a, da = synth("a", 0.0, reasoning=10, content=10, rate=100.0, level=2)
    b, db = synth("b", 5.0, reasoning=10, content=10, rate=100.0, level=2)
    assert ta.cell_report(*cell((a, da), (b, db)))["bursts"][0]["saturation_window"] is None
# server-side counters -------------------------------------------------------------------------------------------------------------------------------------
def iters(n, active, rows, dur_ns=3_000_000, gap_ns=100_000, t0=1_000_000_000, prefill=0, start_iter=0):
    out, t = [], t0
    for i in range(n):
        out.append({"ev": "iter", "iter": start_iter + i, "window": 0, "path": "solo", "t_ns": t, "t_end_ns": t + dur_ns, "active_count": active, "packed_rows": rows, "prefill_tokens": prefill})
        t += dur_ns + gap_ns
    return out
def test_sched_rate_is_rows_per_busy_second_only_with_speculation_off():
    rec = iters(100, 1, 1) + iters(100, 2, 2, t0=2_000_000_000, start_iter=100) + iters(3, 1, 1, t0=3_000_000_000, prefill=256, start_iter=200)
    s = ta.sched_rate(rec, spec_off=True)
    assert s["by_active_count"]["1"]["committed_tok_per_busy_s"] == pytest.approx(1 / 0.003) and s["by_active_count"]["2"]["committed_tok_per_busy_s"] == pytest.approx(2 / 0.003)
    assert s["prefill_iterations_excluded"] == 3 and s["by_active_count"]["1"]["iterations"] == 100
    assert ta.sched_rate(rec, spec_off=False)["by_active_count"]["1"]["committed_tokens"] is None
def test_live_totals_parse_the_servers_own_aggregate():
    t = "[server] live | s3 tg=236/512 254.0t/s | s4 tg=223/512 266.9t/s | total 521t/s\n[server] live | s1 tg=359/512 395.0t/s | total 395t/s\n"
    assert ta.live_totals(t) == [{"sessions": 2, "total_tok_s": 521.0}, {"sessions": 1, "total_tok_s": 395.0}]
# migrated analyzers ---------------------------------------------------------------------------------------------------------------------------------------
def test_agent_load_burst_metrics_use_the_canonical_interval():
    a, da = synth("a", 0.0, reasoning=200, content=200, rate=250.0, level=2)
    b, db = synth("b", 0.0, reasoning=200, content=200, rate=250.0, level=2)
    done = al.server_done(da + db)
    m = al.burst_metrics([a, b], done, 2)
    assert m["accounting_version"] == 3 and m["aggregate_tok_s_in_saturation_window"] == pytest.approx(500.0, rel=0.01) and m["overlap"] == pytest.approx(1.0)
    assert m["server_decode_tok_s_per_request"] == [250.0, 250.0]
    assert al.saturation_window([a, b], done) == pytest.approx((0.2, a["t_end"]), abs=0.01)
def test_gridlock_report_is_canonical_with_server_lines_and_labelled_uncorrected_without():
    r, d = synth("a", 0.0, reasoning=200, content=200, rate=250.0)
    on = gr.analyze_cell([r], None, None, d)["patterns"]["conc"]["levels"][1]
    off = gr.analyze_cell([r], None)["patterns"]["conc"]["levels"][1]
    assert on["accounting"] == "canonical_v2" and on["output_tok_per_decode_active_s"] == pytest.approx(250.0, rel=0.01)
    assert off["accounting"] == "uncorrected_v1_no_server_lines" and off["output_tok_per_decode_active_s"] == pytest.approx(500.0, rel=0.01)
def test_h_evidence_recomputes_from_requests_and_rejects_an_uncorrected_report(tmp_path):
    r, d = synth("a", 0.0, reasoning=200, content=200, rate=250.0)
    r2, d2 = synth("b", 3.0, reasoning=200, content=200, rate=250.0, burst=1)
    cdir = tmp_path / "c1"
    cdir.mkdir()
    (cdir / "requests.json").write_text(json.dumps([r, r2]))
    (cdir / "server.stdout").write_text(d + d2)
    stale = {"bursts": [{"level": 1, "aggregate_tok_s_in_saturation_window": 500.0, "overlap": 1.0, "server_decode_tok_s_per_request": [250.0]}] * 2}
    s = he.level_summary(stale, 1, cdir)
    assert s["accounting_source"] == "canonical_recomputed_from_requests" and s["aggregate_tok_s"] == pytest.approx(250.0, rel=0.01) and s["valid"]
    bare = he.level_summary(stale, 1, tmp_path / "missing")
    assert bare["accounting_source"] == "report_uncorrected_v1" and not bare["valid"] and bare["aggregate_tok_s"] is None
    fresh = {"bursts": [{"level": 1, "accounting_version": 2, "aggregate_tok_s_in_saturation_window": 250.0, "overlap": 1.0, "server_decode_tok_s_per_request": [250.0]}] * 2}
    assert he.level_summary(fresh, 1, tmp_path / "missing")["aggregate_tok_s"] == 250.0
# the real Campaign H cells -----------------------------------------------------------------------------------------------------------------------------------
def real(name):
    d = FX / name
    return json.loads((d / "requests.json").read_text()), (d / "server.stdout").read_text()
def test_real_h04_s0_aggregate_is_the_server_rate_not_twice_it():
    recs, text = real("h04-conc-s0-off-upgl")
    out = ta.cell_report(recs, text, one_token_per_event=True)
    lv = out["levels"]
    assert lv["conc:1"]["aggregate_tok_s_median"] == pytest.approx(302.2, abs=0.2) and lv["conc:1"]["per_request_server_tok_s_median"] == pytest.approx(302.2, abs=0.2)
    assert lv["conc:2"]["aggregate_tok_s_median"] == pytest.approx(461.3, abs=0.5) and lv["conc:4"]["aggregate_tok_s_median"] == pytest.approx(685.3, abs=0.5)
    assert all(b["overlap"] >= 0.8 for b in out["bursts"]) and out["flags"] == ["cold_init"]
    accs = ta.account_cell(recs, text, one_token_per_event=True)
    assert all(a["reasoning_tokens"] == 256 and a["visible_tokens"] == 256 and a["stream_events"] == 256 for a in accs)     # 512 = 256 reasoning + 256 streamed
def test_real_h05_mtp2_two_session_aggregate_matches_the_servers_own_live_total():
    recs, text = real("h05-conc-mtp2-off-upgl")
    lv = ta.cell_report(recs, text)["levels"]
    two = [t["total_tok_s"] for t in ta.live_totals(text) if t["sessions"] == 2]
    assert two and lv["conc:2"]["aggregate_tok_s_median"] == pytest.approx(518.8, abs=0.5)
    assert min(two) * 0.9 < lv["conc:2"]["aggregate_tok_s_median"] < max(two) * 1.1                  # the server's own `total` line, never twice it
    assert lv["conc:1"]["aggregate_tok_s_median"] == pytest.approx(lv["conc:1"]["per_request_server_tok_s_median"], rel=0.01)

"""GRIDLOCK timing-boundary accounting: synthetic cases and the real Campaign G requests (fixtures/campaign_g)."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gridlock_accounting as ga  # noqa: E402
import gridlock_report as gr  # noqa: E402
FX = ROOT / "tests" / "wildfire" / "fixtures" / "campaign_g"
def cell(name):
    return json.loads((FX / name / "requests.json").read_text()), (FX / name / "server.stdout").read_text()
def line(pp, tg, rate, ttft=0.2, end="length"):
    return f"[server] s1 done  pp={pp}/0c 0.2s  tg={tg} {rate}t/s  ttft={ttft}s  end={end}\n"
def req(k, ts, te, stamps, tg, pp=50, level=1, burst=0):
    return {"agent": 0, "level": level, "burst": burst, "key": k, "pattern": "decode", "t_submit": ts, "t_end": te, "stamps": stamps, "completion_tokens": tg,
            "prompt_tokens": pp, "ok": True}
def test_union_is_not_a_sum():
    assert ga.union([(0, 4), (2, 6), (10, 11)]) == 7.0 and ga.union([(1, 1)]) == 0.0
def test_synthetic_hidden_tokens_are_outside_the_visible_interval():
    # 100 tokens at 100 t/s: 40 hidden before the first event, 60 events one token each at 10 ms
    st = [1.0 + 0.01 * i for i in range(60)]
    r = req("a", 0.0, 1.6, st, 100)
    out = ga.analyze_cell([r], line(50, 100, 100.0, ttft=0.0))
    x = out["per_request"][0]
    assert x["client_visible"]["tokens_generated_before_first_stamp"] == 41 and "numerator_outside_interval" in x["flags"]
    assert x["client_visible"]["tok_s_uncorrected"] == pytest.approx(100 / 0.6)
    assert x["client_visible"]["tok_s_attributable"] == pytest.approx(59 / 0.6)
    assert x["server_decode"]["start"] == pytest.approx(0.6) and x["server_decode"]["tokens"] == 100
def test_burst_delivery_is_flagged_as_delivery_not_execution():
    st = [1.0 + 0.001 * i for i in range(50)]          # 50 events in 49 ms but the server decodes at 100 t/s
    out = ga.analyze_cell([req("a", 0.0, 1.05, st, 51)], line(50, 51, 100.0, ttft=0.0))
    assert "delivery_not_execution" in out["per_request"][0]["flags"]
def test_unmatched_server_line_is_never_shifted():
    out = ga.analyze_cell([req("a", 0.0, 2.0, [1.0, 1.5], 99)], line(50, 100, 100.0))
    assert out["matched"] == 0 and "server_line_unmatched" in out["per_request"][0]["flags"] and "server_decode" not in out["per_request"][0]
def test_cold_first_request_is_separated_from_warmed_decode():
    a = req("a", 0.0, 10.3, [9.5 + 0.0031 * i for i in range(256)], 512)
    b = req("b", 12.3, 14.1, [13.3 + 0.0031 * i for i in range(256)], 512, burst=1)
    out = ga.analyze_cell([a, b], line(50, 512, 312.9) + line(50, 512, 312.9))
    lv = out["patterns"]["decode"][1]
    assert lv["cold_bursts"] == [0] and lv["cold_init_s_inferred"] == pytest.approx(10.3 - 0.2 - 512 / 312.9)
    assert lv["warmed"]["server_decode_union"]["tok_s"] == pytest.approx(312.9) and lv["warmed"]["bursts"] == 1
    assert lv["all"]["whole_request_wall"]["tok_s"] < 100
def test_overlapping_sessions_use_the_union_not_the_sum():
    rs = [req("a", 0.0, 10.0, [4.0, 10.0], 100, level=2), req("b", 0.0, 10.0, [4.0, 10.0], 100, level=2)]
    out = ga.analyze_cell(rs, line(50, 100, 20.0, ttft=0.0) * 2)
    assert out["patterns"]["decode"][2]["all"]["server_decode_union"]["seconds"] == pytest.approx(5.0)       # [5, 10] for both, counted once
    assert out["patterns"]["decode"][2]["all"]["server_decode_union"]["tok_s"] == pytest.approx(40.0)
def test_real_gl_a_s0_624_is_hidden_thinking_tokens_and_283_is_whole_request():
    reqs, srv = cell("gl-a-s0-up")
    out = ga.analyze_cell(reqs, srv)
    assert out["matched"] == 26
    l1 = out["patterns"]["decode"][1]
    assert l1["all"]["uncorrected_decode_active"]["tok_s"] == pytest.approx(624.0, abs=0.05)
    assert l1["all"]["visible_decode_active"]["tok_s"] == pytest.approx(310.8, abs=0.2)
    assert l1["warmed"]["server_decode_union"]["tok_s"] == pytest.approx(311.7, abs=0.2)
    b1 = [x for x in out["per_request"] if x["level"] == 1 and x["burst"] == 1][0]
    assert b1["whole"]["tok_s"] == pytest.approx(282.6, abs=0.1)                        # the warm 283 tok/s: whole request incl. 0.2 s prefill
    assert b1["server_decode"]["tok_s"] == 311.7 and b1["client_visible"]["tokens_generated_before_first_stamp"] == 257 and b1["unaccounted_s"] == pytest.approx(0.0, abs=0.05)
    first = [x for x in out["per_request"] if x["level"] == 1 and x["burst"] == 0][0]
    assert "cold_init" in first["flags"] and first["cold_init_s_inferred"] == pytest.approx(8.47, abs=0.05) and first["tokens_per_event_raw"] == 2.0
    assert first["median_stamp_gap_ms"] == pytest.approx(3.1, abs=0.2)                  # about the server's 1/312.9 s: one token per event, not two
def test_real_gl_b_816_and_1332_are_the_same_numerator_defect():
    for name, unc, srv_rate in (("gl-b-s0-up", 816.4, 315.5), ("gl-b-mtp2-up", 1331.9, 448.5)):
        out = ga.analyze_cell(*cell(name))
        l1 = out["patterns"]["arrival"][1]
        assert out["matched"] == 26 and l1["all"]["uncorrected_decode_active"]["tok_s"] == pytest.approx(unc, abs=0.1)
        assert l1["warmed"]["server_decode_union"]["tok_s"] == pytest.approx(srv_rate, abs=0.1)
        assert l1["all"]["visible_decode_active"]["tok_s"] < 0.65 * unc and "cold_init" in l1["flags"]
def test_real_gl_c_has_per_request_rows_without_burst_aggregation():
    out = ga.analyze_cell(*cell("gl-c-s0-up"))
    assert out["completed"] == 64 and out["matched"] == 64 and out["patterns"] == {}
def test_default_report_is_unchanged_and_corrected_mode_adds_a_block(tmp_path):
    reqs, _ = cell("gl-a-s0-up")
    assert gr.analyze_cell(reqs, None)["patterns"]["decode"]["levels"][1]["output_tok_per_decode_active_s"] == pytest.approx(624.0, abs=0.05)
    d = tmp_path / "gl-a-s0-up"
    d.mkdir()
    (d / "requests.json").write_text(json.dumps(reqs))
    (d / "server.stdout").write_text(cell("gl-a-s0-up")[1])
    o1, o2 = tmp_path / "a.json", tmp_path / "b.json"
    assert gr.main(["--cell", str(d), "--out", str(o1)]) == 0 and gr.main(["--cell", str(d), "--out", str(o2), "--accounting", "corrected"]) == 0
    a, b = json.loads(o1.read_text()), json.loads(o2.read_text())
    assert "corrected_accounting" in b["gl-a-s0-up"] and "corrected_accounting" not in a["gl-a-s0-up"]
    b["gl-a-s0-up"].pop("corrected_accounting")
    assert a == b
# ---- CONVERGENCE: the numerator_outside_interval correction (common_saturation). Red first: these tests fail on the code before common_saturation existed.
def _staggered():
    """Two sessions, 1,000 tokens each at 100 t/s: A decodes in [0, 10], B in [6, 16]. Only [6, 10] has both decoding."""
    a = req("a", 0.0, 10.0, [0.5 + 0.1 * i for i in range(90)], 1000, level=2)
    b = dict(req("b", 5.8, 16.0, [6.0 + 0.1 * i for i in range(100)], 1000, level=2), agent=1)
    return [a, b], line(50, 1000, 100.0, ttft=0.0) * 2
def test_common_saturation_counts_only_tokens_inside_the_common_interval():
    reqs, srv = _staggered()
    lv = ga.analyze_cell(reqs, srv)["patterns"]["decode"][2]
    cs = lv["common_saturation"]["bursts"][0]
    assert cs["window"] == pytest.approx([6.0, 10.0]) and cs["incomplete"] is False
    assert [r["tokens_in_interval"] for r in cs["per_session"]] == pytest.approx([400.0, 400.0])
    assert cs["aggregate_tok_s"] == pytest.approx(200.0) and cs["tokens_outside_interval"] == pytest.approx(1200.0)
    assert lv["common_saturation"]["aggregate_tok_s_median"] == pytest.approx(200.0)
    assert cs["fairness_jain"] == pytest.approx(1.0) and cs["per_session"][0]["tok_s_in_interval"] == pytest.approx(100.0)
    # the historical column divides whole-request tokens by the union of the intervals: it counts the 1,200 outside tokens and reads 125, not the 200 of the interval both sessions share
    assert lv["all"]["server_decode_union"]["tok_s"] == pytest.approx(125.0)
def test_common_saturation_never_counts_more_than_rate_times_window():
    reqs, srv = _staggered()
    cs = ga.analyze_cell(reqs, srv)["patterns"]["decode"][2]["common_saturation"]["bursts"][0]
    for r in cs["per_session"]:
        assert r["tokens_in_interval"] <= r["server_decode_tok_s"] * cs["window_s"] + 1e-9
def test_common_saturation_without_a_server_line_is_incomplete_not_a_rate():
    reqs, _ = _staggered()
    cs = ga.analyze_cell(reqs, line(50, 1000, 100.0, ttft=0.0))["patterns"]["decode"][2]["common_saturation"]["bursts"][0]
    assert cs["incomplete"] is True and "aggregate_tok_s" not in cs
def test_common_saturation_sessions_that_never_overlap_have_no_interval():
    a, b = req("a", 0.0, 5.0, [1.0, 5.0], 500, level=2), dict(req("b", 6.0, 11.0, [7.0, 11.0], 500, level=2), agent=1)
    cs = ga.analyze_cell([a, b], line(50, 500, 100.0, ttft=0.0) * 2)["patterns"]["decode"][2]["common_saturation"]["bursts"][0]
    assert cs["incomplete"] is True and cs["window"] is None

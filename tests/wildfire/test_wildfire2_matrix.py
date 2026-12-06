"""Offline half of the G-versus-H reproduction matrix: actual overlapping decode, input throughput, validated work, latency."""
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import wildfire2_matrix as wm  # noqa: E402
def rec(i, level, t0, t1, key=None, tokens=100, prompt=50):
    return {"agent": i, "level": level, "burst": 0, "item": f"decode-{i}", "key": key or f"L{level}:0:{i}", "t_submit": t0, "t_end": t1, "stamps": [t0 + 0.2 + k * 0.01 for k in range(tokens // 2)],
            "completion_tokens": tokens, "prompt_tokens": prompt, "finish_reason": "length", "ok": True, "pattern": "decode"}
def test_mean_active_counts_executing_decodes_not_nominal_sessions():
    a = [{"decode_interval": (0.0, 10.0)}, {"decode_interval": (0.0, 10.0)}]
    assert wm.mean_active(a, (2.0, 8.0)) == pytest.approx(2.0)
    b = [{"decode_interval": (0.0, 5.0)}, {"decode_interval": (5.0, 10.0)}]            # two nominal sessions that never overlap
    assert wm.mean_active(b, (0.0, 10.0)) == pytest.approx(1.0)
    assert wm.mean_active(a, (3.0, 3.0)) is None
def test_level_rows_report_output_input_validated_and_latency_for_overlapping_sessions():
    recs = [rec(0, 2, 0.0, 10.0), rec(1, 2, 0.0, 10.0)]
    text = "[server] s0 done  pp=50/0c 0.2s 250.0t/s tg=100 10.0t/s ttft=0.2s end=length\n" * 2
    r = wm.level_rows(recs, text)["2"]
    assert r["valid_bursts"] == 1 and r["mean_active_decodes"] == pytest.approx(2.0, abs=0.05) and r["requests_validated_per_burst"] == 2 and r["validated_tokens_per_burst"] == 200
    assert r["output_tok_s_saturation"] == pytest.approx(20.0, rel=0.05) and r["latency_e2e_s_median"] == pytest.approx(10.0) and r["input_tok_s_prefill_union"] == pytest.approx(100 / 0.2)
    assert r["per_session_decode_tok_s_median"] == pytest.approx(10.0)
def test_a_burst_that_does_not_overlap_is_not_a_rate_source():
    recs = [rec(0, 2, 0.0, 5.0), rec(1, 2, 5.0, 10.0)]
    text = "[server] s0 done  pp=50/0c 0.2s 250.0t/s tg=100 20.0t/s ttft=0.2s end=length\n" * 2
    r = wm.level_rows(recs, text)["2"]
    assert r["valid_bursts"] == 0 and r["output_tok_s_saturation"] is None and "descriptive" in r["rate_basis"]
def test_existing_campaign_cells_reproduce_the_replay_figures():
    d = wm.build(ROOT / "results")
    g, h = d["cells"]["gl-a-s0-up"], d["cells"]["h04-conc-s0-off-upgl"]
    if g.get("evidence") != "sufficient" or h.get("evidence") != "sufficient":
        pytest.skip("raw Campaign G/H evidence not present")
    assert g["levels"]["2"]["output_tok_s_saturation"] == pytest.approx(81.4, abs=0.1) and h["levels"]["2"]["output_tok_s_saturation"] == pytest.approx(461.2, abs=0.1)
    assert g["levels"]["1"]["output_tok_s_saturation"] == pytest.approx(312.3, abs=0.1) and h["levels"]["1"]["output_tok_s_saturation"] == pytest.approx(302.2, abs=0.1)
    for c in (g, h):                                              # both overlap for real; identical token workload (50-token prompts, 512 generated, finish length)
        for lv in c["levels"].values():
            assert lv["mean_active_decodes"] >= 0.95 * (1 if lv is c["levels"]["1"] else 2) and lv["finish_reasons"] == ["length"]
    assert g["levels"]["2"]["prompt_tokens_each_first_burst"] == h["levels"]["2"]["prompt_tokens_each_first_burst"] == [50, 50]
    assert g["levels"]["2"]["validated_tokens_per_burst"] == h["levels"]["2"]["validated_tokens_per_burst"] == 1024

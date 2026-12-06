"""FIREBREAK agent_load.py (CPU): metric math, deterministic schedules, the width-fraction guard, and a short overlapping run against a chat stub."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tests" / "wildfire"))
import agent_load as al  # noqa: E402
import task_eval as te  # noqa: E402
from chat_stub import ChatStub  # noqa: E402
def mk(agent, t_submit, t_end, stamps, ctok, ok=True, key=None, item="st-person"):
    return {"agent": agent, "t_submit": t_submit, "t_end": t_end, "stamps": stamps, "completion_tokens": ctok, "ok": ok, "key": key or f"{agent}:{t_submit}", "item": item}
def test_jain_index_extremes():
    assert al.jain([5.0] * 6) == pytest.approx(1.0)
    assert al.jain([30.0, 0, 0, 0, 0, 0]) == pytest.approx(1 / 6)
    assert al.jain([0.0, 0.0]) is None
    assert 1 / 6 < al.jain([10, 10, 10, 10, 10, 1]) < 1.0
def test_percentiles_are_nearest_rank():
    xs = list(range(1, 101))
    assert al.pct(xs, 95) == 95 and al.pct(xs, 99) == 99 and al.pct([7], 99) == 7 and al.pct([], 50) is None
def test_metrics_on_canned_records():
    # window [10, 20): 6 agents, each with one request of 100 tokens whose 10 events are all inside the window
    recs = [mk(a, 11.0, 15.0, [11.5 + 0.1 * i for i in range(10)], 100, key=f"{a}:1") for a in range(6)]
    recs.append(mk(0, 5.0, 8.0, [6.0, 7.0], 50, key="0:0"))                   # before the window: not counted, no tokens inside
    m = al.compute_metrics(recs, 6, 10.0, 20.0, wall_s=36.0, graded_pass={f"{a}:1": a < 4 for a in range(6)})
    assert m["per_agent_tok_s"] == {str(a): 10.0 for a in range(6)} and m["aggregate_tok_s"] == pytest.approx(60.0)
    assert m["jain_fairness"] == pytest.approx(1.0) and m["requests_counted"] == 6
    assert m["ttft_ms"]["p50"] == pytest.approx(500.0) and m["latency_ms"]["p99"] == pytest.approx(4000.0)
    assert m["inter_token_ms"]["p95"] == pytest.approx(100.0, rel=1e-6)
    assert m["validated_tasks"] == 4 and m["graded_requests"] == 6
    assert m["validated_tasks_per_gpu_hour"] == pytest.approx(4 * 3600 / 36.0)     # wall time, not the window
def test_one_agent_taking_everything_gives_one_sixth():
    recs = [mk(0, 11.0, 15.0, [12.0, 13.0], 100)] + [mk(a, 11.0, 15.0, [], 0, ok=False) for a in range(1, 6)]
    m = al.compute_metrics(recs, 6, 10.0, 20.0, 40.0)
    assert m["jain_fairness"] == pytest.approx(1 / 6) and m["min_agent_over_mean"] == 0.0
def test_tokens_are_attributed_by_event_share_when_a_request_crosses_the_window_end():
    r = mk(0, 18.0, 25.0, [19.0, 19.5, 21.0, 22.0], 40)
    assert al.tokens_in_window(r, 10.0, 20.0) == pytest.approx(20.0)
def test_invalid_requests_never_count():
    recs = [mk(0, 11.0, 12.0, [11.5], 10, ok=False), mk(0, 12.0, 13.0, [12.5, 12.7], 10)]
    assert al.compute_metrics(recs, 1, 10.0, 20.0, 30.0)["requests_counted"] == 1
def test_schedules_are_deterministic_per_seed_and_differ_per_agent():
    a, b = al.agent_schedule(7, 0, 50), al.agent_schedule(7, 0, 50)
    assert a == b and a != al.agent_schedule(7, 1, 50) and a != al.agent_schedule(8, 0, 50)
    assert all(0.2 <= s["think_s"] <= 1.0 for s in a)
    ids = set(al.graded_ids()) | set(al.NOVEL_ITEMS)
    assert {s["item"] for s in al.agent_schedule(7, 2, 400)} <= ids
    assert all(t not in al.graded_ids() for t in ("rt-32k-d25", "rt-32k-d75"))
    novel = sum(1 for s in al.agent_schedule(7, 0, 400) if s["item"] in al.NOVEL_ITEMS)
    assert 80 < novel < 160                                                  # about 30 %
def test_every_scheduled_item_has_messages_and_a_token_limit():
    for item in al.graded_ids() + list(al.NOVEL_ITEMS):
        msgs, mx = al.request_for(item)
        assert msgs and mx > 0
def test_width_fraction_guard_marks_width_one_runs():
    log = "W 1 0 0 1.0 3.0 0.5\n" * 185 + "W 3 2 0 1.0 4.0 0.5\n" * 5          # the Q v2 six-session shape: 185 of 190 windows at width 1
    w = al.width_fraction(log)
    assert w["windows"] == 190 and w["wider_than_1"] == 5 and w["fraction"] == pytest.approx(5 / 190)
    assert al.cell_status(w, speculative=True) == "not_speculative_concurrency"
    assert al.cell_status(w, speculative=False) == "non_speculative_arm"
    good = al.width_fraction("W 4 3 0 1 3 0.5\n" * 40 + "W 1 0 0 1 3 0.5\n" * 20)
    assert al.cell_status(good, True) == "speculative_concurrency"
    assert al.cell_status(None, True) == "width_fraction_unknown"
def test_a_short_run_overlaps_six_agents_and_grades_tasks(tmp_path):
    def reply(msgs, mt):
        text = msgs[-1]["content"]
        return '{"name": "Marta Kowalski", "age": 41, "city": "Gdansk", "married": true}' if "Marta" in text else "x " * mt
    stub = ChatStub(token_delay=0.004, reply=reply, slots=6)
    url = stub.start()
    try:
        recs, (w0, w1), wall = al.run_load(url, 6, 5, warmup=0.2, measure=1.6, drain=0.3, think_scale=0.1)
    finally:
        stub.stop()
    assert {r["agent"] for r in recs} == set(range(6)) and wall >= 1.8
    counted = [r for r in recs if w0 <= r["t_submit"] < w1]
    assert counted and all(r["ok"] for r in recs)
    # overlap: at some instant more than three requests were in flight together
    events = sorted([(r["t_submit"], 1) for r in recs] + [(r["t_end"], -1) for r in recs])
    cur = peak = 0
    for _, d in events:
        cur += d
        peak = max(peak, cur)
    assert peak >= 4
    passed = al.grade_requests(recs, w0, w1)
    expect = sum(1 for r in counted if r["item"] == "st-person")
    assert sum(passed.values()) == expect
    m = al.compute_metrics(recs, 6, w0, w1, wall, passed)
    assert m["aggregate_tok_s"] > 0 and all(v > 0 for v in m["per_agent_tok_s"].values()) and 0 < m["jain_fairness"] <= 1.0
    assert m["validated_tasks"] == expect
def test_cli_writes_report_and_requests(tmp_path):
    stub = ChatStub(token_delay=0.0001, slots=6)
    url = stub.start()
    try:
        rc = al.main(["--base-url", url, "--out", str(tmp_path), "--warmup", "0.1", "--measure", "2.0", "--drain", "0.5"])
    finally:
        stub.stop()
    assert rc == 0
    rep = json.loads((tmp_path / "report.json").read_text())
    assert rep["cell_status"] == "non_speculative_arm" and rep["agents"] == 6 and rep["aggregate_tok_s"] > 0
    assert json.loads((tmp_path / "requests.json").read_text())
# ---- GRIDLOCK: server done lines, separated metrics, decode-saturation bursts ----------------------------------------------------------------
F06_DONE = (pathlib.Path(__file__).parent / "fixtures" / "f06-mtp2-server-done.stdout").read_text()     # Campaign F window 6, f06-agents6-mtp2-up (real lines)
def test_server_done_lines_parse_with_and_without_the_prefill_rate():
    d = al.server_done(F06_DONE)
    assert len(d) == 10
    assert d[0] == {"slot": 5, "prompt": 15702, "cached": 0, "prefill_s": 4.1, "prefill_tok_s": 3873.0, "generated": 26, "decode_tok_s": 5.2, "acc_pct": 83,
                    "tokens_per_window": 2.0, "ttft_s": 11.1, "end": "stop"}
    assert d[2]["prefill_tok_s"] is None and d[2]["generated"] == 363 and d[2]["decode_tok_s"] == 14.9
    assert al.server_done("[server] s1 done  pp=84/0c 11.3s  tg=105 868.5t/s acc=93% dl=6.6  ttft=11.4s  end=stop\n")[0]["decode_tok_s"] == 868.5
def test_union_never_sums_overlapping_intervals():
    assert al.union_s([(0, 10), (5, 15), (20, 25)]) == 20 and al.union_s([]) == 0 and al.union_s([(3, 3)]) == 0
def rq(agent, t0, t1, stamps, ctok, ptok, key):
    return dict(mk(agent, t0, t1, stamps, ctok, key=key), prompt_tokens=ptok)
def test_separated_metrics_keep_wall_decode_active_input_and_server_rates_apart():
    recs = [rq(0, 10.0, 20.0, [12.0 + i for i in range(8)], 80, 1000, "a"), rq(1, 10.0, 20.0, [12.0 + i for i in range(8)], 80, 2000, "b")]
    done = [{"slot": 1, "prompt": 2000, "cached": 500, "prefill_s": 1.0, "prefill_tok_s": None, "generated": 80, "decode_tok_s": 9.0, "acc_pct": None,
             "tokens_per_window": None, "ttft_s": 2.5, "end": "stop"},
            {"slot": 0, "prompt": 1000, "cached": 0, "prefill_s": 0.5, "prefill_tok_s": None, "generated": 80, "decode_tok_s": 11.0, "acc_pct": None,
             "tokens_per_window": None, "ttft_s": 1.0, "end": "stop"}]
    m = al.separated_metrics(recs, done, 10.0, 30.0, 2, {"windows": 10, "mean_ms": {"pre_ms": 2.0}})
    assert m["output_tokens"] == 160 and m["output_tok_per_wall_s"] == pytest.approx(8.0)
    # the two requests overlap: the union of their server decode intervals [20 - 80/9, 20] and [20 - 80/11, 20] is 80/9 s, not their 16.2 s sum; the tokens are the server's tg (the
    # reasoning tokens are inside that interval). Accounting v1 divided 160 by the 8 s from the first content event: 20 tok/s, over the server rate of each request.
    assert m["decode_active_s"] == pytest.approx(80 / 9) and m["output_tok_per_decode_active_s"] == pytest.approx(18.0)
    assert m["input_tokens"] == 2500 and m["input_tok_s"] == pytest.approx(125.0) and m["combined_tok_s"] == pytest.approx(133.0)
    assert m["server_decode_tok_s"]["n"] == 2 and m["server_decode_tok_s"]["p50"] == 9.0
    assert sorted([m["queueing_s"]["p50"], m["queueing_s"]["p95"]]) == [0.5, 1.5]
    assert m["no_request_in_flight_s"] == pytest.approx(10.0) and m["done_unmatched"] == 0 and m["drafting_s"] == pytest.approx(0.02)
    assert m["prefill_gpu_s"] is None and "nsys" in m["gpu_time_source"]
    assert al.separated_metrics(recs, [], 10.0, 30.0, 2)["done_unmatched"] == 2
def test_saturation_window_is_last_first_token_to_first_completion():
    burst = [rq(0, 0.0, 10.0, [1.0, 5.0, 9.0], 30, 50, "x"), rq(1, 0.0, 8.0, [3.0, 6.0, 7.5], 30, 50, "y")]
    assert al.saturation_window(burst) == (3.0, 8.0)
    b = al.burst_metrics(burst, [], 2)
    assert b["saturation_window_s"] == 5.0 and b["overlap"] == pytest.approx(5.0 / 9.0) and b["done_matched"] == 0
    assert al.saturation_window([rq(0, 0.0, 2.0, [1.0], 5, 5, "x"), rq(1, 0.0, 9.0, [3.0], 5, 5, "y")]) is None      # one finished before the other started
def test_burst_requests_are_short_prompt_decode_or_the_f06_mix():
    d = al.burst_requests("decode", 4, 0, 20260101)
    assert len(d) == 4 and all(mx == al.DECODE_MAX_NEW and len(m) == 1 for _, m, mx in d)
    a = al.burst_requests("arrival", 6, 1, 20260101)
    assert [x[0] for x in a] == [al.agent_schedule(20260101, i)[1]["item"] for i in range(6)]
    with pytest.raises(ValueError):
        al.burst_requests("bogus", 1, 0, 1)
def test_burst_cli_against_the_stub(tmp_path):
    stub = ChatStub(token_delay=0.001, slots=6)
    url = stub.start()
    try:
        rc = al.main(["--base-url", url, "--out", str(tmp_path), "--burst", "decode", "--levels", "1,2", "--repeats", "1"])
    finally:
        stub.stop()
    rep = json.loads((tmp_path / "report.json").read_text())
    assert rc == 0 and [b["level"] for b in rep["bursts"]] == [1, 2] and rep["separated"]["output_tokens"] > 0
    assert len(json.loads((tmp_path / "requests.json").read_text())) == 3

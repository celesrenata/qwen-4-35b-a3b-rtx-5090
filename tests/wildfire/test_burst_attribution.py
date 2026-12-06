"""FOXFIRE FLIGHTCHECK: burst-level accounting. A burst is matched against the done lines of its own request cohort, once per cell, one to one.
The A1/F/G/H defect: every burst was matched against the WHOLE cell's done-line list, so a later burst with the same (prompt, generated) lengths took the earlier
bursts' lines (their rates), and an ambiguous or missing line was silently replaced by a neighbour. Ambiguity now fails closed (rates are null, never guessed)."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "wildfire"))
import agent_load as al  # noqa: E402
import throughput_accounting as ta  # noqa: E402


def done_line(slot, prompt, gen, rate, ttft=0.5, cached=0, end="stop"):
    return f"[server] s{slot} done pp={prompt}/{cached}c 0.40s 200.0t/s tg={gen} {rate}t/s acc=90% dl=3.00 ttft={ttft}s end={end}\n"


def req(pattern, level, burst, i, t_submit, t_end, prompt, gen, events=None, ok=True):
    n = events if events is not None else gen
    return {"key": f"{pattern}:L{level}:{burst}:{i}", "pattern": pattern, "level": level, "burst": burst, "agent": i, "t_submit": t_submit, "t_end": t_end,
            "stamps": [t_submit + 1.0 + k * (t_end - t_submit - 1.0) / max(1, n - 1) for k in range(min(n, 8))], "prompt_tokens": prompt, "completion_tokens": gen, "ok": ok}


def burst_cell(rates, lengths=(80, 256), sessions=2, start=0.0, step=20.0, pattern="decode", level=None):
    """Sequential bursts of identical-length sessions; burst b decodes at rates[b] tok/s (so a mis-attributed line shows as a wrong rate)."""
    level = level or sessions
    recs, lines = [], []
    for b, rate in enumerate(rates):
        t0 = start + b * step
        for i in range(sessions):
            recs.append(req(pattern, level, b, i, t0, t0 + 5.0 + 0.2 * i, *lengths))
        lines += [(t0 + 5.0 + 0.2 * i, done_line(i, lengths[0], lengths[1], rate)) for i in range(sessions)]
    return recs, [t for _, t in sorted(lines)]


def parse(lines):
    return ta.parse_done_lines("".join(lines))


def bursts_of(recs, done, cell=None):
    cell = cell or ta.match_cell(recs, done)
    out = {}
    for r in recs:
        out.setdefault(r.get("burst"), []).append(r)
    return {b: al.burst_metrics(rs, done, rs[0]["level"], matched=cell["cohort_matches"].get(ta.cohort_name(rs[0])),
                                attribution=cell["cohorts"].get(ta.cohort_name(rs[0]))) for b, rs in out.items() if b is not None}


def test_repeated_identical_lengths_each_burst_reads_its_own_lines():
    recs, lines = burst_cell([100.0, 120.0, 140.0])
    done = parse(lines)
    b = bursts_of(recs, done)
    assert [b[i]["server_decode_tok_s_per_request"] for i in range(3)] == [[100.0, 100.0], [120.0, 120.0], [140.0, 140.0]]
    assert all(b[i]["attribution"] == "exact" for i in range(3))


def test_the_per_burst_whole_cell_match_is_the_defect():
    """The old call shape: burst_metrics(burst, whole-cell done) must no longer proceed on a done list longer than the burst."""
    recs, lines = burst_cell([100.0, 120.0, 140.0])
    done = parse(lines)
    last = [r for r in recs if r["burst"] == 2]
    m = al.burst_metrics(last, done, 2)
    assert m["attribution"] == "ambiguous" and m["aggregate_tok_s_in_saturation_window"] is None and m["server_decode_tok_s_per_request"] == []
    assert any("whole cell" in x for x in m["attribution_reasons"])
    alone = al.burst_metrics(last, parse(lines[-2:]), 2)           # a done list that is exactly this burst's is accepted
    assert alone["attribution"] == "exact" and alone["server_decode_tok_s_per_request"] == [140.0, 140.0]


def test_overlapping_bursts_with_distinct_lengths_are_attributed_exactly():
    a = [req("decode", 2, 0, i, 0.0, 6.0 + i, 80, 256) for i in range(2)]
    b = [req("decode", 2, 1, i, 3.0, 8.0 + i, 90, 300) for i in range(2)]
    lines = sorted([(r["t_end"], done_line(r["agent"], r["prompt_tokens"], r["completion_tokens"], 100.0 if r["burst"] == 0 else 150.0)) for r in a + b])
    done = parse([t for _, t in lines])
    m = bursts_of(a + b, done)
    assert m[0]["server_decode_tok_s_per_request"] == [100.0, 100.0] and m[1]["server_decode_tok_s_per_request"] == [150.0, 150.0]


def test_overlapping_bursts_with_identical_lengths_fail_closed():
    a = [req("decode", 2, 0, i, 0.0, 6.0 + i, 80, 256) for i in range(2)]
    b = [req("decode", 2, 1, i, 3.0, 8.0 + i, 80, 256) for i in range(2)]
    lines = sorted([(r["t_end"], done_line(r["agent"], 80, 256, 100.0 if r["burst"] == 0 else 150.0)) for r in a + b])
    done = parse([t for _, t in lines])
    m = bursts_of(a + b, done)
    assert m[0]["attribution"] == m[1]["attribution"] == "ambiguous"
    assert m[0]["aggregate_tok_s_in_saturation_window"] is None and m[1]["server_decode_tok_s_per_request"] == []


def test_out_of_order_completion_with_distinct_lengths_is_exact():
    recs = [req("decode", 3, 0, i, 0.0, 6.0 - 0.5 * i, 80 + i, 256 + i) for i in range(3)]       # agent 2 finishes first
    lines = [done_line(i, 80 + i, 256 + i, 100.0 + i) for i in (2, 1, 0)]                          # the server logs in completion order
    done = parse(lines)
    cell = ta.match_cell(recs, done)
    assert [cell["matches"][r["key"]]["decode_tok_s"] for r in recs] == [100.0, 101.0, 102.0]
    assert cell["cohorts"][ta.cohort_name(recs[0])]["attribution"] == "exact"


def test_equal_count_sessions_inside_one_burst_keep_the_burst_exact_and_report_the_tie():
    recs = [req("decode", 2, 0, i, 0.0, 6.0 + 0.5 * i, 80, 256) for i in range(2)]
    done = parse([done_line(0, 80, 256, 100.0), done_line(1, 80, 256, 130.0)])
    c = ta.match_cell(recs, done)["cohorts"]["decode:2:0"]
    assert c["attribution"] == "exact" and c["within_burst_ties"] == 2          # the burst owns both lines; which session has which is completion order
    assert bursts_of(recs, done)[0]["within_burst_ties"] == 2


def test_thinking_tokens_match_on_usage_counts_not_on_stream_events():
    recs = [req("decode", 2, 0, i, 0.0, 6.0 + 0.2 * i, 80 + i, 512, events=256) for i in range(2)]     # 256 reasoning tokens never streamed
    done = parse([done_line(i, 80 + i, 512, 100.0) for i in range(2)])
    m = bursts_of(recs, done)[0]
    assert m["attribution"] == "exact" and m["done_matched"] == 2 and m["tokens_in_saturation_window"] > 0
    short = parse([done_line(i, 80 + i, 256, 100.0) for i in range(2)])                                # lines carrying only the visible count are not these requests
    assert bursts_of(recs, short)[0]["attribution"] == "incomplete"


def test_duplicate_done_line_fails_closed_instead_of_taking_the_first_copy():
    recs, lines = burst_cell([100.0], lengths=(80, 256), sessions=1)
    dup = parse(lines + lines)
    c = ta.match_cell(recs, dup)
    assert c["cohorts"]["decode:1:0"]["attribution"] == "ambiguous" and any("duplicate" in x for x in c["cohorts"]["decode:1:0"]["reasons"])
    assert recs[0]["key"] not in c["matches"]


def test_missing_done_line_is_incomplete_not_a_shifted_neighbour():
    recs = [req("decode", 2, 0, i, 0.0, 6.0 + 0.2 * i, 80 + i, 256) for i in range(2)]
    done = parse([done_line(0, 80, 256, 100.0)])
    c = ta.match_cell(recs, done)
    assert c["status"][recs[1]["key"]] == "missing" and c["cohorts"]["decode:2:0"]["attribution"] == "incomplete"
    m = bursts_of(recs, done)[0]
    assert m["aggregate_tok_s_in_saturation_window"] is None and m["server_decode_tok_s_per_request"] == []


def test_missing_line_among_identical_lengths_is_ambiguous():
    recs, lines = burst_cell([100.0, 120.0])
    done = parse(lines[:1] + lines[2:])                                                                # one line of burst 0 is gone
    c = ta.match_cell(recs, done)
    assert {c["cohorts"][n]["attribution"] for n in ("decode:2:0", "decode:2:1")} == {"ambiguous"}


def test_warmup_and_drain_requests_take_their_own_lines_and_stay_out_of_the_bursts():
    warm = req("decode", 2, None, 9, -30.0, -25.0, 80, 256)
    del warm["burst"]
    drain = dict(req("decode", 2, None, 8, 80.0, 85.0, 80, 256))
    del drain["burst"]
    recs, lines = burst_cell([100.0, 120.0])
    allrecs = [warm] + recs + [drain]
    done = parse([done_line(9, 80, 256, 77.0)] + lines + [done_line(8, 80, 256, 66.0)])
    cell = ta.match_cell(allrecs, done)
    assert cell["matches"][warm["key"]]["decode_tok_s"] == 77.0 and cell["matches"][drain["key"]]["decode_tok_s"] == 66.0
    assert sorted(cell["warmup_drain"]) == sorted([warm["key"], drain["key"]])
    b = bursts_of(allrecs, done, cell)
    assert b[0]["server_decode_tok_s_per_request"] == [100.0, 100.0] and b[1]["server_decode_tok_s_per_request"] == [120.0, 120.0]


def test_warmup_that_overlaps_a_burst_with_the_same_lengths_is_ambiguous():
    warm = req("decode", 2, None, 9, 0.0, 5.5, 80, 256)
    del warm["burst"]
    recs, lines = burst_cell([100.0], sessions=2)
    done = parse([done_line(9, 80, 256, 77.0)] + lines)
    c = ta.match_cell([warm] + recs, done)
    assert c["cohorts"]["decode:2:0"]["attribution"] == "ambiguous"


def test_duplicate_request_identity_fails_closed():
    recs, lines = burst_cell([100.0], sessions=2)
    recs[1] = dict(recs[1], key=recs[0]["key"])
    c = ta.match_cell(recs, parse(lines))
    assert c["cohorts"]["decode:2:0"]["attribution"] == "ambiguous" and any("identity" in x for x in c["cohorts"]["decode:2:0"]["reasons"])


def test_sustained_ties_outside_any_burst_keep_the_completion_order_reading():
    recs = []
    for i in range(3):
        r = req("x", 1, 0, i, float(i), float(i) + 2.0, 50, 100)
        del r["burst"]
        recs.append(r)
    done = parse([done_line(i, 50, 100, 90.0 + i) for i in range(3)])
    m = ta.match_done(recs, done)
    assert [m[r["key"]]["decode_tok_s"] for r in recs] == [90.0, 91.0, 92.0]


def test_burst_metrics_without_a_slice_needs_exactly_its_own_done_lines():
    recs, lines = burst_cell([100.0], sessions=2)
    ok = al.burst_metrics(recs, parse(lines), 2)
    assert ok["attribution"] == "exact" and ok["server_decode_tok_s_per_request"] == [100.0, 100.0]
    assert al.burst_metrics(recs, parse(lines[:1]), 2)["attribution"] == "ambiguous"


def test_match_done_in_agent_load_is_the_same_function():
    recs, lines = burst_cell([100.0, 120.0])
    done = parse(lines)
    assert al.match_done(recs, done) == ta.match_done(recs, done) == ta.match_cell(recs, done)["matches"]


def test_cell_report_nulls_the_rates_of_an_ambiguous_burst():
    recs, lines = burst_cell([100.0, 120.0])
    good = ta.cell_report(recs, "".join(lines))
    assert all(b["attribution"] == "exact" and b["aggregate_tok_s"] is not None for b in good["bursts"])
    bad = ta.cell_report(recs, "".join(lines[:1] + lines[2:]))
    assert all(b["attribution"] == "ambiguous" and b["aggregate_tok_s"] is None and not b["overlap_ok"] for b in bad["bursts"])
    assert bad["levels"]["decode:2"]["valid_bursts"] == 0


@pytest.mark.parametrize("rates", [[100.0], [100.0, 120.0, 140.0, 160.0]])
def test_exact_attribution_does_not_depend_on_the_number_of_bursts(rates):
    recs, lines = burst_cell(rates)
    b = bursts_of(recs, parse(lines))
    assert [b[i]["server_decode_tok_s_per_request"][0] for i in range(len(rates))] == rates

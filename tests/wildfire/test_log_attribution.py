"""FOXFIRE ASCENSION Part E3: server-log attribution with stable identities (tools/wildfire/log_attribution.py and the splice-tolerant done-line reading of throughput_accounting).
The defect (FLIGHTCHECK B1 node cell `wf2b-b1-node-s0-l1-upgl`): nsys export progress text without a newline shares the server's stdout, so the 12th `[server] sN done` line began in the
middle of a line. The anchored parser counted 11 lines for 12 requests and the done-line gate failed. The fixtures are the real server.stdout and (trimmed) requests.json of that cell.
Every repair has a test that failed before it: the first block uses the entry points that exist since FLIGHTCHECK (parse_done_lines, done_gate)."""
import hashlib
import json
import pathlib
import sys
import pytest
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "wildfire"))
import agent_load as al  # noqa: E402
import throughput_accounting as ta  # noqa: E402
FIX = HERE / "fixtures"
B1_TEXT = (FIX / "fc-b1-node-spliced.server.stdout").read_text()
B1_RECS = json.loads((FIX / "fc-b1-node-spliced.requests.json").read_text())
B1_RAW = HERE.parents[1] / "results" / "flightcheck-b1-r1" / "raw" / "run" / "wf2b-b1-node-s0-l1-upgl"
def la():
    import log_attribution
    return log_attribution
def line(slot, prompt, gen, rate=290.0, cached=0):
    return f"[server] s{slot} done  pp={prompt}/{cached}c 0.2s  tg={gen} {rate}t/s  ttft=0.2s  end=length\n"
BANNER = "[server] legend   pp=prompt read\n[server] ready    http://127.0.0.1:18190/v1\n"
def rec(i, t0, t1, prompt=50, gen=512, burst=None):
    return {"key": f"conc:L1:{i}:0", "pattern": "conc", "level": 1, "burst": i if burst is None else burst, "agent": 0, "t_submit": t0, "t_end": t1, "stamps": [t0 + 1.0],
            "prompt_tokens": prompt, "completion_tokens": gen, "ok": True}
def seq(n, start=0.0, step=4.0):
    return [rec(i, start + i * step, start + i * step + 2.0) for i in range(n)]
def log(n, rate=290.0, banner=True):
    return (BANNER if banner else "") + "".join(line(i % 6 + 1, 50, 512, rate + i) for i in range(n))
# ---------------------------------------------------------------------------------------------------------------------------------- the real B1 node log (replay of existing evidence)
def test_the_real_spliced_log_has_twelve_done_lines_not_eleven():
    assert len(ta.parse_done_lines(B1_TEXT)) == 12, "the 12th done line is spliced into nsys progress text"
def test_the_real_b1_done_gate_passes_with_twelve_matched_lines():
    done = al.server_done(B1_TEXT)
    g = al.done_gate(B1_RECS, done, True, True, B1_TEXT)
    assert g["result"] == "pass", g["reasons"]
    assert g["done_lines"] == 12 and g["matched"] == 12
def test_the_real_b1_attribution_names_cell_process_request_and_execution():
    r = la().attribute_cell("wf2b-b1-node-s0-l1-upgl", B1_RECS, B1_TEXT)
    assert r["status"] == "attributed" and r["reasons"] == []
    assert len(r["instances"]) == 1 and r["done_lines"] == 12 and len(r["matches"]) == 12
    assert sorted(m["ordinal"] for m in r["matches"].values()) == list(range(12))
    assert {m["instance"] for m in r["matches"].values()} == {0}
    sp = r["spliced_records"]
    assert [s["ordinal"] for s in sp] == [11] and sp[0]["slot"] == 6 and "nsys-rep" in sp[0]["preceded_by"]
    assert [s["spliced"] for s in r["stopped"]] == [True], "`[server] stopped` is spliced into the sqlite export progress"
    assert r["matches"]["conc:L1:11:0"]["ordinal"] == 11 and r["matches"]["conc:L1:0:0"]["ordinal"] == 0
def test_the_old_anchored_reading_is_kept_as_the_legacy_function_and_still_gives_eleven():
    assert len(ta.parse_done_lines_anchored(B1_TEXT)) == 11
@pytest.mark.skipif(not B1_RAW.is_dir(), reason="FLIGHTCHECK B1 raw evidence is not in this checkout")
def test_replay_of_the_raw_b1_cell_is_append_only_and_leaves_the_original_untouched(tmp_path):
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in B1_RAW.iterdir() if p.is_file() and p.suffix in (".json", ".stdout")}
    out = tmp_path / "e3-correction.json"
    assert la().main(["replay", "--cell-dir", str(B1_RAW), "--out", str(out)]) == 0
    doc = json.loads(out.read_text())
    assert doc["status"] == "attributed" and doc["done_lines"] == 12 and doc["requests"] == 12
    assert doc["legacy_anchored_parser_done_lines"] == 11 and doc["original_report_done_gate"] in ("fail", None)
    assert la().main(["replay", "--cell-dir", str(B1_RAW), "--out", str(out)]) == 2, "an existing correction is never overwritten"
    assert before == {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in B1_RAW.iterdir() if p.is_file() and p.suffix in (".json", ".stdout")}
# ---------------------------------------------------------------------------------------------------------------------------------- splices
def test_a_done_line_after_progress_text_is_read_and_flagged_spliced():
    text = log(3).replace("[server] s3 done", "[1/2] [====48%      ] x.nsys-rep[server] s3 done")
    r = la().attribute_cell("c", seq(3), text)
    assert r["status"] == "attributed" and [s["ordinal"] for s in r["spliced_records"]] == [2]
def test_a_done_line_cut_by_other_output_is_a_fragment_and_the_cell_is_ambiguous():
    text = log(3).replace("tg=512 292.0t/s  ttft", "tg=5[2/2] [==23%   ] x.sqlite12 292.0t/s  ttft")
    r = la().attribute_cell("c", seq(3), text)
    assert r["status"] == "ambiguous" and r["matches"] == {} and r["fragments"], "a cut line may be a request nobody can name: no request gets a neighbour's line"
    assert any("incomplete done line" in x for x in r["reasons"])
def test_the_gate_refuses_a_fragment_instead_of_counting_the_lines_it_can_read():
    text = log(3).replace("tg=512 292.0t/s  ttft", "tg=5[2/2] [==23%   ] x.sqlite12 292.0t/s  ttft")
    g = al.done_gate(seq(3), al.server_done(text), True, True, text)
    assert g["result"] == "fail" and any("incomplete done line" in x for x in g["reasons"])
# ---------------------------------------------------------------------------------------------------------------------------------- restarted processes and concatenated logs
def test_a_restarted_server_in_one_log_is_ambiguous():
    text = log(2) + "[server] stopped\n" + log(2, rate=300.0)
    r = la().attribute_cell("c", seq(4), text)
    assert r["status"] == "ambiguous" and len(r["instances"]) == 2 and r["matches"] == {}
    assert any("2 server instances" in x for x in r["reasons"])
def test_concatenated_logs_of_two_cells_are_ambiguous_and_fail_the_gate():
    text = log(3) + log(3, rate=310.0)
    r = la().attribute_cell("c", seq(3), text)
    assert r["status"] == "ambiguous" and len(r["instances"]) == 2
    g = al.done_gate(seq(3), al.server_done(text), True, True, text)
    assert g["result"] == "fail" and any("server instances" in x for x in g["reasons"])
def test_one_banner_per_start_is_one_instance_whatever_its_two_banner_lines():
    assert len(la().scan(log(3))["instances"]) == 1
# ---------------------------------------------------------------------------------------------------------------------------------- repeated identities, missing records, order
def test_a_repeated_request_identity_is_ambiguous():
    recs = seq(3)
    recs[2] = dict(recs[2], key=recs[1]["key"])
    r = la().attribute_cell("c", recs, log(3))
    assert r["status"] == "ambiguous" and any("duplicate request identity" in x for x in r["reasons"])
def test_a_repeated_done_block_with_one_banner_is_ambiguous():
    body = "".join(line(i % 6 + 1, 50, 512, 290.0 + i) for i in range(3))
    r = la().attribute_cell("c", seq(3), BANNER + body + body)
    assert r["status"] == "ambiguous" and r["matches"] == {}
def test_a_missing_done_line_leaves_every_equal_count_request_unattributed():
    r = la().attribute_cell("c", seq(4), log(3))
    assert r["status"] == "ambiguous" and r["matches"] == {}
    assert any("missing done line" in x for x in r["reasons"])
def test_an_extra_done_line_is_ambiguous():
    r = la().attribute_cell("c", seq(3), log(4))
    assert r["status"] == "ambiguous" and r["matches"] == {}
def test_out_of_order_completion_across_overlapping_cohorts_is_refused():
    a, b = rec(0, 0.0, 6.0), rec(1, 1.0, 5.0)       # b finishes first, a second: equal counts, two cohorts in flight together
    r = la().attribute_cell("c", [a, b], log(2))
    assert r["status"] == "ambiguous" and any("overlapping cohorts" in x for x in r["reasons"])
def test_the_order_of_the_request_list_does_not_change_the_attribution():
    recs = seq(5)
    first = la().attribute_cell("c", recs, log(5))
    second = la().attribute_cell("c", list(reversed(recs)), log(5))
    assert first["status"] == second["status"] == "attributed" and first["matches"] == second["matches"]
def test_requests_that_finish_in_log_order_but_are_listed_out_of_order_map_by_completion_time():
    recs = seq(3)
    r = la().attribute_cell("c", [recs[2], recs[0], recs[1]], log(3))
    assert [r["matches"][f"conc:L1:{i}:0"]["ordinal"] for i in range(3)] == [0, 1, 2]
def test_a_cell_without_any_done_line_has_no_evidence():
    r = la().attribute_cell("c", seq(2), BANNER)
    assert r["status"] == "no_evidence" and r["matches"] == {}
def test_replay_without_the_cells_files_is_not_replayable(tmp_path):
    assert la().replay_cell(tmp_path)["status"] == "not_replayable"
# ---------------------------------------------------------------------------------------------------------------------------------- scan (process pool)
def test_scan_is_independent_of_the_worker_count_and_append_only(tmp_path):
    for i, text in enumerate([log(3), log(2) + log(2), log(3).replace("[server] s3 done", "[1/2] [==48%  ] x.nsys-rep[server] s3 done"), B1_TEXT]):
        d = tmp_path / "root" / f"cell{i}"
        d.mkdir(parents=True)
        (d / "server.stdout").write_text(text)
    one, many = la().scan_tree(tmp_path / "root", 1), la().scan_tree(tmp_path / "root", 4)
    assert one == many and one["files"] == 4
    assert [p.split("/")[-2] for p in one["differs_from_anchored"]] == ["cell2", "cell3"] and [p.split("/")[-2] for p in one["multi_instance"]] == ["cell1"]
    out = tmp_path / "scan.json"
    assert la().main(["scan", "--root", str(tmp_path / "root"), "--out", str(out), "--workers", "2"]) == 0
    assert la().main(["scan", "--root", str(tmp_path / "root"), "--out", str(out)]) == 2
def test_a_rejected_request_line_is_recorded_and_is_not_a_fragment():
    text = log(2) + "[server] s1 done  pp=54248/0c  tg=0  end=error\n"
    s = la().scan(text)
    assert s["fragments"] == [] and [r["prompt"] for r in s["rejected"]] == [54248] and len(s["records"]) == 2
    assert la().attribute_cell("c", seq(2), text)["status"] == "attributed"

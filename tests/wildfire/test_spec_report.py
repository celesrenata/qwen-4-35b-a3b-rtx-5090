"""FIREBREAK spec_bench_client.py and spec_report.py on canned data and a chat stub (CPU; no model)."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tests" / "wildfire"))
import gen_spec_workloads as gw  # noqa: E402
import spec_bench_client as sbc  # noqa: E402
import spec_report as sr  # noqa: E402
from chat_stub import ChatStub  # noqa: E402
WL = ROOT / "results" / "wildfire" / "firebreak" / "workloads"
INDEX = json.loads((WL / "workloads.json").read_text())["items"]
def rec(iid, arm, tok_s, valid=True, done=None, text="x y z w v u"):
    e = INDEX[iid]
    r = {"id": iid, "arm": arm, "counts_valid": valid, "status": 200, "error": None, "prompt_tokens": e["n_prompt_tokens"], "completion_tokens": 100, "ttft_s": 1.0,
         "decode_tok_s": tok_s, "finish_reason": "length", "expected_prompt_tokens": e["n_prompt_tokens"], "prompt_tokens_deviation": 0.0, "completion_text": text}
    if done:
        r["done"] = done
    return r
NOVEL = ["novel_code-8K-0", "multi_file_edit-8K-0", "debugging-8K-0", "tool_selection-8K-0", "structured_json-8K-0", "reasoning-8K-0"]
def doc(arm, novel_tok_s, copy_tok_s):
    return {"arm": arm, "requests": [rec(i, arm, novel_tok_s) for i in NOVEL] + [rec("repo_copy-8K-0", arm, copy_tok_s)]}
def test_a_ten_times_faster_copy_request_leaves_the_general_score_unchanged():
    base = sr.build_report([doc("mtp8", 300.0, 400.0)], INDEX)
    wild = sr.build_report([doc("mtp8", 300.0, 4000.0)], INDEX)
    a, b = base["per_arm"]["mtp8"], wild["per_arm"]["mtp8"]
    assert a["general_coding_score_tok_s"] == b["general_coding_score_tok_s"] == 300.0
    assert a["copy_like"]["median_tok_s"] == 400.0 and b["copy_like"]["median_tok_s"] == 4000.0
    assert "repo_copy" not in b["novel_classes"]
def test_per_request_and_aggregate_numbers_agree_on_canned_data():
    d = {"arm": "s0", "requests": [rec("novel_code-8K-0", "s0", 100.0), rec("novel_code-8K-1", "s0", 200.0), rec("novel_code-8K-1", "s0", 300.0), rec("reasoning-8K-0", "s0", 50.0)]}
    rep = sr.build_report([d], INDEX)
    rows = rep["per_request"]
    assert [r["decode_tok_s"] for r in rows] == [100.0, 200.0, 300.0, 50.0]
    a = rep["per_arm"]["s0"]
    assert a["novel_classes"]["novel_code"]["median_tok_s"] == 200.0 and a["novel_classes"]["novel_code"]["requests"] == 3
    assert a["general_coding_score_tok_s"] == (200.0 + 50.0) / 2            # a class counts once, however many requests it has
    assert a["valid"] == 4
def test_invalid_requests_are_listed_and_excluded():
    d = {"arm": "mtp2", "requests": [rec("novel_code-8K-0", "mtp2", 999.0, valid=False), rec("reasoning-8K-0", "mtp2", 80.0)]}
    d["requests"].append(dict(rec("debugging-8K-0", "mtp2", 70.0), prompt_tokens_deviation=0.2, prompt_tokens=9000))
    a = sr.build_report([d], INDEX)["per_arm"]["mtp2"]
    assert {x["id"] for x in a["invalid"]} == {"novel_code-8K-0", "debugging-8K-0"}
    assert a["general_coding_score_tok_s"] == 80.0
def test_a_novel_request_that_is_measured_copy_like_is_reclassified():
    prompt = list(range(1000, 1400))
    items = {"novel_code-8K-0": INDEX["novel_code-8K-0"], "reasoning-8K-0": INDEX["reasoning-8K-0"]}
    d = {"arm": "s0", "requests": [rec("novel_code-8K-0", "s0", 900.0, text="copied"), rec("reasoning-8K-0", "s0", 60.0, text="fresh")]}
    rep = sr.build_report([d], items, retokenize=lambda t: prompt[10:60] if t == "copied" else list(range(5000, 5050)),
                          prompt_ids=lambda item: prompt, is_alpha=lambda t: True)
    a = rep["per_arm"]["s0"]
    assert a["reclassified"] == ["novel_code-8K-0"]
    assert a["general_coding_score_tok_s"] == 60.0 and a["copy_like"]["median_tok_s"] == 900.0
def test_depth_policy_picks_the_best_complete_arm_per_class_and_is_advisory():
    docs = [doc("s0", 100.0, 100.0), doc("mtp2", 150.0, 300.0), doc("mtp8", 140.0, 700.0)]
    docs[2]["requests"] = docs[2]["requests"][:-2] + docs[2]["requests"][-1:]          # mtp8 lacks the reasoning request
    rep = sr.build_report(docs, INDEX)
    g = rep["depth_policy"]["groups"]
    assert g["novel:structured_json"]["best_arm"] == "mtp2" and g["novel:structured_json"]["margin_over_runner_up"] == pytest.approx(150 / 140 - 1)
    assert "mtp8" in g["novel:reasoning"]["arms_excluded_incomplete"]
    assert g["copy_heavy:repo_copy"]["best_arm"] == "mtp8"
    assert rep["depth_policy"]["advisory"] is True and rep["depth_policy"]["applied_by"] is None
    assert rep["per_arm"]["mtp2"]["general_score_vs_s0"] == 1.5
def test_markdown_has_separate_novel_and_copy_tables():
    md = sr.render_md(sr.build_report([doc("s0", 100.0, 100.0)], INDEX))
    assert "General coding score" in md and "Copy-heavy and copy-like requests (reported alone)" in md
def test_parse_sse_and_request_metrics():
    lines = [(1.0, 'data: {"choices":[{"delta":{"content":"a "}}]}'), (1.5, 'data: {"choices":[{"delta":{"content":"b"}}]}'),
             (1.6, 'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}'), (1.7, 'data: {"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":5}}'), (1.8, "data: [DONE]")]
    p = sbc.parse_sse(iter(lines))
    assert p["text"] == "a b" and p["stamps"] == [1.0, 1.5] and p["finish_reason"] == "stop" and p["usage"]["completion_tokens"] == 5
    m = sbc.request_metrics({"t_submit": 0.5, "t_end": 1.8, "status": 200, "error": None, "finish_reason": "stop", "usage": p["usage"], **{k: p[k] for k in ("stamps",)}})
    assert m["counts_valid"] and m["ttft_s"] == 0.5 and m["decode_tok_s"] == pytest.approx(4 / 0.5)
    none = sbc.request_metrics({"t_submit": 0.0, "t_end": 1.0, "status": 200, "error": None, "finish_reason": None, "usage": None, "stamps": [0.5]})
    assert none["counts_valid"] is False                                    # a missing usage is never estimated
def test_the_client_runs_items_against_a_stub_and_records_actual_counts():
    stub = ChatStub(token_delay=0.001)
    url = stub.start()
    try:
        items = [dict(INDEX["tool_selection-8K-0"]), dict(INDEX["structured_json-8K-1"])]
        recs = sbc.run_items(url, items, "stub")
    finally:
        stub.stop()
    assert [r["id"] for r in recs] == ["tool_selection-8K-0", "structured_json-8K-1"]
    for r, e in zip(recs, items):
        assert r["counts_valid"] and r["completion_tokens"] == e["max_new"] and r["prompt_tokens"] > 0 and r["ttft_s"] is not None
        assert r["completion_text"].count("word") == e["max_new"]
        assert r["prompt_tokens_deviation"] is not None
def test_a_server_without_usage_is_flagged_not_guessed():
    stub = ChatStub(usage=False)
    url = stub.start()
    try:
        recs = sbc.run_items(url, [dict(INDEX["tool_selection-8K-0"])], "stub")
    finally:
        stub.stop()
    assert recs[0]["counts_valid"] is False
def test_done_lines_are_matched_in_order_or_not_at_all():
    recs = [{"counts_valid": True, "status": 200, "completion_tokens": 10, "id": "a"}, {"counts_valid": True, "status": 200, "completion_tokens": 20, "id": "b"}]
    line = "DONE {g} 100 5.0 {ms} length {a} {o} 0 0 0 0 0 0 0 0 {w}\n"
    sbc.attach_done(recs, line.format(g=10, ms=100.0, a=6, o=8, w=3) + line.format(g=20, ms=200.0, a=0, o=0, w=20))
    assert recs[0]["done_matched"] and recs[0]["engine_decode_tok_s"] == pytest.approx(100.0) and recs[1]["done"]["windows"] == 20
    other = [{"counts_valid": True, "status": 200, "completion_tokens": 10, "id": "a"}]
    sbc.attach_done(other, line.format(g=10, ms=100.0, a=6, o=8, w=3) * 2)
    assert other[0]["done_matched"] is False and "done" not in other[0]

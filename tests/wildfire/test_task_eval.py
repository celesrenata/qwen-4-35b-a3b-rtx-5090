"""FEAT-005: task_eval validators on canned outputs (CPU; no model, no GPU). Token identity is diagnostic only."""
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "wildfire"))
import task_eval as te  # noqa: E402

T = {t["id"]: t for t in te.all_tasks()}
GOOD = {
    "st-person": '```json\n{"name": "Marta Kowalski", "age": 41, "city": "Gdansk", "married": true}\n```',
    "st-invoice": 'Here it is: {"invoice_id": "INV-2041", "total": 187.5, "currency": "EUR", "items": ["keyboard", "monitor stand", "USB hub"]}',
    "st-ticket": '{"severity": "high", "category": "bug", "needs_human": true}',
    "tc-weather": '<tool_call>{"name": "get_weather", "arguments": {"city": "Oslo", "unit": "celsius"}}</tool_call>',
    "tc-stock": '{"name": "get_stock_price", "arguments": {"ticker": "NVDA"}}',
    "tc-event": '{"name": "create_event", "arguments": {"title": "Design review", "date": "2027-03-14", "attendees": ["Ana", "Bo"]}}',
    "co-fizz": "```python\ndef fizzbuzz(n):\n    return ['FizzBuzz' if i % 15 == 0 else 'Fizz' if i % 3 == 0 else 'Buzz' if i % 5 == 0 else str(i) for i in range(1, n + 1)]\n```",
    "co-merge": "```python\ndef merge_intervals(intervals):\n    out = []\n    for s, e in sorted(intervals):\n        if out and s <= out[-1][1]:\n            out[-1][1] = max(out[-1][1], e)\n        else:\n            out.append([s, e])\n    return out\n```",
    "co-roman": "```python\ndef to_roman(n):\n    r = ''\n    for v, s in ((1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'), (100, 'C'), (90, 'XC'), (50, 'L'), (40, 'XL'), (10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')):\n        while n >= v:\n            r += s\n            n -= v\n    return r\n```",
    "co-wordfreq": "```python\nimport re\nfrom collections import Counter\ndef top_words(text, k):\n    c = Counter(re.findall('[a-z]+', text.lower()))\n    return [[w, n] for w, n in sorted(c.items(), key=lambda x: (-x[1], x[0]))[:k]]\n```",
}
for _t in te.retrieval_tasks():
    GOOD[_t["id"]] = f"The vault code is {_t['answer']}."


def test_every_task_has_a_canned_good_output_that_passes():
    rep = te.grade(GOOD)
    bad = {k: v for k, v in rep["tasks"].items() if not v["pass"]}
    assert not bad, bad
    assert rep["passed"] == rep["n"] == len(T) == 14
    assert set(rep["kinds"]) == {"structured", "tool_call", "coding", "retrieval"}


def test_a_missing_output_is_a_failure_not_a_skip():
    rep = te.grade({})
    assert rep["passed"] == 0 and rep["n"] == len(T)
    assert all(v["errors"] == ["missing output"] for v in rep["tasks"].values())


@pytest.mark.parametrize("tid,text", [
    ("st-person", "I cannot do that."),
    ("st-person", '{"name": "Marta Kowalski", "age": "41", "city": "Gdansk", "married": true}'),      # age is a string
    ("st-person", '{"name": "Marta Kowalski", "age": 41, "city": "Gdansk"}'),                         # missing key
    ("st-person", '{"name": "Marta Kowalski", "age": 41, "city": "Gdansk", "married": true, "x": 1}'),  # extra key
    ("st-person", '{"name": "Someone Else", "age": 41, "city": "Gdansk", "married": true}'),          # wrong value
    ("st-person", '{"name": "Marta Kowalski", "age": 41, "city": "Gdansk", "married": true'),          # truncated
    ("st-person", '<think>{"name": "Marta Kowalski", "age": 41, "city": "Gdansk", "married": true}'),   # never left the think block
    ("st-ticket", '{"severity": "urgent", "category": "bug", "needs_human": true}'),                  # enum violation
    ("st-invoice", '{"invoice_id": "INV-2041", "total": 187.5, "currency": "EUR", "items": []}'),       # list too short
])
def test_structured_rejects(tid, text):
    r = te.check_structured(text, T[tid])
    assert r["pass"] is False and r["errors"]


def test_structured_accepts_json_after_a_closed_think_block_and_in_a_fence():
    text = "<think>plan: {not json}</think>\n```json\n" + '{"severity": "low", "category": "bug", "needs_human": false}' + "\n```"
    assert te.check_structured(text, T["st-ticket"])["pass"]


@pytest.mark.parametrize("tid,text,why", [
    ("tc-weather", '{"name": "get_stock_price", "arguments": {"ticker": "NVDA"}}', "expected 'get_weather'"),
    ("tc-weather", '{"name": "delete_everything", "arguments": {}}', "not offered"),
    ("tc-weather", '{"name": "get_weather", "arguments": {"unit": "celsius"}}', "missing argument 'city'"),
    ("tc-weather", '{"name": "get_weather", "arguments": {"city": "Oslo", "unit": "kelvin"}}', "fails"),
    ("tc-weather", '{"name": "get_weather", "arguments": {"city": "Oslo", "unit": "celsius", "mode": "x"}}', "unexpected argument 'mode'"),
    ("tc-weather", '{"name": "get_weather", "arguments": {"city": "Bergen", "unit": "celsius"}}', "expected 'Oslo'"),
    ("tc-event", '{"name": "create_event", "arguments": {"title": "Design review", "date": "2027-03-14", "attendees": []}}', "fails"),
    ("tc-stock", "get_stock_price(NVDA)", "no JSON"),
    ("tc-stock", '{"name": "get_stock_price", "arguments": "NVDA"}', "arguments"),
])
def test_tool_call_rejects(tid, text, why):
    r = te.check_tool_call(text, T[tid])
    assert r["pass"] is False and any(why in e for e in r["errors"]), r


def test_tool_call_accepts_arguments_as_a_json_string_and_the_function_wrapper():
    text = json.dumps({"function": {"name": "get_stock_price", "arguments": json.dumps({"ticker": "NVDA"})}})
    assert te.check_tool_call(text, T["tc-stock"])["pass"]
    assert te.check_tool_call('{"name": "get_weather", "arguments": {"city": "Oslo"}}', T["tc-weather"])["pass"] is False   # unit is an expected value


def test_coding_rejects_wrong_missing_crashing_and_looping_code():
    wrong = "```python\ndef to_roman(n):\n    return 'I' * n\n```"
    r = te.check_coding(wrong, T["co-roman"])
    assert not r["pass"] and r["cases_passed"] < r["cases"]
    assert not te.check_coding("```python\ndef other(n):\n    return n\n```", T["co-roman"])["pass"]
    assert not te.check_coding("```python\ndef to_roman(n):\n    raise ValueError(n)\n```", T["co-roman"])["pass"]
    assert not te.check_coding("```python\ndef to_roman(:\n```", T["co-roman"])["pass"]
    assert not te.check_coding("```python\nimport sys\nsys.exit(3)\ndef to_roman(n):\n    return ''\n```", T["co-roman"])["pass"]


def test_coding_timeout_is_a_failure(monkeypatch):
    monkeypatch.setattr(te, "CODE_TIMEOUT_S", 1)
    monkeypatch.setattr(te, "_HARNESS", te._HARNESS.replace("RLIMIT_CPU, (10, 11)", "RLIMIT_CPU, (1, 2)"))
    r = te.check_coding("```python\ndef to_roman(n):\n    while True:\n        pass\n```", T["co-roman"])
    assert r["pass"] is False and r["errors"]


def test_coding_reads_unfenced_code_and_the_first_python_block_only():
    plain = GOOD["co-roman"].replace("```python\n", "").replace("```", "")
    assert te.check_coding(plain, T["co-roman"])["pass"]
    first_wrong = "```text\nnot code\n```\n```python\ndef to_roman(n):\n    return ''\n```\n" + GOOD["co-roman"]
    assert not te.check_coding(first_wrong, T["co-roman"])["pass"]


def test_retrieval_accepts_the_code_and_rejects_absent_wrong_or_extra_codes():
    t = te.retrieval_tasks()[0]
    assert te.check_retrieval(f"{t['answer']}", t)["pass"]
    assert not te.check_retrieval("I do not know.", t)["pass"]
    assert not te.check_retrieval("AB-1234", t)["pass"]
    assert not te.check_retrieval(f"It is {t['answer']} or maybe ZZ-9999.", t)["pass"]
    assert not te.check_retrieval(f"{t['answer']}7", t)["pass"]                  # a longer token is not the code


def test_haystack_is_deterministic_places_the_needle_by_depth_and_scales():
    for t in te.retrieval_tasks():
        body = te.haystack(t["approx_prompt_tokens"], t["depth"], t["needle"], t["seed"])
        assert body == te.haystack(t["approx_prompt_tokens"], t["depth"], t["needle"], t["seed"])
        lines = body.split("\n")
        assert lines.count(t["needle"]) == 1 and body.count(t["answer"]) == 1
        pos = lines.index(t["needle"]) / len(lines)
        assert abs(pos - t["depth"]) < 0.01
    big = te.haystack(32768, 0.5, "x", 1)
    assert 4 * 32768 * 0.8 < len(big) < 12 * 32768 * 2


def test_messages_are_chat_messages_and_prompts_cli_covers_all_tasks(tmp_path, capsys):
    for t in te.all_tasks():
        m = te.messages(t)
        assert m[-1]["role"] == "user" and all(isinstance(x["content"], str) and x["content"] for x in m)
    assert te.main(["prompts", "--out", str(tmp_path / "p.json")]) == 0
    assert [x["id"] for x in json.loads((tmp_path / "p.json").read_text())] == [t["id"] for t in te.all_tasks()]


def test_grade_cli_reports_kinds_and_keeps_token_identity_diagnostic(tmp_path):
    (tmp_path / "o.json").write_text(json.dumps(GOOD))
    (tmp_path / "a.json").write_text("[1, 2, 3, 4]")
    (tmp_path / "b.json").write_text("[1, 2, 3, 9]")
    assert te.main(["grade", str(tmp_path / "o.json"), "--out", str(tmp_path / "r.json"), "--diag-ids", str(tmp_path / "a.json"), str(tmp_path / "b.json")]) == 0
    rep = json.loads((tmp_path / "r.json").read_text())
    assert rep["passed"] == rep["n"]
    assert rep["token_identity_diagnostic"] == {"identical": False, "first_difference": 3, "diagnostic_only": True}


def test_token_identity_cases():
    assert te.token_identity([1, 2], [1, 2])["identical"]
    assert te.token_identity([1, 2], [1, 2, 3]) == {"identical": False, "first_difference": 2, "diagnostic_only": True}


def test_percentile_nearest_rank_and_latency_stats():
    v = list(range(1, 101))
    assert te.percentile(v, 50) == 50 and te.percentile(v, 95) == 95 and te.percentile(v, 99) == 99 and te.percentile(v, 100) == 100
    assert te.percentile([], 99) is None and te.percentile([7.0], 99) == 7.0
    s = te.latency_stats(te.gaps([0.0, 0.010, 0.020, 0.030, 0.530]))
    assert s["n"] == 4 and s["max_ms"] == pytest.approx(500.0) and s["p99_ms"] == pytest.approx(500.0) and s["p50_ms"] == pytest.approx(10.0)
    assert te.latency_stats([])["p95_ms"] is None


def test_sse_stamps_count_only_content_events():
    ev = [(1.0, 'data: {"choices": [{"delta": {"role": "assistant"}}]}'), (2.0, 'data: {"choices": [{"delta": {"content": "a"}}]}'),
          (3.0, ""), (4.0, 'data: {"choices": [{"delta": {"content": "b"}}]}'), (5.0, "data: not json"), (6.0, 'data: {"choices": [{"text": "c"}]}'),
          (7.0, "data: [DONE]")]
    assert te.sse_stamps(iter(ev)) == [2.0, 4.0, 6.0]


def _canned_server():
    import http.server
    import threading

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if body.get("stream"):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for w in ("a", "b", "c"):
                    self.wfile.write(('data: {"choices": [{"delta": {"content": "%s"}}]}\n\n' % w).encode())
                    self.wfile.flush()
                self.wfile.write(b"data: [DONE]\n\n")
                return
            text = GOOD.get(next((t["id"] for t in te.all_tasks() if te.messages(t) == body["messages"]), ""), "")
            out = json.dumps({"choices": [{"message": {"content": text}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 5}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_run_posts_chat_requests_grades_them_and_measures_concurrent_stream_gaps(tmp_path):
    srv = _canned_server()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}"
        rep = te.run(url, tmp_path, ["st-person", "tc-stock", "co-roman", "rt-8k-d25"], concurrent=2, settle_s=0.2)
    finally:
        srv.shutdown()
    assert rep["grade"]["passed"] == rep["grade"]["n"] == 4
    assert [s["events"] for s in rep["concurrent_decode"]["latency_ms"]] == [3, 3]
    assert (tmp_path / "outputs.json").exists() and json.loads((tmp_path / "report.json").read_text())["grade"]["n"] == 4
ROOT = pathlib.Path(__file__).resolve().parents[2]
# ---- FOXFIRE v2 retrieval: true size labels, same needles, answers and depths; the 14-task set and F-06 mix are unchanged -------------------------------------
def test_v2_retrieval_keeps_needle_answer_and_depth_and_is_not_in_the_frozen_task_set():
    v1 = {t["id"]: t for t in te.retrieval_tasks()}
    v2 = te.retrieval_tasks_v2()
    assert [t["id"] for t in v2] == [f"{i}-v2" for i in v1] and len(te.all_tasks()) == 14
    for t in v2:
        o = v1[t["id"][:-3]]
        assert (t["answer"], t["needle"], t["depth"], t["seed"], t["station"]) == (o["answer"], o["needle"], o["depth"], o["seed"], o["station"])
        body = te.haystack(t["approx_prompt_tokens"], t["depth"], t["needle"], t["seed"], t["sentences"])
        lines = body.split("\n")
        assert len(lines) == t["sentences"] + 1 and lines.count(t["needle"]) == 1 and body.count(t["answer"]) == 1
        assert abs(lines.index(t["needle"]) / len(lines) - t["depth"]) < 0.01
        assert te.check_retrieval(f"The vault code is {t['answer']}.", t)["pass"] and te.task_by_id(t["id"]) == t
    assert te.task_by_id("rt-32k-d25") == v1["rt-32k-d25"] and te.task_by_id("nope") is None
def test_fit_sentences_returns_the_largest_haystack_under_the_target():
    count = lambda msgs: 30 + 24 * msgs[0]["content"].count("\n")          # a toy encoder: 24 tokens a line
    n, tok = te.fit_sentences(count, "rt-x", 8192, 0.25, 1)
    assert tok <= 8192 - te.RETRIEVAL_V2_RESERVE < tok + 24
def test_run_accepts_v2_ids():
    assert [t["id"] for t in te.all_tasks() if t["id"] in ("rt-8k-d25-v2",)] == []
    ids = ["rt-8k-d25-v2", "st-person"]
    picked = [t for t in te.all_tasks() if t["id"] in ids] + [t for t in te.retrieval_tasks_v2() if t["id"] in ids]
    assert [t["id"] for t in picked] == ["st-person", "rt-8k-d25-v2"]
@pytest.mark.skipif(not (ROOT / "work" / "packs" / "qwen4-radixark-nvfp4-text.basalt").exists(), reason="pack absent")
def test_v2_sentence_counts_are_the_fit_with_the_authoritative_encoder():
    import preflight as pf
    if not pf.encoder_available():
        pytest.skip("encoder absent")
    enc = pf.default_encoder()
    sub = json.loads((ROOT / "results" / "wildfire" / "gridlock" / "task-subset-v2.json").read_text())
    for tid, toks, depth, seed, sentences in te.RETRIEVAL_SPECS_V2:
        n, tok = te.fit_sentences(enc.count, tid, toks, depth, seed)
        assert n == sentences and tok == sub["prompt_tokens"][tid] and tok + 64 + 8 <= toks
# ---- ASCENSION E2: task_eval run must run the tasks it is given and fail a cell whose requests were refused ---------------------------------------------------
def _status_server(status):
    import threading
    import http.server
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            out = json.dumps({"error": "over context"} if status != 200 else {"choices": [{"message": {"content": "x"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 5}}).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
def test_run_sends_the_v3_128k_tasks_it_is_given_instead_of_dropping_them(tmp_path):
    srv = _status_server(200)
    try:
        rep = te.run(f"http://127.0.0.1:{srv.server_address[1]}", tmp_path, ["rt-128k-d25-v3", "rt-128k-d75-v3"], concurrent=0)
    finally:
        srv.shutdown()
    assert sorted(rep["requests"]) == ["rt-128k-d25-v3", "rt-128k-d75-v3"]
def test_run_refuses_an_unknown_task_id(tmp_path):
    with pytest.raises(ValueError, match="unknown task"):
        te.run("http://127.0.0.1:9", tmp_path, ["rt-32k-d25-v9"], concurrent=0)
def test_the_run_command_exits_nonzero_when_a_request_is_refused(tmp_path):
    srv = _status_server(400)
    try:
        rc = te.main(["run", "--base-url", f"http://127.0.0.1:{srv.server_address[1]}", "--out", str(tmp_path / "o"), "--tasks", "rt-32k-d25"])
    finally:
        srv.shutdown()
    rep = json.loads((tmp_path / "o" / "report.json").read_text())
    assert rep["requests"]["rt-32k-d25"]["status"] == 400 and rc == 1 and rep["refused_requests"] == ["rt-32k-d25"]

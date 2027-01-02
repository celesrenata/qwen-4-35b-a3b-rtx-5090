"""The front's error accounting, limits and tool permissions, against a scripted engine on loopback. No GPU, no model."""
import importlib.util, json, pathlib, socket, subprocess, sys, threading, time
import pytest
PROXY = pathlib.Path(__file__).resolve().parents[2] / "deploy/foxfire/compat_proxy.py"
spec = importlib.util.spec_from_file_location("front", PROXY); cp = importlib.util.module_from_spec(spec); spec.loader.exec_module(cp)
RST = object()
def free_port():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]
def recv_all(s):
    out = b""
    try:
        while True:
            c = s.recv(65536)
            if not c: return out
            out += c
    except ConnectionResetError: return out + b"<RESET>"
class Front:
    """the proxy in front of an engine that replays `script`: bytes to send, a number to sleep, or RST"""
    def __init__(self, tmp_path, script=(), up=True, args=()):
        self.seen = []; port = free_port()
        if up:
            self.ls = socket.create_server(("127.0.0.1", port)); threading.Thread(target=self.serve, args=(script,), daemon=True).start()
        self.tel = tmp_path / "tel.jsonl"; self.port = free_port()
        self.p = subprocess.Popen([sys.executable, str(PROXY), "--listen", f"127.0.0.1:{self.port}", "--upstream", f"127.0.0.1:{port}", "--telemetry", str(self.tel), *args], stdout=subprocess.PIPE)
        self.p.stdout.readline()
    def serve(self, script):
        while True:
            c, _ = self.ls.accept(); raw = b""
            while b"\r\n\r\n" not in raw: raw += c.recv(65536)
            self.seen.append(raw)
            try:
                for step in script:
                    if step is RST: c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, b"\1\0\0\0\0\0\0\0")
                    elif isinstance(step, bytes): c.sendall(step)
                    else: time.sleep(step)
            except OSError: pass
            c.close()
    def send(self, raw):
        s = socket.create_connection(("127.0.0.1", self.port)); s.settimeout(10); s.sendall(raw); return s
    def ask(self, raw): return recv_all(self.send(raw))
    def row(self):
        end = time.time() + 5
        while time.time() < end:
            if self.tel.exists() and self.tel.read_text().endswith("\n"): return json.loads(self.tel.read_text().splitlines()[-1])
            time.sleep(0.02)
        raise AssertionError("no telemetry row")
@pytest.fixture
def front(tmp_path):
    made = []
    def make(*a, **k): made.append(Front(tmp_path, *a, **k)); return made[-1]
    yield make
    for f in made: f.p.kill(); f.p.wait()
def post(body=b"{}", extra=b""): return b"POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nContent-Length: %d\r\n%s\r\n" % (len(body), extra) + body
OK = b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{}"
SSE = b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n"

def test_engine_down_is_502_not_client_cancel(front):
    f = front(up=False); r = f.ask(post())
    assert r.startswith(b"HTTP/1.1 502") and (f.row()["outcome"], f.row()["status"]) == ("upstream_error", 502)
def test_engine_reset_before_the_response_is_502(front):
    f = front([RST]); assert f.ask(post()).startswith(b"HTTP/1.1 502"); assert f.row()["outcome"] == "upstream_error"
@pytest.mark.parametrize("end", [[RST], []])
def test_engine_dying_mid_stream_is_upstream_error_without_a_second_status_line(front, end):
    f = front([SSE + b"Transfer-Encoding: chunked\r\n\r\n6\r\ndata: \r\n", 0.1, *end]); r = f.ask(post())
    assert r.count(b"HTTP/1.1") == 1 and f.row()["outcome"] == "upstream_error"
def test_short_content_length_is_upstream_error(front):
    f = front([b"HTTP/1.1 200 OK\r\nContent-Length: 10\r\n\r\n{}"]); f.ask(post()); assert f.row()["outcome"] == "upstream_error"
@pytest.mark.parametrize("reply, last", [
    (OK, b"{}"),
    (b"HTTP/1.1 100 Continue\r\n\r\n" + OK, b"{}"),
    (b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n2\r\n{}\r\n0\r\n\r\n", b"0\r\n\r\n"),
    (SSE + b"Connection: close\r\n\r\ndata: {}\n\ndata: [DONE]\n\n", b"[DONE]\n\n"),
    (SSE + b"Transfer-Encoding: chunked\r\n\r\ne\r\ndata: [DONE]\n\n\r\n", b"[DONE]\n\n\r\n")])
def test_a_client_that_leaves_with_the_whole_reply_is_ok(front, reply, last):
    f = front([reply, 0.5]); s = f.send(post()); got = b""
    while not got.endswith(last): got += s.recv(4096)
    s.close(); assert (f.row()["outcome"], f.row()["status"]) == ("ok", 200)
def test_done_inside_a_message_is_not_the_end(front):
    f = front([SSE + b'\r\ndata: {"x":"data: [DONE]"}\n\n', 1]); s = f.send(post()); got = b""
    while b"DONE" not in got: got += s.recv(4096)
    s.close(); assert f.row()["outcome"] == "client_cancel"
def test_framing_survives_any_split():
    raw = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n3;x=1\r\nabc\r\n2\r\nde\r\n0\r\nT: 1\r\n\r\n"
    for n in range(1, len(raw)):
        f = cp.Framing(collect=True)
        for i in range(0, len(raw), n): assert not f.complete; f.feed(raw[i:i + n])
        assert f.complete and bytes(f.body) == b"abcde"
def test_chunked_model_list_is_decoded(front):
    b = json.dumps({"object": "list", "data": [{"id": "qwen4-35b-a3b", "status": {"value": "loaded"}}]}).encode()
    f = front([b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n%x\r\n%s\r\n0\r\n\r\n" % (len(b), b)])
    r = f.ask(b"GET /v1/models HTTP/1.1\r\nHost: x\r\n\r\n"); head, _, body = r.partition(b"\r\n\r\n")
    assert b"chunked" not in head and [m["id"] for m in json.loads(body)["data"]] == ["qwen4-35b-a3b", "inkling-2-mini"]
    assert f.ask(b"GET /ready HTTP/1.1\r\nHost: x\r\n\r\n").startswith(b"HTTP/1.1 200")
@pytest.mark.parametrize("raw, status", [
    (b"POST /x HTTP/1.1\r\nContent-Length: 2000000\r\n\r\n", 413),
    (b"POST /x HTTP/1.1\r\nContent-Length: -5\r\n\r\n", 400),
    (b"POST /x HTTP/1.1\r\nContent-Length: abc\r\n\r\n", 400),
    (b"POST /x HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\nFFFFFFFF\r\n", 413),
    (b"POST /x HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\n-1\r\n", 400),
    (b"POST /x HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\n1\r\naXX", 400),
    (b"GET\r\n\r\n", 400)])
def test_bad_requests_are_refused_before_the_engine(front, raw, status):
    f = front([OK], args=("--max-body-mib", "1")); r = f.ask(raw)
    assert r.startswith(b"HTTP/1.1 %d " % status) and b"RESET" not in r and not f.seen
def test_an_oversized_body_gets_its_answer(front):
    f = front([OK], args=("--max-body-mib", "1")); r = f.ask(post(b"x" * 1500000)); assert r.startswith(b"HTTP/1.1 413") and b"RESET" not in r
def test_stalled_body_times_out(front):
    f = front([OK], args=("--body-idle-s", "0.3")); r = f.ask(b"POST /x HTTP/1.1\r\nContent-Length: 5\r\n\r\nab")
    assert r.startswith(b"HTTP/1.1 408") and f.row()["outcome"] == "timeout" and not f.seen
def test_silent_engine_times_out_only_when_asked(front):
    f = front([3, OK], args=("--upstream-idle-s", "0.3")); assert f.ask(post()).startswith(b"HTTP/1.1 504"); assert f.row()["outcome"] == "timeout"

def fn(name, **k): return {"type": "function", "function": {"name": name, **k}}
def rewritten(**j): return json.loads(cp.rewrite(json.dumps({"model": "x", **j}).encode(), set(), "e")[0])
@pytest.mark.parametrize("perm", [None, {}, [], "ask_only", {"mode": "read_only"}, {"mode": "Ask_only"}, {"mode": None}, {"allow_tools": "read"}, {"allow_tools": None}, {"allow_tools": [1]}, {"mode": "ask_only", "extra": 1}])
def test_unknown_permissions_are_refused(perm):
    with pytest.raises(cp.Reject) as e: rewritten(tools=[fn("delete")], foxfire_permissions=perm)
    assert e.value.status == 400
def test_unknown_permissions_never_reach_the_engine(front):
    f = front([OK]); r = f.ask(post(json.dumps({"tools": [fn("delete")], "foxfire_permissions": {"mode": "read_only"}}).encode()))
    assert r.startswith(b"HTTP/1.1 400") and not f.seen
def test_both_limits_apply_together():
    t = [fn("a", **{"x-readonly": True}), fn("b", **{"x-readonly": True}), fn("c")]
    assert rewritten(tools=t, foxfire_permissions={"mode": "ask_only", "allow_tools": ["b", "c"]})["tools"] == [t[1]]
def test_flat_and_legacy_tools_are_filtered():
    flat = [{"type": "function", "name": "read"}, {"type": "function", "name": "delete"}, {"type": "function", "name": ["read"]}, "read", None]
    j = rewritten(tools=flat, functions=[{"name": "read"}, {"name": "delete"}], function_call={"name": "delete"}, foxfire_permissions={"allow_tools": ["read"]})
    assert j["tools"] == flat[:1] and j["functions"] == [{"name": "read"}] and "function_call" not in j
@pytest.mark.parametrize("choice, kept", [("auto", True), (fn("read"), True), ({"type": "function", "name": "read"}, True), (fn("delete"), False), ({"type": "function", "name": "delete"}, False), ({"type": "odd"}, False), (7, False)])
def test_tool_choice_cannot_name_a_withheld_tool(choice, kept):
    assert ("tool_choice" in rewritten(tools=[fn("read"), fn("delete")], tool_choice=choice, foxfire_permissions={"allow_tools": ["read"]})) is kept
def test_allowed_tools_choice_is_narrowed():
    c = {"type": "allowed_tools", "allowed_tools": {"mode": "auto", "tools": [fn("read"), fn("delete")]}}
    j = rewritten(tools=[fn("read"), fn("delete")], tool_choice=c, foxfire_permissions={"allow_tools": ["read"]})
    assert j["tool_choice"]["allowed_tools"]["tools"] == [fn("read")]
def test_no_permissions_changes_nothing():
    j = {"tools": [fn("delete")], "tool_choice": fn("delete")}; assert {k: v for k, v in rewritten(**j).items() if k != "model"} == j

import json, pathlib, socket, subprocess, sys, threading, time, http.server, http.client, socketserver
ROOT = pathlib.Path(__file__).resolve().parents[2]
PROXY = ROOT / "deploy/foxfire/compat_proxy.py"
SEEN = {"bodies": [], "closed": threading.Event()}
def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
class Up(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/v1/models" and SEEN.get("loading"):
            b = json.dumps({"object": "list", "data": [{"id": "qwen4-35b-a3b", "status": {"value": "loading"}}]}).encode()
        else: b = json.dumps({"object": "list", "data": [{"id": "qwen4-35b-a3b", "object": "model", "owned_by": "basalt", "status": {"value": "loaded"}}]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); body = self.rfile.read(n); SEEN["bodies"].append(json.loads(body)); j = SEEN["bodies"][-1]
        if j.get("stream"):
            self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Connection", "close"); self.end_headers()
            try:
                for i in range(50):
                    self.wfile.write(f'data: {{"model":"qwen4-35b-a3b","i":{i}}}\n\n'.encode()); self.wfile.flush(); time.sleep(0.05)
            except (BrokenPipeError, ConnectionResetError):
                SEEN["closed"].set()
            self.close_connection = True; return
        b = json.dumps({"model": j["model"], "usage": {"prompt_tokens": 1, "completion_tokens": 2}}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
class TS(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True
def start():
    up = TS(("127.0.0.1", 0), Up); threading.Thread(target=up.serve_forever, daemon=True).start()
    pp = free_port(); tel = pathlib.Path(f"/tmp/proxy-tel-{pp}.jsonl"); tel.unlink(missing_ok=True)
    pr = subprocess.Popen([sys.executable, str(PROXY), "--listen", f"127.0.0.1:{pp}", "--upstream", f"127.0.0.1:{up.server_address[1]}", "--telemetry", str(tel)], stdout=subprocess.PIPE)
    pr.stdout.readline()
    return up, pr, pp, tel
def test_legacy_model_is_rewritten_and_response_is_truthful():
    up, pr, pp, tel = start()
    try:
        c = http.client.HTTPConnection("127.0.0.1", pp); c.request("POST", "/v1/chat/completions", json.dumps({"model": "inkling-2-mini", "messages": [], "tools": [{}], "max_tokens": 9}), {"Content-Type": "application/json"})
        r = c.getresponse(); d = json.loads(r.read())
        assert SEEN["bodies"][-1]["model"] == "qwen4-35b-a3b" and d["model"] == "qwen4-35b-a3b" and r.status == 200
        c = http.client.HTTPConnection("127.0.0.1", pp); c.request("POST", "/v1/chat/completions", json.dumps({"model": "other", "messages": []}), {"Content-Type": "application/json"}); c.getresponse().read()
        assert SEEN["bodies"][-1]["model"] == "other"
        time.sleep(0.2); rows = [json.loads(l) for l in tel.read_text().splitlines()]
        assert rows[0]["requested_model"] == "inkling-2-mini" and rows[0]["n_tools"] == 1 and rows[0]["max_tokens"] == 9 and rows[0]["outcome"] == "ok"
        assert not any("messages" in r or "content" in r for r in rows)
    finally: pr.kill(); up.shutdown()
def test_models_lists_the_alias():
    up, pr, pp, tel = start()
    try:
        c = http.client.HTTPConnection("127.0.0.1", pp); c.request("GET", "/v1/models"); d = json.loads(c.getresponse().read())
        ids = [m["id"] for m in d["data"]]; assert ids == ["qwen4-35b-a3b", "inkling-2-mini"] and d["data"][1]["alias_of"] == "qwen4-35b-a3b"
    finally: pr.kill(); up.shutdown()
def test_stream_is_incremental_and_client_cancel_reaches_upstream():
    up, pr, pp, tel = start(); SEEN["closed"].clear()
    try:
        s = socket.create_connection(("127.0.0.1", pp)); body = json.dumps({"model": "qwen4-35b-a3b", "stream": True}).encode()
        s.sendall(b"POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
        t0 = time.time(); got = b""
        while b'"i":2' not in got: got += s.recv(4096)
        assert time.time() - t0 < 1.0   # three events arrive long before the 2.5 s the whole stream takes
        s.close()
        assert SEEN["closed"].wait(3)
        time.sleep(0.3); rows = [json.loads(l) for l in tel.read_text().splitlines()]
        assert rows[-1]["outcome"] == "client_cancel" and rows[-1]["stream"] is True
    finally: pr.kill(); up.shutdown()

def test_health_reports_model_readiness_not_liveness():
    up, pr, pp, tel = start()
    try:
        SEEN["loading"] = True
        c = http.client.HTTPConnection("127.0.0.1", pp); c.request("GET", "/health"); r = c.getresponse(); d = json.loads(r.read())
        assert r.status == 503 and d["ready"] is False and r.getheader("Retry-After") == "2"
        SEEN["loading"] = False
        c = http.client.HTTPConnection("127.0.0.1", pp); c.request("GET", "/ready"); r = c.getresponse(); d = json.loads(r.read())
        assert r.status == 200 and d["ready"] is True
    finally: SEEN["loading"] = False; pr.kill(); up.shutdown()
def test_permissions_withhold_mutating_tools():
    import importlib.util
    spec = importlib.util.spec_from_file_location("cp", PROXY); cp = importlib.util.module_from_spec(spec); spec.loader.exec_module(cp)
    ro = {"type": "function", "function": {"name": "list_tables", "x-readonly": True}}; mu = {"type": "function", "function": {"name": "run_query"}}
    b, m = cp.rewrite(json.dumps({"model": "x", "tools": [ro, mu], "foxfire_permissions": {"mode": "ask_only"}}).encode(), set(), "e")
    j = json.loads(b); assert [t["function"]["name"] for t in j["tools"]] == ["list_tables"] and "foxfire_permissions" not in j and m["tools_withheld"] == 1
    b, m = cp.rewrite(json.dumps({"model": "x", "tools": [mu], "tool_choice": "auto", "foxfire_permissions": {"allow_tools": []}}).encode(), set(), "e")
    j = json.loads(b); assert "tools" not in j and "tool_choice" not in j
    b, m = cp.rewrite(json.dumps({"model": "x", "tools": [ro, mu]}).encode(), set(), "e")
    assert len(json.loads(b)["tools"]) == 2

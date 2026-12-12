"""A stdlib OpenAI-compatible stub for testing the runner on a machine with no GPU.

It finds the plan's turn from the last user message (the longest turn question the message contains) and answers with the oracle reply or
a corrupted one. Live tool-loop turns get a `tool_calls` stream first and the answer once a tool message follows. For every request it
appends one `basalt serve: prompt N tokens = R reused + X read ...` line to a log file, with R from the longest shared prefix with an
earlier request (a toy prefix cache), unless mode is "nolog".
modes: oracle | corrupt | nolog (oracle replies, no engine lines)
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tasks as T  # noqa: E402
def n_tokens(text):
    return (len(text) + 2) // 3
class Mock:
    def __init__(self, plan, mode="oracle", log_path=None, port=0):
        self.plan, self.mode, self.log_path = plan, mode, log_path
        self.prev, self.lock, self.count = [], threading.Lock(), 0
        mock = self
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass
            def do_GET(self):
                body = json.dumps({"data": [{"id": "mock", "status": {"value": "loaded"}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def do_POST(self):
                req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                mock.handle(self, req)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
        self.port = self.httpd.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
    def start(self):
        self.thread.start()
        return self
    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()
    def find_turn(self, messages):
        users = [m["content"] for m in messages if m.get("role") == "user" and isinstance(m.get("content"), str)]
        last = users[-1] if users else ""
        alltext = "\n".join(users)
        best, key = None, None
        for t in self.plan.turns.values():
            if t.question in last:
                # the longest question wins; a tie (two sessions share a question) goes to the turn whose base question is in the history
                k = (len(t.question), t.base is not None and self.plan.turns[t.base].question in alltext)
                if key is None or k > key:
                    best, key = t, k
        return best
    def reply_for(self, turn, messages, tools):
        """-> (text, tool_calls)"""
        corrupt = self.mode == "corrupt"
        if turn is None:
            return "ANSWER: unknown", []
        if turn.live and tools and messages[-1].get("role") != "tool":
            v = turn.live["expect"] + ("x" if corrupt else "")
            return "", [{"name": turn.live["tool"], "arguments": json.dumps({turn.live["key"]: v})}]
        text = T.oracle_reply(turn)
        if corrupt:
            text = "I am not sure about that."
        return text, []
    def handle(self, h, req):
        msgs = req["messages"]
        turn = self.find_turn(msgs)
        text, calls = self.reply_for(turn, msgs, req.get("tools"))
        flat = [json.dumps(m, sort_keys=True) for m in msgs]
        n = sum(n_tokens(x) for x in flat)
        with self.lock:
            best = 0
            for p in self.prev:
                k = 0
                for a, b in zip(p, flat):
                    if a != b:
                        break
                    k += n_tokens(a)
                best = max(best, k)
            reused = min(best, max(0, n - 1))
            self.prev.append(flat)
            self.count += 1
            if self.mode != "nolog" and self.log_path:
                gen = n_tokens(text) + sum(n_tokens(c["arguments"]) for c in calls)
                with open(self.log_path, "a") as f:
                    f.write(f"basalt serve: prompt {n} tokens = {reused} reused + {n - reused} read in 12.5 ms (4000.0 tok/s), {gen} generated in 40.0 ms (90.0 tok/s), x\n")
        h.send_response(200)
        h.send_header("Content-Type", "text/event-stream")
        h.end_headers()
        def ev(obj):
            h.wfile.write(b"data: " + json.dumps(obj).encode() + b"\n\n")
            h.wfile.flush()
        time.sleep(0.01)
        if calls:
            ev({"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "call_m", "type": "function", "function": {"name": calls[0]["name"], "arguments": calls[0]["arguments"]}}]}}]})
        for i in range(0, len(text), 16):
            ev({"choices": [{"index": 0, "delta": {"content": text[i:i + 16]}}]})
        ev({"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls" if calls else "stop"}]})
        ev({"choices": [], "usage": {"prompt_tokens": n, "completion_tokens": n_tokens(text), "total_tokens": n + n_tokens(text)}})
        h.wfile.write(b"data: [DONE]\n\n")
        h.wfile.flush()

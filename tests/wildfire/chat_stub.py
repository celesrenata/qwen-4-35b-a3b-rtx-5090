"""A minimal OpenAI-style /v1/chat/completions stub for the FIREBREAK client tests (CPU only; no model). Streams one `word ` per content event,
then a finish chunk, then (optionally) a usage chunk, then `data: [DONE]`. `slots` bounds how many requests generate at once (the rest wait,
so a test sees queueing); `reply(messages, max_tokens)` returns the text (default: max_tokens words)."""
from __future__ import annotations
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class ChatStub:
    def __init__(self, token_delay=0.002, prefill_delay=0.0, reply=None, usage=True, slots=64, per_token=None, port=0):
        self.token_delay, self.prefill_delay, self.usage, self.reply = token_delay, prefill_delay, usage, reply
        self.port = port
        self.per_token = per_token                   # optional function(messages) -> token delay of that request
        self.sem = threading.Semaphore(slots)
        self.requests: list[dict] = []
        self.lock = threading.Lock()
        self.httpd = None
    def start(self) -> str:
        stub = self
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass
            def do_GET(self):
                self.send_response(200 if self.path == "/health" else 404)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"ok")
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                msgs, mt = body["messages"], int(body.get("max_tokens", 16))
                text = stub.reply(msgs, mt) if stub.reply else "word " * mt
                words = text.split(" ")
                words = [w + " " for w in words[:-1]] + ([words[-1]] if words[-1] else [])
                words = words[:mt]
                with stub.lock:
                    stub.requests.append({"messages": msgs, "max_tokens": mt, "stream": bool(body.get("stream")), "t": time.monotonic()})
                ptok = max(1, len(json.dumps(msgs)) // 4)
                with stub.sem:
                    time.sleep(stub.prefill_delay)
                    delay = stub.per_token(msgs) if stub.per_token else stub.token_delay
                    if not body.get("stream"):
                        time.sleep(delay * len(words))
                        out = json.dumps({"choices": [{"message": {"content": "".join(words)}, "finish_reason": "length" if len(words) >= mt else "stop"}],
                                          "usage": {"prompt_tokens": ptok, "completion_tokens": len(words)}}).encode()
                        self.send_response(200)
                        self.send_header("Content-Length", str(len(out)))
                        self.end_headers()
                        self.wfile.write(out)
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    try:
                        for w in words:
                            time.sleep(delay)
                            self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": {"content": w}}]}).encode() + b"\n\n")
                            self.wfile.flush()
                        fin = "length" if len(words) >= mt else "stop"
                        self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": {}, "finish_reason": fin}]}).encode() + b"\n\n")
                        if stub.usage:
                            self.wfile.write(b"data: " + json.dumps({"choices": [], "usage": {"prompt_tokens": ptok, "completion_tokens": len(words)}}).encode() + b"\n\n")
                        self.wfile.write(b"data: [DONE]\n\n")
                        self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError):
                        pass
        class Server(ThreadingHTTPServer):
            daemon_threads = True
        self.httpd = Server(("127.0.0.1", self.port), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.httpd.server_address[1]}"
    def stop(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()

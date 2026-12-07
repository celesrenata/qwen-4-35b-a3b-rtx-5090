#!/usr/bin/env python3
"""Deterministic stub of the Basalt serve API for the server_regress tests (CPU, loopback, no model, never evidence).
Toy model: tokens are bytes (a retrieval question about 'the access code for the vault' is answered with that code first); the next token is a hash of the whole token list, so a correct server gives the same text whatever
its slots, cache or batching did. A `EOS@N` in the prompt makes token index N the end of the turn. Slots keep the KV (token list)
of their last request; the conversation cache is the longest common prefix of a free slot's KV with the prompt (at least 4 tokens).
Injected bugs (each one has the scenario that must catch it):
  stale-kv-after-longer         seq-long-then-short            a shorter request reads KV left by a longer one in the slot
  slot-contamination-after-cancel  cancel-slot-reuse           a cancelled request leaves state in its slot
  row-overrun-gt8               verify-rows-gt8 (spec on)      more than 8 verify rows in one window corrupt the output
  cache-restored-on-trimmed-kv  cache-reuse                    a full-conversation restore lands on KV missing its last token
  lost-eos-under-speculation    eos (spec on)                  EOS inside a speculative window (not at its first row) is lost
  ple-leak                      ple-reused-slot                a solo decode leaves PLE state that the next batched prefill into that slot reads
    stub_server.py --port N [--spec] [--bug NAME ...] [--draft-log FILE] [--corrupt-drafts]"""
from __future__ import annotations
import argparse
import json
import re
import select
import signal
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
BUGS = ("stale-kv-after-longer", "slot-contamination-after-cancel", "row-overrun-gt8", "cache-restored-on-trimmed-kv", "lost-eos-under-speculation", "ple-leak")
WIDTH = 4
def fold(tokens, h=2166136261):
    for t in tokens:
        h = ((h ^ t) * 16777619) & 0xFFFFFFFF
    return h
def lcp(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n
class Slot:
    def __init__(self):
        self.kv, self.busy, self.dirty, self.ple_dirty = [], False, 0, False
class Stub:
    def __init__(self, bugs=(), spec=False, n_slots=4, token_delay=0.002, prefill_delay=0.03, draft_log=None, corrupt_drafts=False):
        assert set(bugs) <= set(BUGS), bugs
        self.bugs, self.spec, self.token_delay, self.prefill_delay = set(bugs), spec, token_delay, prefill_delay
        self.slots = [Slot() for _ in range(n_slots)]
        self.cv, self.inflight, self.generating = threading.Condition(), 0, 0
        self.draft_log, self.corrupt_drafts, self.requests, self.cancelled = draft_log, corrupt_drafts, 0, 0
        self.httpd = None
    # ---- model
    def pick(self, ids):
        """(slot, source_kv). A prompt that extends a free slot's whole KV continues that slot; one that shares only a prefix with it
        branches into another free slot (the source keeps its conversation); no shared prefix: the lowest free slot."""
        with self.cv:
            while True:
                free = [s for s in self.slots if not s.busy]
                if free:
                    best = max(free, key=lambda s: (lcp(s.kv, ids), -self.slots.index(s)))
                    n = lcp(best.kv, ids)
                    if n < 4:
                        slot, src = free[0], []
                    elif n == len(best.kv):
                        slot, src = best, best.kv
                    else:
                        others = [s for s in free if s is not best]
                        slot, src = (others[0] if others else best), list(best.kv)
                    slot.busy = True
                    return slot, src
                self.cv.wait()
    def window_log(self, n_tokens):
        if not self.draft_log or not self.spec:
            return
        with self.cv, open(self.draft_log, "a") as f:
            for _ in range((n_tokens + WIDTH - 1) // WIDTH):
                f.write(f"W {WIDTH} {1 if self.corrupt_drafts else WIDTH - 1} 0 0.100 4.000 0.200\n")
    def generate(self, ids, max_tokens, prompt, emit, gone):
        """Yields nothing; calls emit(token) per token. Returns (gen, finish, cached, cancelled)."""
        self.requests += 1
        slot, source = self.pick(ids)
        with self.cv:
            self.inflight += 1
        try:
            kv_before = list(slot.kv)
            cached = lcp(source, ids)
            cached = cached if cached >= 4 else 0
            time.sleep(self.prefill_delay)
            with self.cv:
                batched = self.inflight > 1
            base = ids
            if "cache-restored-on-trimmed-kv" in self.bugs and cached and cached == len(source):
                base = ids[:cached - 1] + ids[cached:]
            h = fold(base)
            if "stale-kv-after-longer" in self.bugs and len(kv_before) > len(ids):
                h ^= fold(kv_before[len(ids):])
            if "slot-contamination-after-cancel" in self.bugs and slot.dirty:
                h ^= 0x5A5A5A5A * slot.dirty & 0xFFFFFFFF
                slot.dirty = 0
            if "ple-leak" in self.bugs and slot.ple_dirty and batched:
                h ^= 0x1234567
            if "ple-leak" in self.bugs:
                slot.ple_dirty = not batched
            m = re.search(r"EOS@(\d+)", prompt)
            eos_at = int(m.group(1)) if m else None
            nd = re.search(r"vault is (\S+?)\. ", prompt) if "What is the access code" in prompt else None   # toy retrieval: the code comes first
            forced = list(nd.group(1).encode()) if nd else []
            gen, finish, cancelled = [], "length", False
            with self.cv:
                self.generating += 1
            try:
                for i in range(max_tokens):
                    if gone():
                        cancelled = True
                        break
                    if eos_at is not None and i == eos_at and not ("lost-eos-under-speculation" in self.bugs and self.spec and i % WIDTH != 0):
                        finish = "stop"
                        break
                    t = forced[i] if i < len(forced) else 33 + ((h >> 7) % 90)
                    with self.cv:
                        rows = self.generating * (WIDTH if self.spec else 1)
                    if "row-overrun-gt8" in self.bugs and rows > 8:
                        t = 33 + ((t - 33 + 1) % 90)
                    h = ((h ^ t) * 16777619) & 0xFFFFFFFF
                    gen.append(t)
                    if not emit(t):
                        cancelled = True
                        break
                    time.sleep(self.token_delay)
            finally:
                with self.cv:
                    self.generating -= 1
            slot.kv = ids + gen
            if cancelled:
                self.cancelled += 1
                slot.dirty = len(gen) + 1 if "slot-contamination-after-cancel" in self.bugs else 0
            else:
                self.window_log(len(gen))
            return gen, finish, cached, cancelled
        finally:
            with self.cv:
                self.inflight -= 1
                slot.busy = False
                self.cv.notify_all()
    # ---- http
    def start(self, port=0, host="127.0.0.1"):
        stub = self
        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"
            def log_message(self, *a):
                pass
            def _send(self, code, obj, ctype="application/json"):
                body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def do_GET(self):
                if self.path == "/health":
                    self._send(200, {"status": "ok"})
                elif self.path == "/metrics":
                    self._send(200, f"stub_requests_total {stub.requests}\nstub_cancelled_total {stub.cancelled}\n".encode(), "text/plain")
                else:
                    self._send(404, {"error": "not found"})
            def _gone(self):
                try:
                    r, _, _ = select.select([self.connection], [], [], 0)
                    return bool(r) and self.connection.recv(1, socket.MSG_PEEK) == b""
                except OSError:
                    return True
            def do_POST(self):
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    body = json.loads(self.rfile.read(n) or b"{}")
                except (OSError, ValueError):
                    return          # a client that left before its request arrived
                if self.path == "/tokenize":
                    return self._send(200, {"tokens": list(body.get("content", "").encode())})
                chat = self.path == "/v1/chat/completions"     # ASCENSION E2: task_eval's endpoint (before, every task request of a rehearsal got 404 and task_eval exited 0)
                if self.path != "/v1/completions" and not chat:
                    return self._send(404, {"error": "not found"})
                if chat:
                    prompt, mt, stream = "\n".join(str(m.get("content")) for m in body.get("messages") or []), int(body.get("max_tokens") or 64), bool(body.get("stream"))
                else:
                    prompt, mt, stream = body["prompt"], int(body["max_tokens"]), bool(body.get("stream"))
                ids = list(prompt.encode())
                text = lambda toks: bytes(toks).decode("latin-1")
                if stream:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                def emit(t):
                    if not stream:
                        return True
                    try:
                        piece = {"delta": {"content": text([t])}} if chat else {"text": text([t])}
                        self.wfile.write(b"data: " + json.dumps({"choices": [dict(piece, finish_reason=None)]}).encode() + b"\n\n")
                        self.wfile.flush()
                        return True
                    except OSError:
                        return False
                gen, finish, cached, cancelled = stub.generate(ids, mt, prompt, emit, self._gone if stream else (lambda: False))
                if cancelled:
                    return
                usage = {"prompt_tokens": len(ids), "completion_tokens": len(gen), "prompt_tokens_details": {"cached_tokens": cached}}
                if stream:
                    try:
                        last = {"delta": {}} if chat else {"text": ""}
                        self.wfile.write(b"data: " + json.dumps({"choices": [dict(last, finish_reason=finish)], "usage": usage}).encode() + b"\n\ndata: [DONE]\n\n")
                    except OSError:
                        pass
                else:
                    out = {"message": {"role": "assistant", "content": text(gen)}} if chat else {"text": text(gen)}
                    self._send(200, {"choices": [dict(out, finish_reason=finish)], "usage": usage})
        class Server(ThreadingHTTPServer):
            request_queue_size = 128         # the default backlog of 5 resets simultaneous clients
        self.httpd = Server((host, port), H)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        return f"http://{host}:{self.httpd.server_address[1]}"
    def stop(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--spec", action="store_true")
    ap.add_argument("--bug", action="append", default=[], choices=BUGS)
    ap.add_argument("--draft-log")
    ap.add_argument("--corrupt-drafts", action="store_true")
    a = ap.parse_args(argv)
    s = Stub(a.bug, a.spec, draft_log=a.draft_log, corrupt_drafts=a.corrupt_drafts)
    s.start(a.port)
    done = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: done.set())
    signal.signal(signal.SIGTERM, lambda *_: done.set())
    done.wait()
    s.stop()
    return 0
if __name__ == "__main__":
    sys.exit(main())

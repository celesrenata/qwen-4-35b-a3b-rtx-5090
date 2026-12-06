#!/usr/bin/env python3
"""Dummy long-running server for the profiler lifecycle fixture (CPU, loopback, never evidence). /health answers 200; /gen?ms=N holds the request for N ms (a decode).
SIGINT prints `[server] stopped` and exits 0 (the engine's clean shutdown); SIGTERM and SIGKILL end it at once with no stopped line (what nsys's default --kill does)."""
import os
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
def on_int(*_):
    print("[server] stopped", flush=True)
    os._exit(0)
def on_term(*_):
    os._exit(143)
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/gen":
            time.sleep(int(parse_qs(u.query).get("ms", ["10"])[0]) / 1000)
        body = b"{}"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
def main():
    port = int(sys.argv[1])
    signal.signal(signal.SIGINT, on_int)
    signal.signal(signal.SIGTERM, on_term)
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    srv.daemon_threads = True
    print("[server] ready", flush=True)
    srv.serve_forever()
main()

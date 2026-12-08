"""Stdlib HTTP client for the Basalt serve package (serve/handler.py): /health, /tokenize, /v1/completions (plain and streaming), /metrics.
/v1/completions takes a string prompt (never token ids). `usage.prompt_tokens_details.cached_tokens` is the conversation-cache hit count
(serve/api/openai.py); `finish_reason` is stop (EOS) or length (max_tokens). Cancellation is a client disconnect (handler._watch_client)."""
from __future__ import annotations
import dataclasses
import http.client
import json
import os
import signal
import subprocess
import time
import urllib.parse
@dataclasses.dataclass
class Reply:
    status: int
    text: str = ""
    finish_reason: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cached_tokens: int | None = None       # None: the server did not report it
    token_ids: list | None = None          # only when the server returns them
    elapsed_s: float = 0.0
    error: str | None = None
    def as_dict(self) -> dict:
        return dataclasses.asdict(self)
class Client:
    def __init__(self, base_url: str, timeout: float = 600.0):
        u = urllib.parse.urlparse(base_url)
        self.host, self.port, self.timeout = u.hostname or "127.0.0.1", u.port or 80, timeout
    def _conn(self, timeout=None) -> http.client.HTTPConnection:
        return http.client.HTTPConnection(self.host, self.port, timeout=timeout or self.timeout)
    def _json(self, method: str, path: str, body=None, timeout=None):
        c = self._conn(timeout)
        try:
            c.request(method, path, json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json"})
            r = c.getresponse()
            raw = r.read()
            return r.status, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw.decode(errors="replace"))
        finally:
            c.close()
    def healthy(self) -> bool:
        try:
            return self._json("GET", "/health", timeout=5)[0] == 200
        except (OSError, ValueError, http.client.HTTPException):
            return False
    def wait_healthy(self, timeout: float, alive=lambda: True) -> bool:
        t0 = time.time()
        while time.time() - t0 < timeout and alive():
            if self.healthy():
                return True
            time.sleep(0.2)
        return False
    def tokenize(self, text: str) -> list[int]:
        st, r = self._json("POST", "/tokenize", {"content": text, "parse_special": True})
        if st != 200 or not isinstance(r, dict) or "tokens" not in r:
            raise RuntimeError(f"/tokenize returned {st}: {str(r)[:200]}")
        return list(r["tokens"])
    def metrics(self) -> str:
        return str(self._json("GET", "/metrics", timeout=10)[1])
    @staticmethod
    def _body(prompt, max_tokens, stream, seed):
        return {"prompt": prompt, "max_tokens": max_tokens, "temperature": 0, "seed": seed, "stream": stream}
    @staticmethod
    def _fill(rep: Reply, choice: dict, usage: dict | None) -> None:
        rep.finish_reason = choice.get("finish_reason") or rep.finish_reason
        if isinstance(choice.get("token_ids"), list):
            rep.token_ids = (rep.token_ids or []) + choice["token_ids"]
        if usage:
            rep.prompt_tokens = usage.get("prompt_tokens")
            rep.completion_tokens = usage.get("completion_tokens")
            rep.cached_tokens = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
    def complete(self, prompt: str, max_tokens: int, stream: bool = False, seed: int = 1) -> Reply:
        t0 = time.time()
        rep = Reply(status=0)
        c = self._conn()
        try:
            c.request("POST", "/v1/completions", json.dumps(self._body(prompt, max_tokens, stream, seed)).encode(), {"Content-Type": "application/json"})
            r = c.getresponse()
            rep.status = r.status
            if r.status != 200:
                rep.error = r.read()[:300].decode(errors="replace")
            elif not stream:
                d = json.loads(r.read())
                ch = d["choices"][0]
                rep.text = ch.get("text", "")
                self._fill(rep, ch, d.get("usage"))
            else:
                for line in r:
                    line = line.strip()
                    if not line.startswith(b"data:") or line.endswith(b"[DONE]"):
                        continue
                    d = json.loads(line[5:])
                    if d.get("choices"):
                        rep.text += d["choices"][0].get("text", "")
                        self._fill(rep, d["choices"][0], d.get("usage"))
                    elif d.get("usage"):
                        self._fill(rep, {}, d["usage"])
        except (OSError, ValueError, KeyError, http.client.HTTPException) as e:
            rep.error = repr(e)[:300]
        finally:
            c.close()
        rep.elapsed_s = round(time.time() - t0, 3)
        return rep
    def chat(self, messages: list[dict], max_tokens: int, effort: str = "none", seed: int = 1) -> Reply:
        """/v1/chat/completions (non-streaming), temperature 0, fixed reasoning_effort: the path whose encoder puts the effort instruction in its own system turn (PR 1327)."""
        t0 = time.time()
        rep = Reply(status=0)
        c = self._conn()
        try:
            body = {"messages": messages, "max_tokens": max_tokens, "temperature": 0, "seed": seed, "stream": False, "reasoning_effort": effort}
            c.request("POST", "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
            r = c.getresponse()
            rep.status = r.status
            if r.status != 200:
                rep.error = r.read()[:300].decode(errors="replace")
            else:
                d = json.loads(r.read())
                ch = d["choices"][0]
                rep.text = (ch.get("message") or {}).get("content") or ""
                self._fill(rep, ch, d.get("usage"))
        except (OSError, ValueError, KeyError, http.client.HTTPException) as e:
            rep.error = repr(e)[:300]
        finally:
            c.close()
        rep.elapsed_s = round(time.time() - t0, 3)
        return rep
    def cancel(self, prompt: str, max_tokens: int, after_chunks: int, seed: int = 1) -> dict:
        """Send a streaming request and drop the connection after `after_chunks` data chunks (0: before any is read, i.e. during prefill)."""
        got, c = 0, self._conn()
        try:
            c.request("POST", "/v1/completions", json.dumps(self._body(prompt, max_tokens, True, seed)).encode(), {"Content-Type": "application/json"})
            if after_chunks > 0:
                r = c.getresponse()
                for line in r:
                    if line.strip().startswith(b"data:"):
                        got += 1
                        if got >= after_chunks:
                            break
            return {"sent": True, "chunks_read": got, "after_chunks": after_chunks}
        except (OSError, http.client.HTTPException) as e:
            return {"sent": False, "error": repr(e)[:200], "chunks_read": got}
        finally:
            c.close()
class ServerProc:
    """Start the server command as a child (stdout and stderr to files), wait for /health, stop with SIGINT (kill after `grace`)."""
    def __init__(self, cmd: list[str], base_url: str, log_prefix: str, ready_timeout: float = 900.0, grace: float = 60.0):
        self.cmd, self.base_url, self.log_prefix, self.ready_timeout, self.grace = cmd, base_url, log_prefix, ready_timeout, grace
        self.proc = None
    def start(self) -> bool:
        os.makedirs(os.path.dirname(os.path.abspath(self.log_prefix)), exist_ok=True)
        self.proc = subprocess.Popen(self.cmd, stdout=open(self.log_prefix + ".stdout", "ab"), stderr=open(self.log_prefix + ".stderr", "ab"))
        return Client(self.base_url).wait_healthy(self.ready_timeout, lambda: self.proc.poll() is None)
    def stop(self) -> dict:
        if self.proc is None:
            return {}
        t0, killed = time.time(), False
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGINT)
        try:
            rc = self.proc.wait(timeout=self.grace)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            rc, killed = self.proc.wait(), True
        return {"returncode": rc, "killed_after_grace": killed, "exit_latency_s": round(time.time() - t0, 2)}

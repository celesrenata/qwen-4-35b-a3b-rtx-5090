#!/usr/bin/env python3
"""FOXFIRE compatibility front for the engine (OC-01, OC-07). Stdlib only. Listens where OmniRoute and Menagerie already connect (127.0.0.1:18081, exposed
to the OmniRoute tunnel by the existing socat unit) and forwards to `basalt serve` on a private port.
What it changes, and nothing else:
  - requests: a JSON body whose "model" is a legacy id (--legacy, default "inkling-2-mini") is forwarded with the engine's own id, so existing OmniRoute combos
    (`vllm/inkling-2-mini`) keep resolving. Responses always carry the engine's true model id (no response rewriting except GET /v1/models, below).
  - GET /v1/models: the engine's list plus one entry per legacy id (owned_by "foxfire-alias", `alias_of` = the engine's id) so syncs show both.
Readiness: GET /health, /api/health, /ready and /api/ready answer from the engine's model state, not from process liveness: 200 {"ready": true} once
  /v1/models reports status "loaded", otherwise 503 with Retry-After while the model loads or the engine is down (the engine itself answers /health 200 while loading, OC-01).
Tool permissions (opt-in per request, enforced before the engine sees the request): "foxfire_permissions": {"mode": "ask_only"} offers the model only the tools
  whose function definition carries "x-readonly": true; {"allow_tools": [names]} offers only those. The engine runs every tool call through its grammar, so a call
  to a tool that is not offered cannot be produced. Both together offer only tools that pass both. Any other value is refused with 400, never ignored. Chat tools
  ({"function": {...}}), flat tools ({"name": ...}) and legacy "functions" are filtered alike, and a tool_choice / function_call naming a withheld tool is dropped.
  The field is removed before forwarding. The engine executes no tools; the execution boundary itself is the
  client's (tools/ascend/tool_guard.py is the library for it).
What it measures, as metadata only (--telemetry FILE.jsonl, one row per request; no request or response text, no headers, no client address):
  ts, path, method, status, stream, requested_model, n_tools, max_tokens, bytes_in, bytes_out, ttfb_s, duration_s, outcome in {ok, upstream_error, client_cancel, timeout, bad_request}.
Cancellation: a client that closes its connection makes the proxy close the upstream connection at once (the engine ends that request); counted as client_cancel
  unless the whole response had already been relayed. An engine that is down, resets or stops short is upstream_error (502 if nothing was sent yet).
One request per connection (Connection: close) keeps framing trivial; responses are relayed byte for byte, so SSE streaming is unbuffered."""
import argparse, asyncio, json, sys, time
ap = argparse.ArgumentParser()
ap.add_argument("--listen", default="127.0.0.1:18081"); ap.add_argument("--upstream", default="127.0.0.1:18083"); ap.add_argument("--engine-model", default="qwen4-35b-a3b")
ap.add_argument("--legacy", default="inkling-2-mini", help="comma list of model ids accepted as the engine's model"); ap.add_argument("--telemetry", default="")
ap.add_argument("--max-body-mib", type=int, default=256)
ap.add_argument("--body-idle-s", type=float, default=60, help="give up on a request body after this long without a byte")
ap.add_argument("--upstream-idle-s", type=float, default=0, help="give up on the engine after this long without a byte; 0 = never (long prompts and queueing are silent)")
A = ap.parse_args() if __name__ == "__main__" else None
def hp(s): h, p = s.rsplit(":", 1); return h, int(p)
async def read_head(r):
    raw = await r.readuntil(b"\r\n\r\n")
    lines = raw.decode("latin-1").split("\r\n"); req = lines[0]; hdr = {}
    for l in lines[1:]:
        if ":" in l: k, v = l.split(":", 1); hdr[k.strip().lower()] = v.strip()
    return req, hdr, lines[1:-2]
class Reject(Exception):
    """the request is refused before the engine sees it"""
    def __init__(self, status, msg): super().__init__(msg); self.status = status; self.msg = msg
REASON = {400: "Bad Request", 408: "Request Timeout", 413: "Content Too Large", 431: "Request Header Fields Too Large", 502: "Bad Gateway", 504: "Gateway Timeout"}
async def read_body(r, hdr, limit, idle=60):
    async def take(n):
        out = bytearray()
        while len(out) < n:
            c = await asyncio.wait_for(r.read(min(n - len(out), 1 << 16)), idle)
            if not c: raise asyncio.IncompleteReadError(bytes(out), n)
            out += c
        return bytes(out)
    async def line():
        try: l = await asyncio.wait_for(r.readline(), idle)
        except ValueError: raise Reject(400, "chunk line too long")
        if not l.endswith(b"\n"): raise asyncio.IncompleteReadError(l, None)
        return l.strip()
    if "chunked" in hdr.get("transfer-encoding", "").lower():
        out = bytearray()
        while True:
            size = (await line()).split(b";")[0].strip()
            if not size or size.strip(b"0123456789abcdefABCDEF"): raise Reject(400, "bad chunk size")
            n = int(size, 16)
            if n == 0:
                while await line(): pass
                return bytes(out)
            if len(out) + n > limit: raise Reject(413, "body too large")
            out += await take(n)
            if await take(2) != b"\r\n": raise Reject(400, "bad chunk framing")
    cl = hdr.get("content-length", "") or "0"
    if not (cl.isascii() and cl.isdigit()): raise Reject(400, "bad Content-Length")
    if len(cl) > 18 or int(cl) > limit: raise Reject(413, "body too large")
    return await take(int(cl))
class Framing:
    """Follows an HTTP/1.1 response as its bytes pass, so the front knows when the client has all of it. `collect` keeps the decoded body."""
    def __init__(self, method="GET", collect=False):
        self.method = method; self.collect = collect; self.buf = b""; self.status = None; self.head = b""; self.body = bytearray()
        self.state = "head"; self.left = 0; self.sse = False; self.tail = b""; self.complete = False; self.done_event = False
    def _body(self, b):
        if self.collect: self.body += b
        if self.sse and not self.done_event:
            t = self.tail + b; self.done_event = b"\ndata: [DONE]\n" in t.replace(b"\r\n", b"\n"); self.tail = t[-32:]
    def _end(self): self.state = "end"; self.complete = True
    def feed(self, data):
        self.buf += data
        while not self.complete:
            if self.state == "head":
                head, sep, rest = self.buf.partition(b"\r\n\r\n")
                if not sep: return
                self.status = int(head.split(b" ", 2)[1]); self.buf = rest
                if 100 <= self.status < 200: continue
                self.head = head; h = {}
                for l in head.split(b"\r\n")[1:]:
                    k, _, v = l.partition(b":"); h[k.strip().lower()] = v.strip().lower()
                self.sse = h.get(b"content-type", b"").startswith(b"text/event-stream"); self.tail = b"\n"
                if self.method == "HEAD" or self.status in (204, 304): self._end()
                elif b"chunked" in h.get(b"transfer-encoding", b""): self.state = "size"
                elif b"content-length" in h:
                    self.left = int(h[b"content-length"]); self.state = "length"
                    if not self.left: self._end()
                else: self.state = "eof"
            elif self.state == "eof":
                self._body(self.buf); self.buf = b""; return
            elif self.state in ("length", "chunk"):
                if not self.buf: return
                b = self.buf[:self.left]; self.buf = self.buf[self.left:]; self.left -= len(b); self._body(b)
                if not self.left:
                    if self.state == "length": self._end()
                    else: self.state = "crlf"
            else:   # a line: chunk size, the CRLF after a chunk, or a trailer
                l, sep, rest = self.buf.partition(b"\n")
                if not sep: return
                self.buf = rest; l = l.strip()
                if self.state == "crlf": self.state = "size"
                elif self.state == "size":
                    self.left = int(l.split(b";")[0], 16); self.state = "chunk" if self.left else "trailer"
                elif not l: self._end()
    @property
    def delivered(self): return self.complete or self.done_event
    def eof_ok(self): return self.complete or self.state == "eof"
def permit(perm):
    """the predicate for one foxfire_permissions value; anything not documented is refused, because ignoring it would offer every tool"""
    if not isinstance(perm, dict) or not perm or set(perm) - {"mode", "allow_tools"}: raise Reject(400, 'foxfire_permissions must be {"mode": "ask_only"} and/or {"allow_tools": [names]}')
    if "mode" in perm and perm["mode"] != "ask_only": raise Reject(400, "foxfire_permissions.mode must be ask_only")
    allow = perm.get("allow_tools")
    if "allow_tools" in perm and not (isinstance(allow, list) and all(isinstance(x, str) for x in allow)): raise Reject(400, "foxfire_permissions.allow_tools must be a list of tool names")
    def ok(t):
        f = tool_def(t)
        return isinstance(f.get("name"), str) and ("mode" not in perm or f.get("x-readonly") is True) and ("allow_tools" not in perm or f["name"] in allow)
    return ok
def tool_def(t):
    if not isinstance(t, dict): return {}
    if "function" in t: return t["function"] if isinstance(t["function"], dict) else {}
    return t
def narrow_choice(c, names):
    """a tool_choice / function_call restricted to the offered names; None drops it"""
    if isinstance(c, str): return c
    if not isinstance(c, dict): return None
    for box in (c, c.get("allowed_tools")):
        if isinstance(box, dict) and isinstance(box.get("tools"), list):
            box["tools"] = [t for t in box["tools"] if tool_def(t).get("name") in names]
            return c if box["tools"] else None
    if "function" not in c and "name" not in c: return c if c.get("type") in ("auto", "any", "none", "required") else None
    return c if tool_def(c).get("name") in names else None
def rewrite(body, legacy, engine_model):
    """returns (new_body, meta) ; only JSON objects are looked at, anything else passes unchanged"""
    meta = {"stream": None, "requested_model": None, "n_tools": 0, "max_tokens": None}
    try: j = json.loads(body)
    except Exception: return body, meta
    if not isinstance(j, dict): return body, meta
    meta.update(stream=bool(j.get("stream")), requested_model=j.get("model") if isinstance(j.get("model"), str) else None,
                n_tools=len(j.get("tools") or []) if isinstance(j.get("tools"), list) else 0, max_tokens=j.get("max_tokens") or j.get("max_completion_tokens"))
    changed = False
    if isinstance(j.get("model"), str) and j["model"] in legacy:
        j["model"] = engine_model; changed = True
    if "foxfire_permissions" in j:
        changed = True; ok = permit(j.pop("foxfire_permissions")); withheld = 0
        for key, choice in (("tools", "tool_choice"), ("functions", "function_call")):
            tools = j.get(key) if isinstance(j.get(key), list) else []
            keep = [t for t in tools if ok(t)]; withheld += len(tools) - len(keep)
            if not keep: j.pop(key, None); j.pop(choice, None); continue
            j[key] = keep
            if choice in j:
                j[choice] = narrow_choice(j[choice], {tool_def(t)["name"] for t in keep})
                if j[choice] is None: del j[choice]
        meta["tools_withheld"] = withheld
    if changed: body = json.dumps(j, separators=(",", ":")).encode()
    return body, meta
def patch_models(body, legacy, engine_model):
    try:
        j = json.loads(body); data = j.get("data")
        if not isinstance(data, list): return body
        base = next((m for m in data if m.get("id") == engine_model), data[0] if data else None)
        if base is None: return body
        for lid in legacy:
            if not any(m.get("id") == lid for m in data):
                m = dict(base); m.update(id=lid, owned_by="foxfire-alias", alias_of=engine_model); data.append(m)
        return json.dumps(j).encode()
    except Exception: return body
async def model_ready():
    try:
        r, w = await asyncio.wait_for(asyncio.open_connection(*hp(A.upstream)), 3)
        w.write(b"GET /v1/models HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"); await w.drain()
        f = Framing(collect=True)
        async def pull():
            while not f.complete:
                c = await r.read(65536)
                if not c: break
                f.feed(c)
        try: await asyncio.wait_for(pull(), 5)
        finally: w.close()
        j = json.loads(bytes(f.body) or b"{}"); st = ((j.get("data") or [{}])[0].get("status") or {}).get("value")
        return st == "loaded", st
    except Exception as e:
        return False, type(e).__name__
async def client_gone(cr):
    """returns when the client closes its side; anything it sends after the request is ignored"""
    try:
        while await cr.read(65536): pass
    except ConnectionError: pass
async def reply_error(cw, status, msg):
    b = json.dumps({"error": {"message": msg, "type": "foxfire_front", "code": status}}).encode()
    cw.write((f"HTTP/1.1 {status} {REASON[status]}\r\nContent-Type: application/json\r\nContent-Length: {len(b)}\r\nConnection: close\r\n\r\n").encode() + b); await cw.drain()
    return len(b)
async def linger(cr, cw):
    """let the client read a refusal it did not expect: closing with its body unread would reset the connection under it"""
    try: cw.write_eof(); await asyncio.wait_for(client_gone(cr), 2)
    except (OSError, RuntimeError, asyncio.TimeoutError): pass
async def handle(cr, cw):
    t0 = time.monotonic(); row = {"ts": round(time.time(), 1), "path": None, "method": None, "status": None, "stream": None, "requested_model": None, "n_tools": 0, "max_tokens": None,
                                  "bytes_in": 0, "bytes_out": 0, "ttfb_s": None, "duration_s": None, "outcome": "ok"}
    uw = gone = rd = None; f = Framing()
    async def fail(outcome, status, msg, err=None):
        """the engine's side failed: say so to the client if the response has not started, and never count it as a client cancel"""
        row["outcome"] = outcome
        if err: row["error"] = err
        if not row["bytes_out"]: row["status"] = status; row["bytes_out"] = await reply_error(cw, status, msg)
    try:
        try: req, hdr, rest = await asyncio.wait_for(read_head(cr), 60)
        except asyncio.LimitOverrunError: raise Reject(431, "request head too large")
        try: method, path, _ = req.split(" ", 2)
        except ValueError: raise Reject(400, "bad request line")
        row.update(method=method, path=path.split("?")[0])
        body = await read_body(cr, hdr, A.max_body_mib << 20, getattr(A, "body_idle_s", 60)); row["bytes_in"] = len(body)
        meta = {}
        if body and method == "POST": body, meta = rewrite(body, A.legacy_set, A.engine_model)
        row.update({k: v for k, v in meta.items()})
        heads = [req] + [l for l in rest if l.split(":", 1)[0].strip().lower() not in ("content-length", "connection", "transfer-encoding", "expect")]
        heads += [f"Content-Length: {len(body)}", "Connection: close"]
        if method == "GET" and row["path"] in ("/health", "/api/health", "/ready", "/api/ready"):
            ok, detail = await model_ready()
            b = json.dumps({"status": "ok" if ok else "loading", "ready": ok, "detail": detail}).encode()
            cw.write(("HTTP/1.1 %s\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n%s\r\n" % ("200 OK" if ok else "503 Service Unavailable", len(b), "" if ok else "Retry-After: 2\r\n")).encode() + b)
            await cw.drain(); row.update(status=200 if ok else 503, bytes_out=len(b)); return
        try:
            ur, uw = await asyncio.wait_for(asyncio.open_connection(*hp(A.upstream)), 10)
            uw.write(("\r\n".join(heads) + "\r\n\r\n").encode("latin-1") + body); await uw.drain()
        except asyncio.TimeoutError: await fail("timeout", 504, "the engine did not accept the connection"); return
        except OSError as e: await fail("upstream_error", 502, "the engine is not reachable", type(e).__name__); return
        is_models = method == "GET" and row["path"] in ("/v1/models", "/models"); f = Framing(method, collect=is_models)
        gone = asyncio.ensure_future(client_gone(cr))
        while not f.complete:
            rd = asyncio.ensure_future(ur.read(65536))
            done, _ = await asyncio.wait({rd, gone}, return_when=asyncio.FIRST_COMPLETED, timeout=getattr(A, "upstream_idle_s", 0) or None)
            if not done: await fail("timeout", 504, "the engine went silent"); return
            if rd not in done:
                if not f.delivered: row["outcome"] = "client_cancel"
                break
            try: chunk = rd.result()
            except OSError as e: await fail("upstream_error", 502, "the engine closed the connection", type(e).__name__); return
            if not chunk:
                if not f.eof_ok(): await fail("upstream_error", 502, "the engine closed the connection", "truncated"); return
                break
            if row["ttfb_s"] is None: row["ttfb_s"] = round(time.monotonic() - t0, 3)
            f.feed(chunk); row["status"] = f.status
            if not is_models: cw.write(chunk); row["bytes_out"] += len(chunk); await cw.drain()
        if is_models and row["outcome"] == "ok":
            b2 = patch_models(bytes(f.body), A.legacy_set, A.engine_model)
            lines = [l for l in f.head.split(b"\r\n") if not l.lower().startswith((b"content-length", b"transfer-encoding"))]
            out = b"\r\n".join(lines + [b"Content-Length: " + str(len(b2)).encode()]) + b"\r\n\r\n" + b2
            cw.write(out); row["bytes_out"] = len(out); await cw.drain()
        if row["status"] is not None and row["status"] >= 500 and row["outcome"] == "ok": row["outcome"] = "upstream_error"
    except Reject as e:
        row.update(outcome="bad_request", status=e.status, error=e.msg)
        try: row["bytes_out"] = await reply_error(cw, e.status, e.msg); await linger(cr, cw)
        except OSError: pass
    except (ConnectionError, asyncio.IncompleteReadError):   # only the client's side gets here: the engine's errors are handled where they happen
        if row["outcome"] == "ok" and not f.delivered: row["outcome"] = "client_cancel"
    except asyncio.TimeoutError:
        row.update(outcome="timeout", status=408)
        try: await reply_error(cw, 408, "the request did not arrive in time")
        except OSError: pass
    except Exception as e:
        try: await fail("upstream_error", 502, "the front could not relay the response", type(e).__name__)
        except OSError: pass
    finally:
        row["duration_s"] = round(time.monotonic() - t0, 3)
        for t in (rd, gone):
            if t: t.cancel()
        for w in (uw, cw):
            try:
                if w: w.close()
            except Exception: pass
        if A.telemetry and row["path"]:
            try:
                with open(A.telemetry, "a") as fh: fh.write(json.dumps(row) + "\n")
            except Exception: pass
async def main():
    A.legacy_set = {x for x in A.legacy.split(",") if x}
    srv = await asyncio.start_server(handle, *hp(A.listen), limit=1 << 20)
    print("compat proxy", A.listen, "->", A.upstream, "legacy", sorted(A.legacy_set), flush=True)
    async with srv: await srv.serve_forever()
if __name__ == "__main__":
    asyncio.run(main())

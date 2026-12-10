#!/usr/bin/env python3
"""AFTERSHOCK AS-01 state checks on one engine configuration, inside a gpuq job. Greedy, R0M-KV, --max-running 6, --prompt-cache 8.
  isolation   six distinct ~12K-token prompts alone (one at a time), then all six at once: every concurrent answer must equal its solo answer
  reuse       conversation X (turn 1), then seven other conversations (more than the six slots: X's slot is reused and X parked), then X's turn 2
              (turn 1 + answer + follow-up): it must report cached prompt tokens > 0, and its answer must equal turn 2 sent to a COLD server (second boot,
              same flags) where nothing is cached
  cancel      a stream closed after 10 events; the next request on the same server answers, and its answer equals the cold answer of the same prompt
  retrieval   needle at 10%, 50%, 90% of a ~100K-token haystack: the answer must contain the needle value
Writes OUT/state.json with per-check evidence and ok flags; exit 0 only when every check is ok."""
import argparse, concurrent.futures as cf, hashlib, json, os, pathlib, shlex, signal, socket, subprocess, sys, time, urllib.error, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=18491); ap.add_argument("--extra", default=""); ap.add_argument("--spec", default="0"); ap.add_argument("--drafter", default="")
a = ap.parse_args(); OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"
def text(n, tag):
    return f"[{tag}] Report.\n" + "\n".join(f"Line {i}: unit {(i * 7 + len(tag)) % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n))
def chat(messages, max_tokens=96, timeout=1800):
    body = {"messages": messages, "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": False}
    r = urllib.request.Request(U + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(r, timeout=timeout))
    m = d["choices"][0]["message"]; c = m.get("content") or ""
    return {"text": c, "sha": hashlib.sha256(c.encode()).hexdigest(), "usage": d.get("usage", {})}
class Server:
    def __init__(self, tag):
        d = OUT / tag; d.mkdir(exist_ok=True); (d / "home").mkdir(exist_ok=True)
        self.cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "149504", "--max-running", "6",
                    "--spec", a.spec, "--kv", "nvfp4", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--prompt-cache", "8", "--conversation-cache-mib", "4096"] + (["--drafter", a.drafter] if a.drafter else []) + shlex.split(a.extra)
        self.f = open(d / "server.out", "w")
        self.p = subprocess.Popen(self.cmd, stdout=self.f, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(d / "home")), start_new_session=True)
        t0 = time.monotonic()
        while time.monotonic() - t0 < 900:
            if self.p.poll() is not None: raise SystemExit(f"{tag}: server exited")
            try:
                if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": return
            except Exception: pass
            time.sleep(0.5)
        raise SystemExit(f"{tag}: not loaded")
    def stop(self):
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(self.p.pid, s)
            except ProcessLookupError: break
            try: self.p.wait(timeout=60); break
            except subprocess.TimeoutExpired: continue
        self.f.close()
res = {"cmd_extra": a.extra, "checks": {}}
def save(): (OUT / "state.json").write_text(json.dumps(res, indent=1))
iso = [[{"role": "user", "content": text(450, f"iso{i}") + "\nWhich unit lists the most items on line 100? Explain briefly."}] for i in range(6)]
X1 = [{"role": "user", "content": text(700, "convX") + "\nWhat does line 3 say? Answer in one short sentence."}]
others = [[{"role": "user", "content": text(500, f"other{i}") + "\nSummarise line 3."}] for i in range(7)]
cancel_p = [{"role": "user", "content": "Write a 2000-word essay about rivers."}]
after_cancel = [{"role": "user", "content": text(200, "after") + "\nWhat does line 7 say?"}]
needles = []
for frac in (0.1, 0.5, 0.9):
    n = 3700; k = int(n * frac); lines = text(n, f"hay{frac}").split("\n")
    lines.insert(k + 1, f"Important: the vault code is {int(frac * 1000) + 4711}.")
    needles.append((frac, str(int(frac * 1000) + 4711), [{"role": "user", "content": "\n".join(lines) + "\nWhat is the vault code? Answer with the number only."}]))
s = Server("warm")
try:
    solo = [chat(m) for m in iso]
    with cf.ThreadPoolExecutor(6) as ex: conc = list(ex.map(chat, iso))
    res["checks"]["isolation"] = {"ok": all(x["sha"] == y["sha"] for x, y in zip(solo, conc)), "equal": [x["sha"] == y["sha"] for x, y in zip(solo, conc)]}; save()
    r1 = chat(X1, max_tokens=400)
    for m in others: chat(m)
    X2 = X1 + [{"role": "assistant", "content": r1["text"]}, {"role": "user", "content": "Now summarise lines 6 to 9."}]
    r2 = chat(X2)
    sk = socket.create_connection(("127.0.0.1", a.port)); body = json.dumps({"messages": cancel_p, "temperature": 0, "max_tokens": 3000, "reasoning_effort": "none", "stream": True}).encode()
    sk.sendall(b"POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
    got = b""; t0 = time.time()
    while got.count(b"data:") < 10 and time.time() - t0 < 120:
        ch = sk.recv(4096)
        if not ch: break
        got += ch
    sk.close(); time.sleep(1)
    rc = chat(after_cancel)
    ndl = [(frac, val, chat(m, max_tokens=16)) for frac, val, m in needles]
    res["checks"]["retrieval"] = {"ok": all(val in r["text"] for _, val, r in ndl), "answers": [(f, v, r["text"][:40], r["usage"].get("prompt_tokens")) for f, v, r in ndl]}; save()
finally:
    s.stop()
c = Server("cold")
try:
    r2c = chat(X2); rcc = chat(after_cancel)
finally:
    c.stop()
cached = (r2["usage"].get("prompt_tokens_details") or {}).get("cached_tokens", 0)
res["checks"]["reuse"] = {"ok": cached > 0 and r2["sha"] == r2c["sha"], "cached_tokens": cached, "turn1_completion_tokens": r1["usage"].get("completion_tokens"), "prompt_tokens": r2["usage"].get("prompt_tokens"), "warm_equals_cold": r2["sha"] == r2c["sha"], "warm_sha": r2["sha"], "cold_sha": r2c["sha"], "warm_head": r2["text"][:120], "cold_head": r2c["text"][:120]}
res["checks"]["cancel"] = {"ok": got.count(b"data:") >= 10 and rc["sha"] == rcc["sha"], "events_before_cancel": got.count(b"data:"), "after_equals_cold": rc["sha"] == rcc["sha"]}
warm_log = (OUT / "warm" / "server.out").read_text(errors="replace") + "".join(f.read_text(errors="replace") for f in (OUT / "warm" / "home").rglob("engine.log"))
res["evidence"] = {"cancelled_lines": warm_log.count("end=cancelled"), "parked_or_restored": [l[:200] for l in warm_log.splitlines() if "cache" in l.lower() and ("park" in l.lower() or "restor" in l.lower() or "reuse" in l.lower())][:12]}
res["all_ok"] = all(v["ok"] for v in res["checks"].values()); save()
print(json.dumps({k: v["ok"] for k, v in res["checks"].items()}))
sys.exit(0 if res["all_ok"] else 1)

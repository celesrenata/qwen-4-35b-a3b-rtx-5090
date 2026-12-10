#!/usr/bin/env python3
"""AS-01 long-context retrieval at full context: passkey needles (multi-token answers like COBALT-1352-LANTERN) at several
depths of a haystack sized to a target prompt length, one engine configuration per run. Upstream #1739 (ad97d277) saw the
FP8 indexer drop a needle block at 262144 cells, depth 0.5, with the pack's selection budget; this probe checks our port at
our own budget. Each needle is its own request on a fresh prompt (no cache reuse between depths: distinct haystack tags).
A needle passes only if the reply contains the exact passkey. Writes OUT/needle.json; exit 0 always (the job grades)."""
import argparse, json, os, pathlib, random, shlex, signal, subprocess, time, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=18497); ap.add_argument("--extra", default=""); ap.add_argument("--ctx", type=int, default=262144)
ap.add_argument("--target", type=int, default=258000, help="prompt tokens to aim for"); ap.add_argument("--depths", default="0.1,0.25,0.5,0.75,0.9")
ap.add_argument("--seeds", type=int, default=2, help="different passkeys/fillers per depth")
a = ap.parse_args(); OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"
WORDS = ["COBALT", "LANTERN", "HARBOR", "QUARTZ", "MAPLE", "FALCON", "EMBER", "GLACIER", "VELVET", "SPRUCE"]
def post(path, body, timeout=3600):
    return json.load(urllib.request.urlopen(urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=timeout))
def filler(n, tag):
    return [f"[{tag}] Line {i}: unit {(i * 7 + len(tag)) % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n)]
def prompt(n, tag, depth, key):
    lines = filler(n, tag); lines.insert(int(n * depth), f"Important: the passkey is {key}. Remember it.")
    return "\n".join(lines) + "\nWhat is the passkey? Answer with the passkey only."
def count(text):
    return post("/v1/messages/count_tokens", {"model": "x", "max_tokens": 1, "messages": [{"role": "user", "content": text}]})["input_tokens"]
d = OUT / "server"; d.mkdir(exist_ok=True); (d / "home").mkdir(exist_ok=True)
cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(a.ctx), "--max-running", "1",
       "--spec", "0", "--kv", "nvfp4", "--greedy", "--gpu", "0"] + shlex.split(a.extra)
f = open(d / "server.out", "w")
p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(d / "home")), start_new_session=True)
res = {"cmd": cmd, "env": {k: v for k, v in os.environ.items() if k.startswith("BASALT_")}, "needles": []}
try:
    t0 = time.monotonic()
    while True:
        if p.poll() is not None: raise SystemExit("server exited")
        try:
            if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": break
        except Exception: pass
        if time.monotonic() - t0 > 900: raise SystemExit("not loaded")
        time.sleep(0.5)
    n = int(a.target / 24)
    for _ in range(8):   # size the haystack to the target with the engine's own count
        c = count(prompt(n, "h50s0", 0.5, "COBALT-0000-LANTERN"))   # same tag width as the needles' tags
        if abs(c - a.target) < 300: break
        n = int(n * a.target / c)
    for depth in [float(x) for x in a.depths.split(",")]:
        for s in range(a.seeds):
            r = random.Random(f"{depth}-{s}")
            key = f"{r.choice(WORDS)}-{r.randrange(1000, 9999)}-{r.choice(WORDS)}"
            text = prompt(n, f"h{int(depth * 100):02d}s{s}", depth, key)
            if count(text) + 24 > a.ctx: raise SystemExit(f"calibration: prompt {count(text)} tokens does not fit {a.ctx}")
            t1 = time.time()
            out = post("/v1/chat/completions", {"messages": [{"role": "user", "content": text}], "temperature": 0, "max_tokens": 24, "reasoning_effort": "none", "stream": False})
            ans = out["choices"][0]["message"].get("content") or ""
            res["needles"].append({"depth": depth, "seed": s, "key": key, "answer": ans[:80], "ok": key in ans, "prompt_tokens": out.get("usage", {}).get("prompt_tokens"), "s": round(time.time() - t1, 1)})
            (OUT / "needle.json").write_text(json.dumps(res, indent=1))
finally:
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, sig)
        except ProcessLookupError: break
        try: p.wait(timeout=60); break
        except subprocess.TimeoutExpired: continue
    f.close()
res["passed"] = sum(x["ok"] for x in res["needles"]); res["total"] = len(res["needles"])
(OUT / "needle.json").write_text(json.dumps(res, indent=1))
print(json.dumps({"passed": res["passed"], "total": res["total"]}))

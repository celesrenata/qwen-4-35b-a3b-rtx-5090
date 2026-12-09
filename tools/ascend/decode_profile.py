#!/usr/bin/env python3
"""ASCEND-02: native decode time per token of one pack, plain and with the engine's own `--profile` stage times. Runs on esnixi inside a gpuq job.
One pack per invocation (R0, V1..V4, R0M-KV), spec 0, one session, INTEGRATED engine, NVFP4 KV, greedy. Phase `plain` (no --profile): the server's own
`tg=` rate of every request -> microseconds per token. Phase `profile` (--profile): the engine's stage-time lines are copied verbatim into stage.txt for
parsing on the Mac (their format is read from the engine, not assumed). Same prompts, same 512-token limit for every pack; each request's text is hashed and
kept so the Mac can measure how long the packs' greedy streams stay identical (matched streams) before timing is compared.
"""
import argparse, hashlib, json, os, pathlib, re, signal, subprocess, time, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--prof", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--tag", required=True); ap.add_argument("--port", type=int, default=18461); ap.add_argument("--reps", type=int, default=3)
ap.add_argument("--max-tokens", type=int, default=512); ap.add_argument("--no-profile", action="store_true")
a = ap.parse_args()
OUT = pathlib.Path(a.out) / a.tag; OUT.mkdir(parents=True, exist_ok=True)
PROMPTS = {
    "coding": "Write a Python function merge_intervals(intervals) that merges overlapping closed intervals and returns them sorted, with a docstring and three doctest examples. Reply with code only.",
    "reasoning": "A farmer has 17 sheep. All but 9 run away, then he buys twice as many as remain, and then a third of the flock is sold. Work out step by step how many sheep he has now, checking each step.",
    "prose": "Explain in detail how a log-structured merge tree handles writes, reads and compaction, with concrete numbers for a database holding 1 TB.",
}
def post(body):
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=900))
def phase(name, extra):
    d = OUT / name; d.mkdir(exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "16384", "--greedy", "--gpu", "0",
           "--eos-ids", "248046,248044", "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", "1", "--prefill", "256", "--spec", "0"] + extra
    out = open(d / "server.out", "w")
    p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
    t0 = time.monotonic(); ok = False
    while time.monotonic() - t0 < 900:
        if p.poll() is not None: break
        try:
            if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": ok = True; break
        except Exception: pass
        time.sleep(0.5)
    r = {"phase": name, "cmd": cmd, "loaded": ok, "boot_s": round(time.monotonic() - t0, 1), "reqs": []}
    try:
        if ok:
            for rep in range(-1, a.reps):
                for kind, text in PROMPTS.items():
                    try:
                        m = post({"messages": [{"role": "user", "content": text}], "temperature": 0, "max_tokens": a.max_tokens, "reasoning_effort": "none", "stream": False})
                        c = m["choices"][0]["message"].get("content") or ""
                        r["reqs"].append({"rep": rep, "kind": kind, "sha": hashlib.sha256(c.encode()).hexdigest(), "text": c, "completion_tokens": m["usage"]["completion_tokens"]})
                    except Exception as ex:
                        r["reqs"].append({"rep": rep, "kind": kind, "error": repr(ex)[:200]})
    finally:
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(p.pid, s)
            except ProcessLookupError: break
            try: p.wait(timeout=60); break
            except subprocess.TimeoutExpired: continue
        out.close()
    txt = (d / "server.out").read_text(errors="replace")
    logs = sorted(home.glob(".cache/basalt/*/engine.log"), key=lambda x: x.stat().st_mtime)
    elog = logs[-1].read_text(errors="replace") if logs else ""
    done = [{"tg": int(m.group(1)), "tok_s": float(m.group(2))} for m in re.finditer(r"done\s+pp=\d+/\d+c?\s+[\d.]+s\s+(?:\d+t/s\s+)?tg=(\d+)\s+([\d.]+)t/s", txt)]
    for q, dn in zip(r["reqs"], done): q.update(dn)
    for q in r["reqs"]:
        if q.get("tok_s"): q["us_per_token"] = round(1e6 / q["tok_s"], 1)
    (d / "stage.txt").write_text("\n".join(l for l in (elog + "\n" + txt).splitlines() if re.search(r"stage|profile|decode window|us/tok|µs|gpu time|gaps", l, re.I)))
    (d / "engine.log").write_text(elog)
    (OUT / f"{name}.json").write_text(json.dumps(r, indent=1))
    return r
res = {"tag": a.tag, "pack": a.pack}
res["plain"] = phase("plain", [])
res["profile"] = phase("profile", ["--profile"]) if not a.no_profile else {"reqs": []}
(OUT / "summary.json").write_text(json.dumps({"tag": a.tag, "pack": a.pack,
    "plain_us_per_token": [q.get("us_per_token") for q in res["plain"]["reqs"] if q["rep"] >= 0],
    "profile_us_per_token": [q.get("us_per_token") for q in res["profile"]["reqs"] if q["rep"] >= 0]}, indent=1))
print(a.tag, "plain us/token", [q.get("us_per_token") for q in res["plain"]["reqs"] if q["rep"] >= 0])

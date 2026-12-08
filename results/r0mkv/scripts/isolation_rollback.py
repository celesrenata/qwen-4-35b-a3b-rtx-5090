#!/usr/bin/env python3
"""FEAT-002 session (d): isolation and rollback checks through the HTTP server (gate section 8).
  isolation_rollback.py --tag TAG --pack PACK --engine DIR --out OUTROOT --kv int8|nvfp4 --serve-py DIR [--port 18291]
Boot 1 (--spec 2, --max-running 4):
  isolation  4 concurrent requests, distinct canaries, long distinct filler; each answer must contain only its own canary and equal its solo run
  snapshot   the same long prompt twice (second is served from the engine's conversation checkpoint); greedy outputs must be equal
Boot 2 (--spec 0): the same prompts greedy; speculative (boot 1) and non-speculative outputs must be equal text
  (speculative rollback: rejected drafts must not change the committed stream).
Results: OUT/TAG/isolation-rollback-<kv>.json with every output and a verdict per check. Divergences are recorded with the first differing token index."""
import argparse, concurrent.futures as cf, json, os, pathlib, signal, subprocess, sys, time, urllib.request
ap = argparse.ArgumentParser()
for k in ("tag", "pack", "engine", "out", "kv", "serve-py"): ap.add_argument("--" + k, required=True)
ap.add_argument("--port", type=int, default=18291); ap.add_argument("--max-new", type=int, default=400)
a = ap.parse_args()
O = pathlib.Path(a.out) / a.tag; O.mkdir(parents=True, exist_ok=True)
FILL = "\n".join(f"Line {i}: the quarterly report for unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(900))
CAN = ["ZEBRA-4417", "OTTER-9082", "FALCON-3356", "MARMOT-7721"]
def post(body, timeout=900):
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))
def chat(content, system=None):
    m = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": content}]
    d = post({"messages": m, "temperature": 0, "seed": 1, "max_tokens": a.max_new, "reasoning_effort": "low", "stream": False})
    msg = d["choices"][0]["message"]   # reasoning (if returned separately) + content: the low-effort thinking can hold the canary
    return (msg.get("reasoning_content") or msg.get("reasoning") or "") + "\n<content>\n" + (msg.get("content") or "")
def prompts():
    iso = [(f"The secret code for this conversation is {c}. Remember it.\n{FILL[i * 300:i * 300 + 20000]}", "State the secret code of this conversation and nothing else.") for i, c in enumerate(CAN)]
    return iso
def boot(spec):
    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "32768", "--spec", str(spec),
           "--prefill", "256", "--max-running", "4", "--gpu", "0", "--vram-reserve-mib", "1024", "--kv", a.kv]
    p = subprocess.Popen(cmd, stdout=open(O / f"server-spec{spec}-{a.kv}.out", "w"), stderr=subprocess.STDOUT, start_new_session=True)
    t0 = time.time()
    while time.time() - t0 < 900:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{a.port}/health", timeout=3); return p
        except Exception: time.sleep(5)
    os.killpg(p.pid, signal.SIGTERM); raise SystemExit("server not ready")
def stop(p):
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, s)
        except ProcessLookupError: break
        try: p.wait(timeout=45); break
        except subprocess.TimeoutExpired: continue
def first_diff(x, y):
    n = min(len(x), len(y))
    return next((i for i in range(n) if x[i] != y[i]), None if len(x) == len(y) else n)
res = {"kv": a.kv, "pack": a.pack, "checks": {}}
P = prompts()
p = boot(2)
try:
    solo = [chat(q, s) for s, q in P]
    with cf.ThreadPoolExecutor(4) as ex: conc = list(ex.map(lambda sq: chat(sq[1], sq[0]), P))
    iso = []
    for i, c in enumerate(CAN):
        others = [x for j, x in enumerate(CAN) if j != i]
        iso.append(dict(canary=c, own_in_answer=c in conc[i], foreign_in_answer=[x for x in others if x in conc[i]], equals_solo=conc[i] == solo[i], solo=solo[i], concurrent=conc[i]))
    res["checks"]["isolation"] = dict(cases=iso, ok=all(r["own_in_answer"] and not r["foreign_in_answer"] and r["equals_solo"] for r in iso))
    long_q = ("Summarise the first and last line of this report in one sentence.\n" + FILL)
    first, second = chat(long_q), chat(long_q)
    res["checks"]["snapshot_restore"] = dict(first=first, second=second, ok=first == second, first_diff=first_diff(first, second))
    spec_out = [chat(q, s) for s, q in P] + [first]
finally:
    stop(p)
time.sleep(15)
p = boot(0)
try:
    plain = [chat(q, s) for s, q in P] + [chat(long_q)]
finally:
    stop(p)
res["checks"]["speculative_rollback"] = dict(cases=[dict(spec=s, plain=b, equal=s == b, first_diff=first_diff(s, b)) for s, b in zip(spec_out, plain)],
                                             ok=all(s == b for s, b in zip(spec_out, plain)))
res["verdict"] = "PASS" if all(c["ok"] for c in res["checks"].values()) else "FAIL"
json.dump(res, open(O / f"isolation-rollback-{a.kv}.json", "w"), indent=1)
print(res["verdict"], {k: v["ok"] for k, v in res["checks"].items()})

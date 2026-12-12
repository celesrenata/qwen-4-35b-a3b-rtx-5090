#!/usr/bin/env python3
"""CROWN up2 short probes on esnixi inside a gpuq job (one server per scenario, switches come from the environment).
  yield : a long prompt read, then a short request while it reads (BASALT_QWEN4_PREFILL_YIELD=1 is set by the job)
  reply : three chained turns of one conversation, each the previous messages + the reply (BASALT_QWEN4_REPLY_REUSE=1; mtp drafter, int8 KV)
  depth : two solo requests on the DFlash2 drafter (BASALT_QWEN4_COST_DEPTH=1)
Writes <out>/probe.json: loaded, request results (wall, tokens, sha), and the engine's own log lines that match the scenario's patterns
(read from server.out and engine.log, never from file names). The job grades them."""
import argparse, concurrent.futures as cf, hashlib, json, os, pathlib, re, shlex, signal, subprocess, threading, time, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--prof", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--scenario", required=True, choices=["yield", "reply", "depth"]); ap.add_argument("--port", type=int, default=18441)
ap.add_argument("--long-lines", type=int, default=3400)   # about 88000 tokens: a 65536-row part and a rest of more than 16384
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
def body_text(n):
    return "\n".join(f"Line {i}: the quarterly report for unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n))
def chat(messages, max_tokens):
    body = {"messages": messages, "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": False}
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.monotonic(); d = json.load(urllib.request.urlopen(r, timeout=1800)); wall = time.monotonic() - t0
    text = d["choices"][0]["message"].get("content") or ""; u = d.get("usage", {})
    return {"wall_s": round(wall, 2), "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"), "sha": hashlib.sha256(text.encode()).hexdigest(), "text": text, "t_end": time.monotonic()}
base = ["--max-context", "98304", "--greedy", "--gpu", "0", "--eos-ids", "248046,248044", "--expert-profile", a.prof, "--max-running", "4", "--prefill", "16384"]
if a.scenario == "yield": flags = base + ["--kv", "nvfp4", "--spec", "0"]
elif a.scenario == "reply": flags = base + ["--kv", "int8", "--spec", "3", "--drafter", "mtp"]
else: flags = base + ["--kv", "nvfp4", "--spec", "8", "--drafter", "dflash2"]
home = OUT / "home"; home.mkdir(exist_ok=True)
cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port)] + flags
out = open(OUT / "server.out", "w")
p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
t0 = time.monotonic(); ok = False
while time.monotonic() - t0 < 900:
    if p.poll() is not None: break
    try:
        if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": ok = True; break
    except Exception: pass
    time.sleep(0.5)
res = {"engine": a.engine, "scenario": a.scenario, "cmd": cmd, "loaded": ok, "env": {k: v for k, v in os.environ.items() if k.startswith("BASALT_QWEN4_")}, "requests": [], "error": None}
try:
    if ok:
        chat([{"role": "user", "content": "Say hello."}], 8)   # warm-up
        if a.scenario == "yield":
            # two long prompts (the second is admitted to another slot while the first reads) and a short request meanwhile
            def long_msg(tag): return [{"role": "user", "content": f"[yield-{tag}] Below is a report.\n" + body_text(a.long_lines) + "\nSummarize the first three lines."}]
            box = {}
            def run(name, msgs, mt): box[name] = chat(msgs, mt)
            ths = [threading.Thread(target=run, args=("long1", long_msg("one"), 32))]
            ths[0].start(); time.sleep(0.4)
            ths.append(threading.Thread(target=run, args=("long2", long_msg("two"), 32))); ths[1].start(); time.sleep(0.6)
            ths.append(threading.Thread(target=run, args=("short", [{"role": "user", "content": "[yield-short] Name one primary color."}], 16))); ths[2].start()
            for t in ths: t.join()
            res["requests"] = [{"name": n, **{k: v for k, v in box[n].items() if k != "text"}} for n in ("long1", "long2", "short") if n in box]
        elif a.scenario == "reply":
            def turn(msgs, mt=48): return chat(msgs, mt)
            def add(name, r): res["requests"].append({"name": name, **{k: v for k, v in r.items() if k != "text"}})
            def convo(tag): return [{"role": "user", "content": f"[reply-{tag}] Below is a report.\n" + body_text(80) + "\nName the unit of line 3."}]
            def follow(msgs, r, n): return msgs + [{"role": "assistant", "content": r["text"]}, {"role": "user", "content": f"And the unit of line {n}?"}]
            # sequential turns of conversations X and W (each on its slot), then X's next turn while another conversation decodes
            X = convo("x"); r = turn(X); add("x1", r); X = follow(X, r, 5); r = turn(X); add("x2", r); X = follow(X, r, 6)
            W = convo("w"); r = turn(W); add("w1", r); W = follow(W, r, 5); r = turn(W); add("w2", r); W = follow(W, r, 6)
            for round_ in range(3):
                box = {}
                def run(name, msgs, mt): box[name] = chat(msgs, mt)
                z = threading.Thread(target=run, args=(f"z{round_}", convo(f"z{round_}"), 400)); z.start(); time.sleep(0.15)
                xs = threading.Thread(target=run, args=(f"x{3 + round_}", X, 48)); xs.start(); xs.join(); z.join()
                for n in (f"z{round_}", f"x{3 + round_}"): add(n, box[n])
                X = follow(X, box[f"x{3 + round_}"], 7 + round_)
        else:
            for i in range(2):
                r = chat([{"role": "user", "content": f"[depth{i}] Below is a report.\n" + body_text(160) + "\nWrite a long, detailed analysis of this report. Do not stop early."}], 256)
                res["requests"].append({"name": f"solo{i}", **{k: v for k, v in r.items() if k != "text"}})
    else: res["error"] = "did not load"
except Exception as ex:
    res["error"] = repr(ex)[:300]
finally:
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, s)
        except ProcessLookupError: break
        try: p.wait(timeout=60); break
        except subprocess.TimeoutExpired: continue
    out.close()
txt = (OUT / "server.out").read_text(errors="replace")
logs = sorted(home.glob(".cache/basalt/*/engine.log"), key=lambda x: x.stat().st_mtime)
elog = logs[-1].read_text(errors="replace") if logs else ""
lines = (elog + "\n" + txt).splitlines()
pat = {"yield": r"up2: BASALT_QWEN4_PREFILL_YIELD|goes in parts|gives way at|YIELDED|BYIELD|session is up \(engine|prompt \d+ tokens = ",
       "reply": r"up2: BASALT_QWEN4_REPLY_REUSE|gave back \d+ tokens|session is up \(engine|prompt \d+ tokens = ",
       "depth": r"up2: BASALT_QWEN4_COST_DEPTH|session is up \(engine"}[a.scenario]
res["engine_lines"] = [l[:260] for l in dict.fromkeys(lines) if re.search(pat, l)][:30]
res["done_lines"] = [l[:200] for l in lines if re.search(r"\bdone\s+pp=", l)][:12]
res["errors"] = [l[:220] for l in lines if re.search(r"error|refus|fail|panic", l, re.I)][:8]
(OUT / "probe.json").write_text(json.dumps(res, indent=1))
print("done", a.scenario, ok, len(res["requests"]))

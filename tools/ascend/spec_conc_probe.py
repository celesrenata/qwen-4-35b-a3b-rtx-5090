#!/usr/bin/env python3
"""ASCEND-03 variant of adaptive_spec_probe.py: --nreq requests per concurrency cell, --conc list, full latency lists, committed tokens per wall ms (the GPU is the only
resource in use, so wall time with all sessions busy is GPU time). Original docstring: Adaptive-speculation cost model probe (docs/nightwatch/ADAPTIVE_SPEC.md). Runs on esnixi inside a gpuq job.

Question: when does MTP speculation pay for its drafter priming? Two boots of the same pack and engine, `--spec 0` and `--spec 4 --drafter mtp`.
Cells at concurrency 1: uncached prompt length (line counts of a fixed report text, each prompt made unique so nothing is cached) by output length
(max_tokens 64, 256, 1024; the prompt asks for a long answer). Cells at concurrency 1, 2, 4, 6: 12 closed-loop requests of one length. Per request:
client wall, prompt and completion tokens (usage), the server's own `pp=` ms and `tg=` rate. The model fitted afterwards (CPU): total = prefill + decode;
speculation adds priming per uncached token and removes decode time per output token; break-even output = priming / saving per token.
"""
import argparse, concurrent.futures as cf, json, os, pathlib, re, signal, statistics, subprocess, time, urllib.request, uuid

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True)
ap.add_argument("--prof", required=True); ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18431)
ap.add_argument("--lines", default="40,160,640,1280,2560"); ap.add_argument("--outs", default="64,256,1024"); ap.add_argument("--modes", default="spec0,spec4"); ap.add_argument("--nreq", type=int, default=24); ap.add_argument("--conc", default="1,2,4,6")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)


def body_text(n_lines):
    return "\n".join(f"Line {i}: the quarterly report for unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n_lines))


def req(n_lines, max_tokens):
    nonce = uuid.uuid4().hex
    content = (f"[{nonce}] Below is a report.\n" + body_text(n_lines) +
               "\nWrite a very long, detailed analysis of this report, section by section, with many examples. Do not stop early.")
    body = {"messages": [{"role": "user", "content": content}], "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": False}
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.monotonic(); d = json.load(urllib.request.urlopen(r, timeout=1800)); wall = time.monotonic() - t0
    u = d.get("usage", {})
    return {"n_lines": n_lines, "max_tokens": max_tokens, "wall_s": round(wall, 3), "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens")}


def boot(mode):
    d = OUT / mode; d.mkdir(exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "98304", "--greedy", "--gpu", "0",
           "--eos-ids", "248046,248044", "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", "6", "--prefill", "16384"]
    if mode == "spec0": cmd += ["--spec", "0"]
    elif mode == "spec4": cmd += ["--spec", "4", "--drafter", "mtp"]
    else:   # mtp4, mtp8, dflash4, dflash8: drafter name then depth
        name, depth = mode.rstrip("0123456789"), mode.lstrip("abcdefghijklmnopqrstuvwxyz")
        cmd += ["--spec", depth, "--drafter", {"mtp": "mtp", "dflash": "dflash2"}[name]]
    out = open(d / "server.out", "w")
    p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 600:
        try:
            if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": break
        except Exception: pass
        time.sleep(0.5)
    return p, out, d


def stop(p, out):
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, s)
        except ProcessLookupError: break
        try: p.wait(timeout=60); break
        except subprocess.TimeoutExpired: continue
    out.close()


def server_lines(d):
    t = (d / "server.out").read_text(errors="replace")
    return [{"pp_tokens": int(m.group(1)), "pp_s": float(m.group(2)), "tg": int(m.group(3)), "tg_tok_s": float(m.group(4))}
            for m in re.finditer(r"done\s+pp=(\d+)/\d+c?\s+([\d.]+)s.*?tg=(\d+)\s+([\d.]+)t/s", t)]


res = {"engine": a.engine, "pack": a.pack, "modes": {}}
for mode in a.modes.split(","):
    p, out, d = boot(mode); cells = []
    try:
        req(40, 16)   # warm-up, discarded
        for n in [int(x) for x in a.lines.split(",")]:
            for mt in [int(x) for x in a.outs.split(",")]:
                cells.append({"kind": "c1", **req(n, mt)})
        for conc in [int(x) for x in a.conc.split(",")]:
            t0 = time.monotonic()
            with cf.ThreadPoolExecutor(conc) as ex: rs = list(ex.map(lambda _: req(160, 256), range(a.nreq)))
            wall = time.monotonic() - t0
            toks = sum(r["completion_tokens"] or 0 for r in rs)
            cells.append({"kind": "conc", "conc": conc, "requests": a.nreq, "latencies_s": sorted(r["wall_s"] for r in rs), "committed_tokens_per_wall_ms": round(toks / wall / 1000, 4), "wall_s": round(wall, 2), "completion_tokens": toks, "aggregate_tok_s": round(toks / wall, 1),
                          "mean_latency_s": round(statistics.mean(r["wall_s"] for r in rs), 3), "p90_latency_s": round(sorted(r["wall_s"] for r in rs)[int(0.9 * len(rs)) - 1], 3)})
    finally:
        stop(p, out)
    res["modes"][mode] = {"cells": cells, "server_done_lines": server_lines(d)}
    (OUT / "probe.json").write_text(json.dumps(res, indent=1))
res["conc"] = {m: [c for c in res["modes"][m]["cells"] if c["kind"] == "conc"] for m in res["modes"]}
res["c1"] = {m: [c for c in res["modes"][m]["cells"] if c["kind"] == "c1"] for m in res["modes"]}
if "spec0" in res["modes"] and "spec4" in res["modes"]:
    tab = []
    for x0, x4 in zip(res["c1"]["spec0"], res["c1"]["spec4"]):
        tab.append({"n_lines": x0["n_lines"], "max_tokens": x0["max_tokens"], "prompt_tokens": x0["prompt_tokens"], "out0": x0["completion_tokens"], "out4": x4["completion_tokens"],
                    "wall0_s": x0["wall_s"], "wall4_s": x4["wall_s"], "spec4_minus_spec0_s": round(x4["wall_s"] - x0["wall_s"], 3)})
    res["paired_c1"] = tab
(OUT / "probe.json").write_text(json.dumps(res, indent=1))
for m in res["modes"]:
    for c in res["c1"][m]: print(m, c)
    for c in res["conc"][m]: print(m, c)

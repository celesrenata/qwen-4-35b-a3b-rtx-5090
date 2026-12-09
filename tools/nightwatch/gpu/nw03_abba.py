#!/usr/bin/env python3
"""NW-03 init-effect measurement (docs/nightwatch/NW03_INIT_EFFECT_PROTOCOL.md). Runs on esnixi inside a gpuq job.

Fresh `basalt serve` process per start, arms A (nw03_init=0), B (1), B40 (4), C (2), D (3) in palindromic blocks
`A B B40 C D | D C B40 B A`, `--blocks` such double-blocks per cell, unprofiled (no nsys, no --decode-timing, no nvidia-smi sampling during a start).
Cells: spec 0 and spec 4 with the MTP drafter. Per start: one warm-up request, then `--reqs` measured requests of the same long coding prompt,
greedy, `--reproducible`. Metric: the engine's own `N generated in X ms` per request, in microseconds per generated token (at spec 0 that is
microseconds per window). Validity per start: the `nw03_init=N:` log line present exactly when N > 0, 10,240 resident experts, the generated text
identical to every other start of the cell.
"""
import argparse, hashlib, json, os, pathlib, re, signal, statistics, subprocess, time, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True)
ap.add_argument("--prof", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--blocks", type=int, default=3); ap.add_argument("--reqs", type=int, default=3); ap.add_argument("--port", type=int, default=18411)
ap.add_argument("--cells", default="spec0,spec4"); ap.add_argument("--arms", default="A,B,B40,C,D"); ap.add_argument("--max-tokens", type=int, default=1200); ap.add_argument("--boot-timeout", type=int, default=600)
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
PROMPT = ("Write a complete Python module implementing a thread-safe LRU cache class with per-entry TTL, a background sweeper thread, "
          "statistics counters and a context-manager interface, followed by at least ten pytest unit tests that cover eviction order, expiry, "
          "concurrency and error handling. Output code only, no explanation.")
ARMS = {"A": 0, "B": 1, "B40": 4, "C": 2, "D": 3}
ORDER = a.arms.split(",")


def post(body, timeout=900):
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))


def one_start(cell, arm, idx):
    d = OUT / cell / f"{idx:02d}-{arm}"; d.mkdir(parents=True, exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
    spec = 0 if cell == "spec0" else 4
    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "8192", "--greedy",
           "--gpu", "0", "--eos-ids", "248046,248044", "--spec", str(spec), "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", "1",
           "--prefill", "256", "--reproducible", "--exp", f"nw03_init={ARMS[arm]}"]
    if spec > 1: cmd += ["--drafter", "mtp"]
    out = open(d / "server.out", "w")
    p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
    r = {"cell": cell, "arm": arm, "idx": idx, "cmd": cmd, "ready": False, "reqs": []}; t0 = time.time()
    try:
        while time.time() - t0 < a.boot_timeout:
            if p.poll() is not None: r["exited_early"] = p.returncode; break
            try: urllib.request.urlopen(f"http://127.0.0.1:{a.port}/health", timeout=3); r["ready"] = True; break
            except Exception: time.sleep(1)
        r["boot_s"] = round(time.time() - t0, 1)
        if r["ready"]:
            body = {"messages": [{"role": "user", "content": PROMPT}], "temperature": 0, "seed": 1, "max_tokens": a.max_tokens, "reasoning_effort": "none", "stream": False}
            for i in range(1 + a.reqs):   # request 0 is the warm-up
                try:
                    msg = post(body)["choices"][0]["message"]["content"] or ""
                    r["reqs"].append({"warmup": i == 0, "text_sha256": hashlib.sha256(msg.encode()).hexdigest(), "chars": len(msg)})
                except Exception as ex:
                    r["reqs"].append({"error": repr(ex)})
    finally:
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(p.pid, s)
            except ProcessLookupError: break
            try: p.wait(timeout=60); break
            except subprocess.TimeoutExpired: continue
        out.close()
    logs = sorted(home.glob(".cache/basalt/*/engine.log"), key=lambda x: x.stat().st_mtime)
    txt = logs[-1].read_text(errors="replace") if logs else ""
    gen = [(int(n), float(ms)) for n, ms in re.findall(r"(\d+) generated in ([\d.]+) ms", txt)]
    for q, g in zip(r["reqs"], gen):
        q["generated"], q["ms"] = g; q["us_per_token"] = 1000.0 * g[1] / max(1, g[0])
    r["init_line"] = bool(re.search(r"nw03_init=%d: \d+-byte memset" % ARMS[arm], txt)) if ARMS[arm] else None
    r["init_line_absent_when_off"] = (not re.search(r"nw03_init=\d: \d+-byte memset", txt)) if ARMS[arm] == 0 else None
    r["slots_10240"] = bool(re.search(r"expert cache 10240 slots", txt)) and bool(re.search(r"pre-filled 10240 of 10240", txt))
    r["captured_windows"] = len(re.findall(r"captured the \d+-token window", txt))
    r["us_per_token_mean"] = statistics.mean(q["us_per_token"] for q in r["reqs"] if not q.get("warmup") and "us_per_token" in q) if any(
        (not q.get("warmup")) and "us_per_token" in q for q in r["reqs"]) else None
    (d / "start.json").write_text(json.dumps(r, indent=1))
    return r


def main():
    res = {"started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "engine": a.engine, "pack": a.pack, "cells": {}}
    for cell in a.cells.split(","):
        starts, idx = [], 0
        for b in range(a.blocks):
            for order in (ORDER, ORDER[::-1]):
                for arm in order:
                    idx += 1; starts.append(one_start(cell, arm, idx))
                    res["cells"][cell] = starts; (OUT / "abba.json").write_text(json.dumps(res, indent=1))
        # analysis: paired difference against A within each palindromic block, and validity
        ok = [s for s in starts if s["ready"] and s.get("us_per_token_mean")]
        sha = {q["text_sha256"] for s in ok for q in s["reqs"] if "text_sha256" in q}
        summ = {"n_starts": len(starts), "n_valid": len(ok), "identical_text_across_all_starts": len(sha) == 1,
                "init_line_ok": all((s["init_line"] is True) for s in ok if ARMS[s["arm"]]) and all(s["init_line_absent_when_off"] for s in ok if not ARMS[s["arm"]]),
                "all_experts_resident": all(s["slots_10240"] for s in ok), "per_arm_us_per_token": {}, "paired_vs_A_us_per_token": {}}
        for arm in ORDER:
            v = [s["us_per_token_mean"] for s in ok if s["arm"] == arm]
            if v: summ["per_arm_us_per_token"][arm] = {"n": len(v), "mean": statistics.mean(v), "sd": statistics.pstdev(v) if len(v) > 1 else 0.0, "values": v}
        for arm in ORDER[1:]:
            diffs = []
            for k in range(0, len(starts), 2 * len(ORDER)):   # one palindromic double-block: the arm's two starts against the block's two A starts
                blk = [s for s in starts[k:k + 2 * len(ORDER)] if s.get("us_per_token_mean")]
                av = [s["us_per_token_mean"] for s in blk if s["arm"] == "A"]; bv = [s["us_per_token_mean"] for s in blk if s["arm"] == arm]
                if av and bv: diffs.append(statistics.mean(bv) - statistics.mean(av))
            if diffs: summ["paired_vs_A_us_per_token"][arm] = {"blocks": len(diffs), "mean_diff_us": statistics.mean(diffs), "diffs": diffs}
        res["cells"][cell + "_summary"] = summ
        (OUT / "abba.json").write_text(json.dumps(res, indent=1))
        print(cell, json.dumps({k: v for k, v in summ.items() if k != "per_arm_us_per_token"}, indent=0)[:600], flush=True)
    res["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    (OUT / "abba.json").write_text(json.dumps(res, indent=1))


main()

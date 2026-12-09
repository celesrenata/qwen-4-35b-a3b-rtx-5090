#!/usr/bin/env python3
"""Drafter comparison on matched prompts (NW-01 follow-up): R0M-KV's embedded (old) MTP, the MTP1207 splice, and DFlash 2, at depths 2, 4, 8,
plus a speculation-off baseline per pack. Runs on esnixi inside a gpuq job; INTEGRATED engine, NVFP4 KV, FP32 indexer, one session.
Prompts (greedy, 400 new tokens max): a coding task, a reasoning task, and a tool-call task (tools in the request). Each cell is a fresh server
process, one warm-up, then REPS repetitions of the three prompts. Evidence per cell: the engine's drafter lines (MTP load line or DFlash 2 draft head
line, absence of the other), per-request acceptance, committed tokens per window and decode rate from the server's own `done` lines, and the text
compared with the same pack's speculation-off text (committed tokens must not change with speculation).
"""
import argparse, hashlib, json, os, pathlib, re, signal, statistics, subprocess, sys, time, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nw01_checks as K

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--kv-pack", required=True); ap.add_argument("--mt-pack", required=True)
ap.add_argument("--prof", required=True); ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18451)
ap.add_argument("--reps", type=int, default=3); ap.add_argument("--depths", default="2,4,8")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
PROMPTS = {
    "coding": {"messages": [{"role": "user", "content": "Write a Python function merge_intervals(intervals) that merges overlapping closed intervals and returns them sorted, with a docstring and three doctest examples. Reply with code only."}]},
    "reasoning": {"messages": [{"role": "user", "content": "A farmer has 17 sheep. All but 9 run away, then he buys twice as many as remain, and then a third of the flock is sold. Work out step by step how many sheep he has now, checking each step."}]},
    "toolcall": {"messages": [{"role": "user", "content": "What is the weather in Lisbon and in Oslo right now? Use the tool for both cities."}],
                 "tools": [{"type": "function", "function": {"name": "get_weather", "description": "Current weather for a city", "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}]},
}
CONFIGS = [("oldmtp", a.kv_pack, "mtp"), ("mtp1207", a.mt_pack, "mtp"), ("dflash2", a.kv_pack, "dflash2")]


def post(body):
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=900))


def cell(name, pack, drafter, depth):
    d = OUT / f"{name}-s{depth}"; d.mkdir(exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
    cmd = [a.engine + "/bin/basalt", "serve", pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "16384", "--greedy", "--gpu", "0",
           "--eos-ids", "248046,248044", "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", "1", "--prefill", "256", "--spec", str(depth)]
    if depth > 1: cmd += ["--drafter", drafter]
    out = open(d / "server.out", "w")
    p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
    t0 = time.monotonic(); ok = False
    while time.monotonic() - t0 < 600:
        if p.poll() is not None: break
        try:
            if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": ok = True; break
        except Exception: pass
        time.sleep(0.5)
    r = {"cell": f"{name}-s{depth}", "cmd": cmd, "loaded": ok, "reqs": []}
    try:
        if ok:
            for rep in range(-1, a.reps):   # -1 = warm-up
                for kind, base in PROMPTS.items():
                    body = dict(base, temperature=0, max_tokens=400, reasoning_effort="none", stream=False)
                    try:
                        m = post(body)["choices"][0]
                        calls = [{"name": (c.get("function") or {}).get("name"), "arguments": (c.get("function") or {}).get("arguments")} for c in (m["message"].get("tool_calls") or [])]   # the random call ids are not part of the answer
                        text = (m["message"].get("content") or "") + json.dumps(calls, sort_keys=True)
                        r["reqs"].append({"rep": rep, "kind": kind, "sha": hashlib.sha256(text.encode()).hexdigest(), "chars": len(text), "text_head": text[:160]})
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
    done = [{"tg": int(m.group(1)), "tok_s": float(m.group(2)), "acc": int(m.group(3)) if m.group(3) else None, "dl": float(m.group(4)) if m.group(4) else None}
            for m in re.finditer(r"done\s+pp=\d+/\d+c?\s+[\d.]+s\s+(?:\d+t/s\s+)?tg=(\d+)\s+([\d.]+)t/s(?:\s+acc=(\d+)%\s+dl=([\d.]+))?", txt)]
    for q, dn in zip(r["reqs"], done): q.update(dn)
    r["mtp_loaded"] = bool(K.mtp_load_lines(elog + "\n" + txt)); r["dflash2_running"] = bool(K.dflash2_exec_lines(elog + "\n" + txt))
    r["experts_resident"] = bool(re.search(r"expert cache 10240 slots", elog)) and bool(re.search(r"pre-filled 10240 of 10240", elog))
    (d / "cell.json").write_text(json.dumps(r, indent=1))
    return r


res = {"engine": a.engine, "cells": []}
# speculation-off baselines (text identity and rate), one per pack
base = {}
for name, pack in (("oldmtp", a.kv_pack), ("mtp1207", a.mt_pack)):
    r = cell(name, pack, "mtp", 0); base[name] = r; res["cells"].append(r)
(OUT / "matrix.json").write_text(json.dumps(res, indent=1))
for name, pack, drafter in CONFIGS:
    for depth in [int(x) for x in a.depths.split(",")]:
        r = cell(name, pack, drafter, depth)
        ref = base["oldmtp" if name in ("oldmtp", "dflash2") else "mtp1207"]
        refsha = {(q["rep"], q["kind"]): q.get("sha") for q in ref["reqs"]}
        meas = [q for q in r["reqs"] if q["rep"] >= 0 and "tok_s" in q]
        r["summary"] = {"drafter_evidence_ok": (r["mtp_loaded"] and not r["dflash2_running"]) if drafter == "mtp" else (r["dflash2_running"] and not r["mtp_loaded"]),
                        "text_equals_spec0": all(refsha.get((q["rep"], q["kind"])) == q.get("sha") for q in r["reqs"] if q["rep"] >= 0),
                        "by_kind": {k: {"tok_s": round(statistics.mean(q["tok_s"] for q in meas if q["kind"] == k), 1),
                                        "acc_pct": round(statistics.mean(q["acc"] for q in meas if q["kind"] == k and q.get("acc") is not None), 1) if any(q.get("acc") is not None for q in meas if q["kind"] == k) else None,
                                        "tokens_per_window": round(statistics.mean(q["dl"] for q in meas if q["kind"] == k and q.get("dl") is not None), 2) if any(q.get("dl") is not None for q in meas if q["kind"] == k) else None}
                                    for k in PROMPTS if any(q["kind"] == k for q in meas)}}
        res["cells"].append(r); (OUT / "matrix.json").write_text(json.dumps(res, indent=1))
        print(r["cell"], r["summary"], flush=True)

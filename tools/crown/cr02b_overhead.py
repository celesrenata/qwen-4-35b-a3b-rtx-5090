#!/usr/bin/env python3
"""CROWN CR-02B: end-to-end cost of the NVFP4 F6 KV writer policies, prefill and speculative verification (runs on esnixi under a gpuq job).
One engine, one pack, arms are `--kv-f6` policies (NAME=none|k|v|kv, the value after the flag). One server boot per (round, mode, arm), arms alternating
inside a round and the order reversed on odd rounds; each boot answers one warm-up request (a different document: graph capture) and one measured request:
a fresh prompt of about --target-tokens (a per-boot nonce makes the prompt cache miss), greedy, max_tokens N, streamed with usage.
  prefill_s  time from sending the request to the first content chunk (the whole prompt prefill plus the first token)
  tok_s      (completion_tokens - 1) / (last chunk - first chunk), decode at that context: spec0 = plain decode, mtp3 = MTP depth 3, dflash8 = DFlash2 depth 8 (speculative verification
             appends every verified row through the writer; R0-dense-q8 has no dflash2 section, so DFlash2 runs on the NVFP4 KV pack)
Evidence is the server's own: usage.prompt_tokens >= --min-prompt, the engine log shows the process loaded and (for a policy arm) its `kv-f6: NVFP4 writer policy` line,
and an arm with policy none has no such line. Greedy output must be equal across rounds of one (mode, arm) (determinism); across arms it may differ (F6 changes what is stored).
  cr02b_overhead.py --arm f0=none --arm f3=kv --engine E --serve-py P --pack K --prof F --out DIR [--rounds 3] [--modes spec0,dflash8]
  cr02b_overhead.py selftest
Writes DIR/overhead.json (rows, per mode/arm lists and means, percent change against the first arm, harness_ok, problems); the last line is pass or fail."""
import argparse, csv, glob, hashlib, json, os, pathlib, re, shlex, signal, statistics, subprocess, sys, time, urllib.request
def body_text(n, nonce):
    return f"[cr02b {nonce}]\n" + "\n".join(f"Line {i}: the quarterly report for unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n))
def decode_rate(chunks, completion_tokens):
    c = [t for t, n in chunks if n > 0]
    if len(c) < 2 or completion_tokens < 2 or c[-1] <= c[0]:
        return None
    return (completion_tokens - 1) / (c[-1] - c[0])
def parse_ncu(path):
    """ncu --csv output (gpu__time_duration.sum per launch) -> {kernel name: {"launches": n, "mean_us": x, "total_us": y}}."""
    rows = [l for l in open(path, errors="replace").read().splitlines() if l.startswith('"')]
    if not rows: return {}
    rd = list(csv.DictReader(rows)); out = {}
    for r in rd:
        if r.get("Metric Name") != "gpu__time_duration.sum": continue
        v = float(r["Metric Value"].replace(",", "")); u = {"ns": 1e-3, "nsecond": 1e-3, "us": 1.0, "usecond": 1.0, "ms": 1e3, "msecond": 1e3, "s": 1e6, "second": 1e6}[r["Metric Unit"]]
        k = re.sub(r"\(.*", "", r["Kernel Name"]); o = out.setdefault(k, {"launches": 0, "total_us": 0.0}); o["launches"] += 1; o["total_us"] += v * u
    for o in out.values(): o["mean_us"] = round(o["total_us"] / o["launches"], 3); o["total_us"] = round(o["total_us"], 2)
    return out
def analyze(rows, arms, modes, rounds, min_prompt):
    bad, out = [], {}
    base = arms[0]
    for m in modes:
        for a in arms:
            rs = [r for r in rows if r["mode"] == m and r["arm"] == a]
            v = [r["tok_s"] for r in rs if r.get("tok_s")]; p = [r["prefill_s"] for r in rs if r.get("prefill_s")]
            if len(v) != rounds or len(p) != rounds: bad.append(f"{m}/{a}: {len(v)} decode and {len(p)} prefill measurements of {rounds}")
            out[f"{m}/{a}"] = {"tok_s": v, "mean_tok_s": round(statistics.mean(v), 2) if v else None, "prefill_s": p,
                               "mean_prefill_s": round(statistics.mean(p), 3) if p else None,
                               "prefill_tok_s": round(statistics.mean(r["prompt_tokens"] / r["prefill_s"] for r in rs if r.get("prefill_s") and r.get("prompt_tokens")), 1) if p else None}
            if len({r.get("sha") for r in rs if r.get("sha")}) > 1: bad.append(f"{m}/{a}: greedy output differs between rounds")
            for r in rs:
                if not r.get("loaded"): bad.append(f"{m}/{a}/r{r['round']}: not loaded")
                if (r.get("prompt_tokens") or 0) < min_prompt: bad.append(f"{m}/{a}/r{r['round']}: prompt_tokens {r.get('prompt_tokens')} < {min_prompt}")
                if r.get("policy_line") != (r["policy"] != "none"): bad.append(f"{m}/{a}/r{r['round']}: engine log kv-f6 line {'missing' if r['policy'] != 'none' else 'present'} for policy {r['policy']}")
        b = out.get(f"{m}/{base}")
        for a in arms[1:]:
            o = out.get(f"{m}/{a}")
            if b and o and b["mean_tok_s"] and o["mean_tok_s"]:
                o["decode_change_pct_vs_" + base] = round((o["mean_tok_s"] / b["mean_tok_s"] - 1) * 100, 2)
                o["prefill_time_change_pct_vs_" + base] = round((o["mean_prefill_s"] / b["mean_prefill_s"] - 1) * 100, 2)
    return {"summary": out, "problems": bad, "harness_ok": not bad}
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", action="append", required=True); ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True)
    ap.add_argument("--pack", required=True); ap.add_argument("--prof", required=True); ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18434)
    ap.add_argument("--rounds", type=int, default=3); ap.add_argument("--modes", default="spec0,dflash8"); ap.add_argument("--target-tokens", type=int, default=64000)
    ap.add_argument("--min-prompt", type=int, default=50000); ap.add_argument("--max-tokens", type=int, default=600)
    ap.add_argument("--ncu", help="Nsight Compute binary: profile the writer kernels (kv_append_q4*) of each boot, gpu__time_duration.sum per launch; the throughput numbers of such a run are not used")
    a = ap.parse_args()
    arms = [x.split("=", 1) for x in a.arm]; modes = a.modes.split(","); OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
    def boot(mode, tag, policy):
        d = OUT / tag; d.mkdir(exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
        cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "69632", "--greedy", "--gpu", "0",
               "--eos-ids", "248046,248044", "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", "1", "--prefill", "16384"]
        if mode == "spec0": cmd += ["--spec", "0"]
        else:
            m = re.match(r"(mtp|dflash)(\d+)$", mode); cmd += ["--spec", m.group(2), "--drafter", {"mtp": "mtp", "dflash": "dflash2"}[m.group(1)]]
        if policy != "none": cmd += ["--kv-f6", policy]
        if a.ncu: cmd = [a.ncu, "--target-processes", "all", "-k", "regex:kv_append_q4", "--graph-profiling", "node", "--metrics", "gpu__time_duration.sum", "--csv", "--log-file", str(d / "ncu.csv")] + cmd
        out = open(d / "server.out", "w")
        env = {k: v for k, v in os.environ.items() if k != "BASALT_QWEN4_KV_F6"}
        p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(env, HOME=str(home)), start_new_session=True)
        t0 = time.monotonic(); ok = False
        while time.monotonic() - t0 < 900:
            if p.poll() is not None: break
            try:
                if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": ok = True; break
            except Exception: pass
            time.sleep(0.5)
        return p, out, cmd, ok, d
    def stop(p, out):
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(p.pid, s)
            except ProcessLookupError: break
            try: p.wait(timeout=60); break
            except subprocess.TimeoutExpired: continue
        out.close()
    def ask(lines, nonce, max_tokens):
        body = {"messages": [{"role": "user", "content": body_text(lines, nonce) + "\nWrite a very long, detailed analysis of this report, section by section, with many examples. Do not stop early."}],
                "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": True, "stream_options": {"include_usage": True}}
        r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        chunks, text, usage = [], [], {}; t_req = time.monotonic()
        with urllib.request.urlopen(r, timeout=3600) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:") or line == "data: [DONE]": continue
                j = json.loads(line[5:]); t = time.monotonic()
                if j.get("usage"): usage = j["usage"]
                for c in j.get("choices") or []:
                    s = (c.get("delta") or {}).get("content") or ""
                    if s: chunks.append((t, len(s))); text.append(s)
        return t_req, chunks, "".join(text), usage
    rows, lines = [], None
    for rnd in range(1, a.rounds + 1):
        for mode in modes:
            for name, policy in (arms if rnd % 2 else arms[::-1]):
                tag = f"r{rnd}-{mode}-{name}"; p, out, cmd, ok, d = boot(mode, tag, policy)
                row = {"round": rnd, "mode": mode, "arm": name, "policy": policy, "loaded": ok, "cmd": cmd}
                try:
                    if ok:
                        if lines is None:
                            _, _, _, u = ask(400, "calib", 1); lines = int(a.target_tokens / (u["prompt_tokens"] / 400.0))
                            print(f"calibration -> {lines} lines", file=sys.stderr)
                        ask(lines, f"warm-{tag}", 64)
                        t_req, chunks, text, u = ask(lines, f"meas-{mode}", a.max_tokens)   # the same prompt for every arm and round of a mode
                        row.update(prompt_tokens=u.get("prompt_tokens"), completion_tokens=u.get("completion_tokens"), prefill_s=round(chunks[0][0] - t_req, 3) if chunks else None,
                                   tok_s=decode_rate(chunks, u.get("completion_tokens") or 0), sha=hashlib.sha256(text.encode()).hexdigest())
                        if row["tok_s"]: row["tok_s"] = round(row["tok_s"], 2)
                except Exception as ex:
                    row["error"] = f"{type(ex).__name__}: {ex}"
                finally:
                    stop(p, out)
                logs = glob.glob(str(d / "home" / ".cache" / "basalt" / "*" / "engine.log")) + [str(d / "server.out")]
                row["policy_line"] = any(re.search(r"kv-f6: NVFP4 writer policy", open(f, errors="replace").read()) for f in logs if os.path.exists(f))
                if a.ncu and (d / "ncu.csv").exists(): row["ncu"] = parse_ncu(d / "ncu.csv")
                print(json.dumps({k: v for k, v in row.items() if k != "cmd"}), file=sys.stderr); rows.append(row)
    res = analyze(rows, [n for n, _ in arms], modes, a.rounds, a.min_prompt)
    res.update(rows=rows, arms=dict(arms), lines=lines, engine=a.engine)
    (OUT / "overhead.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res["summary"], indent=1)); print("pass" if res["harness_ok"] else "fail")
def selftest():
    rows = [{"round": r, "mode": "spec0", "arm": n, "policy": pol, "loaded": True, "prompt_tokens": 60000, "prefill_s": 10.0 * (1.01 if n == "f3" else 1), "tok_s": 300.0 * (0.99 if n == "f3" else 1),
             "sha": "x" + n, "policy_line": pol != "none"} for r in (1, 2, 3) for n, pol in (("f0", "none"), ("f3", "kv"))]
    ok = analyze(rows, ["f0", "f3"], ["spec0"], 3, 50000)
    assert ok["harness_ok"], ok["problems"]
    s = ok["summary"]["spec0/f3"]
    assert abs(s["decode_change_pct_vs_f0"] + 1.0) < 0.01 and abs(s["prefill_time_change_pct_vs_f0"] - 1.0) < 0.01, s
    rows[0]["sha"] = "y"; rows[1]["policy_line"] = False; rows[2]["prompt_tokens"] = 100
    bad = analyze(rows, ["f0", "f3"], ["spec0"], 3, 50000)
    assert not bad["harness_ok"] and len(bad["problems"]) >= 3, bad
    print("selftest ok")
if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["selftest"] else main()

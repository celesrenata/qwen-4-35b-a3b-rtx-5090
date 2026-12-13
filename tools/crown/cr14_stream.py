#!/usr/bin/env python3
"""CROWN CR-14 single-stream, aggregate, prefill and TTFT benchmark of one server configuration (stdlib only; run with the serve python).
  cr14_stream.py --engine DIR --pack P --serve-py DIR --out DIR --label L --spec N [--drafter dflash2] [--extra "flags"] [--port N]
Boots the server, then runs, all greedy and streamed:
  single      5 prompt kinds x 3 repeats, one request at a time (max_tokens 384)
  aggregate   concurrency 2, 4, 6 with 12 mixed requests each (max_tokens 256); accepted output tok/s = completion tokens / wall
  prefill     unique-text prompts of about 8k, 32k and 100k tokens, max_tokens 8, 2 repeats (the second is cold again: a nonce first line)
Evidence is the engine's own lines: every request must have an engine `prompt N tokens = ... generated` line in the server log (matched by order and by
prompt length) and the client's completion_tokens must agree with the engine's generated count (+-2). The verdict fails if a request failed, a line is
missing, a speculative run shows no accepted draft (acceptance 0), or the server's `[server] ... spec=` line does not carry the requested depth.
Resources: nvidia-smi 1 Hz (memory.used, power, utilization) and `nvidia-smi dmon -s t` (PCIe rx/tx MB/s) over the whole run; the server's own
`kv` / `elastic slots=` line (capacity) and the per-request done lines (hit=, pcie= when printed)."""
import argparse, concurrent.futures as cf, hashlib, json, os, pathlib, re, shlex, signal, statistics, subprocess, sys, threading, time, urllib.error, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--serve-py", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--label", required=True); ap.add_argument("--spec", type=int, default=8)
ap.add_argument("--drafter", default="dflash2"); ap.add_argument("--extra", default=""); ap.add_argument("--port", type=int, default=18611)
ap.add_argument("--max-context", type=int, default=149504); ap.add_argument("--max-running", type=int, default=6)
ap.add_argument("--expect-engine-sha", default=""); ap.add_argument("--kv", default="nvfp4")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"
DONE = re.compile(r"basalt serve: prompt (\d+) tokens = (\d+) reused \+ (\d+)(?: of (\d+))? read in ([\d.]+) ms \(([\d.]+) tok/s\), (\d+) generated in ([\d.]+) ms \(([\d.]+) tok/s\)(?:, drafts accepted (\d+) of (\d+))?")
CRASH = re.compile(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access|CUDA error|terminate called")

KINDS = {
    "prose": "Write a detailed explanation of how a log-structured merge tree handles writes, compaction and reads. Use plain paragraphs.",
    "code": "Write a complete Python module implementing an LRU cache with a doubly linked list and a dict, with type hints and docstrings, then three unit tests.",
    "json": "Produce a JSON array of 12 objects describing fictional servers, each with fields id, hostname, cpu_cores, ram_gib, tags (array of 3 strings), and online (bool). Output only the JSON.",
    "reason": "A train leaves at 09:10 and travels 214 km at 86 km/h with two stops of 7 and 11 minutes. When does it arrive? Work step by step and state the final time.",
    "tool": "You are given the function read_file(path). List, as numbered steps, how you would find where the configuration parser handles a missing key in a project with 300 source files, then write the exact calls you would make.",
}

def post(path, body, timeout=3600):
    r = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return urllib.request.urlopen(r, timeout=timeout)

def chat(text, max_tokens):
    body = {"model": "x", "messages": [{"role": "user", "content": text}], "max_tokens": max_tokens, "temperature": 0, "stream": True,
            "stream_options": {"include_usage": True}, "reasoning_effort": "none"}
    t0 = time.time(); ttft = None; out = []; usage = {}; fin = None
    try:
        with post("/v1/chat/completions", body) as resp:
            for raw in resp:
                line = raw.decode(errors="replace").strip()
                if not line.startswith("data:"): continue
                d = line[5:].strip()
                if d == "[DONE]": break
                ev = json.loads(d)
                if ev.get("usage"): usage = ev["usage"]
                for ch in ev.get("choices") or []:
                    c = (ch.get("delta") or {}).get("content")
                    if c:
                        if ttft is None: ttft = time.time() - t0
                        out.append(c)
                    if ch.get("finish_reason"): fin = ch["finish_reason"]
    except Exception as e:
        return {"error": repr(e)[:200], "wall_s": round(time.time() - t0, 3)}
    t = "".join(out)
    return {"sha": hashlib.sha256(t.encode()).hexdigest()[:16], "chars": len(t), "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
            "finish": fin, "ttft_s": round(ttft, 4) if ttft is not None else None, "wall_s": round(time.time() - t0, 4)}

def filler(n_tokens, nonce):
    """unique text of about n_tokens tokens (about 2 characters per token for this text); the first line is a nonce so a repeat is a cold read"""
    import random
    r = random.Random(int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16))
    words = ["alpha", "beta", "gamma", "delta", "kernel", "buffer", "socket", "stream", "token", "index", "shard", "queue", "cache", "frame", "node", "route"]
    lines = [f"Session {nonce}."]
    total = 0
    i = 0
    while total < n_tokens * 2:
        s = f"Record {i}: " + " ".join(r.choice(words) + str(r.randrange(10000)) for _ in range(8)) + "."
        lines.append(s); total += len(s) + 1; i += 1
    return "\n".join(lines)

class Sampler:
    def __init__(self, out):
        self.rows = []; self.stop = False; self.dm = None; self.out = out
        self.th = threading.Thread(target=self.run, daemon=True); self.th.start()
        self.dm = subprocess.Popen(["nvidia-smi", "dmon", "-s", "t", "-d", "1"], stdout=open(out / "dmon.txt", "w"), stderr=subprocess.DEVNULL)
    def run(self):
        while not self.stop:
            try:
                o = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,power.draw,utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout.strip().split(",")
                self.rows.append([time.time()] + [float(x) for x in o])
            except Exception: pass
            time.sleep(1.0)
    def end(self):
        self.stop = True; self.th.join(timeout=5)
        if self.dm: self.dm.terminate()
        rx, tx = [], []
        for l in (self.out / "dmon.txt").read_text().splitlines():
            p = l.split()
            if len(p) >= 3 and p[0].isdigit() and p[1].replace(".", "").isdigit(): rx.append(float(p[1])); tx.append(float(p[2]))
        m = [r[1] for r in self.rows]
        return {"samples": len(self.rows), "vram_peak_mib": max(m or [0]), "vram_mean_mib": round(statistics.mean(m), 1) if m else None,
                "power_mean_w": round(statistics.mean([r[2] for r in self.rows]), 1) if self.rows else None, "util_mean_pct": round(statistics.mean([r[3] for r in self.rows]), 1) if self.rows else None,
                "pcie_rx_mb_s_mean": round(statistics.mean(rx), 1) if rx else None, "pcie_rx_mb_s_max": max(rx or [0]), "pcie_tx_mb_s_mean": round(statistics.mean(tx), 1) if tx else None, "pcie_tx_mb_s_max": max(tx or [0])}

def pct(v, q):
    v = sorted(v)
    return round(v[min(len(v) - 1, int(q * (len(v) - 1) + 0.5))], 4) if v else None

def main():
    home = OUT / "home"; home.mkdir(exist_ok=True)
    sha = hashlib.sha256(open(a.engine + "/bin/basalt", "rb").read()).hexdigest()
    if a.expect_engine_sha and sha != a.expect_engine_sha:
        print("engine hash differs", sha); return 2
    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(a.max_context), "--max-running", str(a.max_running),
           "--spec", str(a.spec), "--kv", a.kv, "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024"]
    if a.spec: cmd += ["--drafter", a.drafter]
    cmd += shlex.split(a.extra)
    (OUT / "cmd.txt").write_text(" ".join(shlex.quote(x) for x in cmd) + "\n")
    env = dict(os.environ, HOME=str(home))
    fh = open(OUT / "server.out", "w")
    smp = Sampler(OUT)
    t0 = time.monotonic()
    p = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    up = False
    while time.monotonic() - t0 < 1800:
        if p.poll() is not None: break
        try:
            if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": up = True; break
        except Exception: pass
        time.sleep(0.5)
    boot_s = round(time.monotonic() - t0, 1)
    res = {"label": a.label, "engine": a.engine, "engine_sha256": sha, "cmd": cmd, "boot_s": boot_s, "up": up}
    def log(): return (OUT / "server.out").read_text(errors="replace") + "".join(q.read_text(errors="replace") for q in sorted(home.glob(".cache/basalt/*/engine.log")))
    def nlines(): return len(DONE.findall(log()))
    def since(n0): return "\n".join(m.group(0) for m in list(DONE.finditer(log()))[n0:])
    steps = {"single": [], "aggregate": {}, "prefill": []}
    try:
        if not up: raise RuntimeError("server did not load")
        chat("Say hello.", 8)   # warm-up, excluded
        time.sleep(1.5)
        # single stream
        for rep in range(3):
            for k, txt in KINDS.items():
                m = nlines(); r = chat(txt, 384); time.sleep(1.2); r["kind"] = k; r["rep"] = rep; r["_log"] = since(m); steps["single"].append(r)
        # aggregate
        for conc in (2, 4, 6):
            jobs = [(k, KINDS[k]) for k in list(KINDS) * 3][:12]
            m = nlines(); t1 = time.time()
            with cf.ThreadPoolExecutor(conc) as ex: rs = list(ex.map(lambda kt: chat(kt[1], 256), jobs))
            wall = time.time() - t1; time.sleep(1.5)
            steps["aggregate"][conc] = {"results": rs, "wall_s": wall, "_log": since(m)}
        # prefill
        for n in (8000, 32000, 100000):
            for rep in range(2):
                if n > a.max_context - 4096: continue
                m = nlines(); r = chat(filler(n, f"{n}-{rep}-{time.time()}") + "\n\nHow many Records are listed above? Answer with a number only.", 8)
                time.sleep(1.5); r["target_tokens"] = n; r["rep"] = rep; r["_log"] = since(m); steps["prefill"].append(r)
    except Exception as e:
        res["error"] = repr(e)[:300]
    finally:
        res["resources"] = smp.end()
        for s, w in ((signal.SIGINT, 120), (signal.SIGTERM, 60), (signal.SIGKILL, 30)):
            try: os.killpg(p.pid, s)
            except ProcessLookupError: break
            try: p.wait(timeout=w); break
            except subprocess.TimeoutExpired: continue
        fh.close()
    lg = log()
    res["crash"] = bool(CRASH.search(lg))
    server_line = next((l for l in lg.splitlines() if "drafter=" in l or ("ctx=" in l and "kv=" in l)), "")
    res["server_line"] = server_line
    res["kv_line"] = next((l for l in lg.splitlines() if "[server] kv" in l), "")
    res["spec_line_ok"] = (f"spec={a.spec}" in server_line) and (not a.spec or f"drafter={a.drafter}" in server_line)
    checks = {}
    def eng(txt): return [dict(prompt=int(m[0]), reused=int(m[1]), read=int(m[2]), prefill_ms=float(m[4]), prefill_tok_s=float(m[5]), generated=int(m[6]), decode_ms=float(m[7]),
                               decode_tok_s=float(m[8]), acc=int(m[9]) if m[9] else None, drafted=int(m[10]) if m[10] else None) for m in DONE.findall(txt)]
    def pair(rs, txt):
        es = eng(txt); used = set(); n_ok = 0; mism = 0; out = []
        for r in rs:
            if r.get("error"): out.append(None); continue
            e = None
            for i, x in enumerate(es):
                if i not in used and x["prompt"] == r["prompt_tokens"]: used.add(i); e = x; break
            if e is None:
                for i, x in enumerate(es):
                    if i not in used: used.add(i); e = x; break
            out.append(e)
            if e is not None:
                n_ok += 1
                if abs(e["generated"] - (r["completion_tokens"] or 0)) > 2: mism += 1
        return out, n_ok, mism
    single = []
    for r in steps["single"]:
        e, n_ok, mism = pair([r], r.pop("_log")); r["engine"] = e[0]; single.append(r)
    ok_single = [r for r in single if r.get("engine")]
    res["single"] = {"requests": len(single), "with_engine_line": len(ok_single), "mismatch_gen": sum(1 for r in ok_single if abs(r["engine"]["generated"] - (r["completion_tokens"] or 0)) > 2),
                     "decode_tok_s_mean": round(statistics.mean([r["engine"]["decode_tok_s"] for r in ok_single]), 1) if ok_single else None,
                     "decode_tok_s_min": min([r["engine"]["decode_tok_s"] for r in ok_single] or [0]),
                     "by_kind": {k: round(statistics.mean([r["engine"]["decode_tok_s"] for r in ok_single if r["kind"] == k]), 1) for k in KINDS if any(r["kind"] == k for r in ok_single)},
                     "ttft_s_p50": pct([r["ttft_s"] for r in single if r.get("ttft_s") is not None], .5), "ttft_s_p95": pct([r["ttft_s"] for r in single if r.get("ttft_s") is not None], .95),
                     "drafts_accepted": sum(r["engine"]["acc"] or 0 for r in ok_single), "drafts_proposed": sum(r["engine"]["drafted"] or 0 for r in ok_single),
                     "out_sha": {f"{r['kind']}{r['rep']}": r["sha"] for r in single if r.get("sha")}, "errors": [r["error"] for r in single if r.get("error")]}
    agg = {}
    for conc, d in steps["aggregate"].items():
        rs = d["results"]; e, n_ok, mism = pair(rs, d["_log"])
        toks = sum(r.get("completion_tokens") or 0 for r in rs if not r.get("error"))
        gen = sum(x["generated"] for x in e if x)
        agg[conc] = {"requests": len(rs), "with_engine_line": n_ok, "mismatch_gen": mism, "totals_agree": abs(toks - sum(x["generated"] for x in e if x)) <= 2 * len(rs), "completion_tokens": toks, "engine_generated": gen, "wall_s": round(d["wall_s"], 2),
                     "accepted_output_tok_s": round(toks / d["wall_s"], 1), "ttft_s_p50": pct([r["ttft_s"] for r in rs if r.get("ttft_s") is not None], .5),
                     "ttft_s_p95": pct([r["ttft_s"] for r in rs if r.get("ttft_s") is not None], .95), "errors": [r["error"] for r in rs if r.get("error")],
                     "drafts_accepted": sum(x["acc"] or 0 for x in e if x), "drafts_proposed": sum(x["drafted"] or 0 for x in e if x)}
    res["aggregate"] = agg
    pf = []
    for r in steps["prefill"]:
        e, _, _ = pair([r], r.pop("_log"))
        pf.append({"target": r["target_tokens"], "rep": r["rep"], "error": r.get("error"), "prompt_tokens": r.get("prompt_tokens"), "ttft_s": r.get("ttft_s"),
                   "engine_read": e[0]["read"] if e[0] else None, "engine_reused": e[0]["reused"] if e[0] else None, "engine_prefill_tok_s": e[0]["prefill_tok_s"] if e[0] else None})
    res["prefill"] = pf
    k = {"booted": up, "no_crash": not res["crash"], "server_line_has_spec": res["spec_line_ok"],
         "single_all_answered": res["single"]["requests"] == 15 and not res["single"]["errors"] and res["single"]["with_engine_line"] == 15,
         "single_counts_agree": res["single"]["mismatch_gen"] == 0,
         "aggregate_all_answered": all(not v["errors"] and v["with_engine_line"] == v["requests"] and v["totals_agree"] for v in agg.values()) and len(agg) == 3,
         "prefill_lines_present": bool(pf) and all(x["engine_read"] is not None and not x["error"] for x in pf), "no_run_error": "error" not in res}
    if a.spec:
        k["speculation_accepted_drafts"] = res["single"]["drafts_accepted"] > 0 and res["single"]["drafts_proposed"] >= res["single"]["drafts_accepted"]
    else:
        k["native_no_drafts"] = res["single"]["drafts_proposed"] == 0
    res["checks"] = k; res["verdict"] = "pass" if all(k.values()) else "fail"
    (OUT / "result.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({"label": a.label, "verdict": res["verdict"], "failed": [x for x, v in k.items() if not v], "single_tok_s": res["single"]["decode_tok_s_mean"],
                      "aggregate": {c: v["accepted_output_tok_s"] for c, v in agg.items()}}))
    return 0

if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Cancellation under concurrent elastic inference (CROWN up3, #2436 prefill-cancel stream sync).
One engine, BASIN tiered KV (--kv-resident, --kv-ram-pool-mib); `--exp beside_loan=1` makes every read beside decoding slots lend expert-cache
slots (by default a read with room keeps buffers of its own and lends nothing, so the loan path #2436 guards would not run). Survivor streams decode (greedy) while long
prompts are sent and abandoned mid-prefill (the client closes the socket before the first token); repeated for --rounds.
Evidence (graded from the engine's own log and the responses, nothing from file names):
  cancelled_mid_read  engine lines "prompt N tokens = R reused + X of Y read" with X <= MID_FRAC * Y (a read the engine stopped well before its end)
  loans               the loan path ran: the server line says exp=beside_loan=1, the engine says "the prompt path borrows N ... cache slots" (N > 0),
                      and no read says it "lends no cache slot" (with beside_loan the engine lends without its "a read lends cache slots" line,
                      which sits in the branch beside_loan skips)
  cancelled_summaries engine lines ending " (cancelled)"
  crash               CUDA error / SIGSEGV / SIGABRT / illegal memory access / terminate called in the server log, or the server exited
  survivors           every survivor reply during the storm equals the same prompt run alone before the storm and after it, and passes identity_guard
  after               a request after the last round completes (the engine still serves)
verdict(): pass needs cancelled_mid_read >= 1, loan lines >= 1, no crash, all survivors identical and complete, the post-storm request complete.
usage: cancel_probe.py --engine E --serve-py P --pack PACK --prof PROF --out DIR [--rounds 6] [--survivors 2] [--long-tokens 24000] [--mode native|dflash]"""
import argparse, concurrent.futures as cf, hashlib, json, os, pathlib, random, re, shlex, signal, socket, subprocess, sys, time, urllib.error, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import identity_guard as guard
CRASH = re.compile(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access|CUDA error|terminate called")
MID_READ = re.compile(r"prompt (\d+) tokens = (\d+) reused \+ (\d+) of (\d+) read")
CANCELLED = re.compile(r"\(cancelled\)")
LOAN = re.compile(r"the prompt path borrows ([1-9]\d*) \S+ cache slots")
NO_LOAN = re.compile(r"lends no cache slot")
def loan_evidence(log):
    """0 unless the engine's own lines show the loan path forced on and never bypassed; else the number of borrow lines"""
    if "exp=beside_loan=1" not in log or NO_LOAN.search(log): return 0
    return len(LOAN.findall(log))
MID_FRAC = 0.8
def mid_reads(log):
    """the engine's cancelled-read lines that stopped at most MID_FRAC of the way through the fresh tokens"""
    return [m.group(0) for m in MID_READ.finditer(log) if int(m.group(3)) <= MID_FRAC * int(m.group(4))]
EOS = "248046,248044"
def code(n, tag, seed):
    r = random.Random(seed); L = [f"# module {tag}: generated source, do not edit"]
    for i in range(n):
        L.append(f"def fn_{tag}_{i}(x, y={r.randrange(100)}):\n    z = (x * {r.randrange(1, 97)} + y) % {r.randrange(1, 10**6) | 1}\n    return z ^ {r.randrange(10**6, 10**7)}  # {r.choice(['alpha','beta','gamma','delta'])}")
    return "\n".join(L)
def msg(content): return [{"role": "user", "content": content}]
def grade(rec):
    """pure grader over a probe record (tested without an engine): the verdict and the reasons it is not pass"""
    bad = []
    ev = rec.get("evidence", {})
    if not rec.get("up"): bad.append("server did not come up")
    if ev.get("cancelled_mid_read", 0) < 1: bad.append("no mid-prefill cancelled read line in the engine log")
    if ev.get("loan_lines", 0) < 1: bad.append("no expert-cache loan line in the engine log")
    if ev.get("crash"): bad.append(f"crash lines: {ev['crash'][:2]}")
    if rec.get("server_alive_at_end") is False: bad.append("server exited before the end")
    if not rec.get("survivors"): bad.append("no survivor records")
    for s in rec.get("survivors", []):
        w = guard.why(s)
        if w: bad.append(f"survivor {s.get('name')} incomplete: {w}")
        elif not s.get("sha") or s["sha"] != s.get("solo_before") or s["sha"] != s.get("solo_after"): bad.append(f"survivor {s.get('name')} differs from its solo run")
    w = guard.why(rec.get("after") or {})
    if w: bad.append(f"post-storm request incomplete: {w}")
    return ("fail" if bad else "pass"), bad
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--prof", default="")
    ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18533); ap.add_argument("--mode", choices=["native", "dflash"], default="native")
    ap.add_argument("--rounds", type=int, default=6); ap.add_argument("--survivors", type=int, default=2); ap.add_argument("--longs", type=int, default=2)
    ap.add_argument("--long-tokens", type=int, default=100000); ap.add_argument("--survivor-tokens", type=int, default=500)
    ap.add_argument("--prefill", type=int, default=16384); ap.add_argument("--kv", default="nvfp4"); ap.add_argument("--resident", type=int, default=20480); ap.add_argument("--pool-mib", type=int, default=16384)
    a = ap.parse_args()
    OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True); (OUT / "home").mkdir(exist_ok=True)
    U = f"http://127.0.0.1:{a.port}"
    def post(path, body, timeout=3600):
        return urllib.request.urlopen(urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=timeout)
    def chat(messages, max_tokens):
        body = {"messages": messages, "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": False}
        t0 = time.time()
        try: d = json.load(post("/v1/chat/completions", body))
        except urllib.error.HTTPError as e: return {"error": True, "status": e.code, "body": e.read().decode(errors="replace")[:300]}
        except Exception as e: return {"error": f"{type(e).__name__}: {e}"}
        c = d["choices"][0]; t = c["message"].get("content") or ""; u = d.get("usage", {})
        return {"text": t, "sha": hashlib.sha256(t.encode()).hexdigest(), "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
                "finish_reason": c.get("finish_reason"), "wall_s": round(time.time() - t0, 2)}
    def count(content): return json.load(post("/v1/messages/count_tokens", {"model": "x", "max_tokens": 1, "messages": msg(content)}))["input_tokens"]
    def abandon(messages, delay):
        """send a streaming request and close the socket after `delay` s (before the long prompt's first token)"""
        sk = socket.create_connection(("127.0.0.1", a.port))
        body = json.dumps({"messages": messages, "temperature": 0, "max_tokens": 64, "reasoning_effort": "none", "stream": True}).encode()
        sk.sendall(b"POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
        sk.settimeout(0.2); got = b""; t0 = time.time()
        while time.time() - t0 < delay:
            try:
                ch = sk.recv(4096)
                if not ch: break
                got += ch
            except socket.timeout: pass
        events = got.count(b"data:"); sk.close(); return {"delay": delay, "events_before_close": events}
    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "131072",
           "--max-running", str(a.survivors + a.longs), "--kv", a.kv, "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--prompt-cache", "2",
           "--conversation-cache-mib", "1024", "--eos-ids", EOS, "--prefill", str(a.prefill), "--kv-resident", str(a.resident), "--kv-ram-pool-mib", str(a.pool_mib), "--exp", "beside_loan=1"]
    cmd += ["--spec", "8", "--drafter", "dflash2"] if a.mode == "dflash" else ["--spec", "0"]
    if a.prof: cmd += ["--expert-profile", a.prof]
    env = dict(os.environ, HOME=str(OUT / "home"), BASALT_QWEN4_BASIN_STATS="1", BASALT_QWEN4_BASIN_FORCE_TIER="1")
    (OUT / "cmd.txt").write_text(" ".join(shlex.quote(x) for x in cmd) + "\n")
    f = open(OUT / "server.out", "w"); p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    rec = {"engine": a.engine, "cmd": cmd, "up": False, "rounds": [], "survivors": []}
    t0 = time.monotonic()
    while time.monotonic() - t0 < 2400 and p.poll() is None:
        try:
            if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": rec["up"] = True; break
        except Exception: pass
        time.sleep(0.5)
    def stop():
        for s, w in ((signal.SIGINT, 180), (signal.SIGTERM, 60), (signal.SIGKILL, 60)):
            try: os.killpg(p.pid, s)
            except ProcessLookupError: break
            try: p.wait(timeout=w); break
            except subprocess.TimeoutExpired: continue
        f.close()
    def log(): return (OUT / "server.out").read_text(errors="replace") + "".join(q.read_text(errors="replace") for q in sorted((OUT / "home").glob(".cache/basalt/*/engine.log")))
    try:
        if rec["up"]:
            surv = [(f"s{i}", msg(code(120, f"sv{i}", 300 + i) + f"\n\nQuestion: quote the definition of fn_sv{i}_7 and explain what it computes for x=3.")) for i in range(a.survivors)]
            c0 = count(code(400, "cal", 1)); tpf = (c0 - 30) / 400; nlong = int(a.long_tokens / tpf)
            solo_before = {n: chat(m, a.survivor_tokens) for n, m in surv}
            for rnd in range(a.rounds):
                rr = {"round": rnd, "abandoned": []}
                with cf.ThreadPoolExecutor(a.survivors + a.longs) as ex:
                    sf = {n: ex.submit(chat, m, a.survivor_tokens) for n, m in surv}
                    time.sleep(1.0)
                    r = random.Random(rnd)
                    lf = [ex.submit(abandon, msg(code(nlong, f"lg{rnd}_{j}", 1000 + 10 * rnd + j) + "\n\nSummarize."), 0.25 + 0.75 * r.random()) for j in range(a.longs)]
                    rr["abandoned"] = [x.result() for x in lf]
                    rr["survivors"] = {n: x.result() for n, x in sf.items()}
                rec["rounds"].append(rr)
                time.sleep(1.0)
            solo_after = {n: chat(m, a.survivor_tokens) for n, m in surv}
            for rr in rec["rounds"]:
                for n, s in rr["survivors"].items():
                    rec["survivors"].append(dict(s, name=f"{n}.r{rr['round']}", solo_before=solo_before[n].get("sha"), solo_after=solo_after[n].get("sha")))
            for n in solo_before:   # the solo runs themselves must be complete too
                rec["survivors"].append(dict(solo_after[n], name=f"{n}.solo_after", solo_before=solo_before[n].get("sha"), solo_after=solo_after[n].get("sha")))
            rec["after"] = chat(msg("Say hello in one short sentence."), 24)
        rec["server_alive_at_end"] = p.poll() is None
    finally:
        stop()
    lg = log()
    rec["evidence"] = {"cancelled_mid_read": len(mid_reads(lg)), "mid_read_lines": mid_reads(lg)[:12], "cancelled_reads_any": [m.group(0) for m in MID_READ.finditer(lg)][:12], "cancelled_summaries": len(CANCELLED.findall(lg)),
                       "crash": [l[:200] for l in lg.splitlines() if CRASH.search(l)][:10], "loan_lines": loan_evidence(lg), "no_loan_lines": len(NO_LOAN.findall(lg)), "loan_examples": [l[:200] for l in lg.splitlines() if LOAN.search(l)][:4], "server_rc": p.returncode}
    rec["verdict"], rec["why"] = grade(rec)
    (OUT / "probe.json").write_text(json.dumps(rec, indent=1))
    print("VERDICT", rec["verdict"]); [print("grader:", x) for x in rec["why"]]
    print(json.dumps(rec["evidence"]))
    return 0
def regrade(d):
    """re-grade a stored probe dir from its own probe.json and the engine logs it holds (the grader changed, the run did not)"""
    d = pathlib.Path(d); rec = json.loads((d / "probe.json").read_text())
    lg = (d / "server.out").read_text(errors="replace") + "".join(q.read_text(errors="replace") for q in sorted((d / "home").glob(".cache/basalt/*/engine.log")))
    rec["evidence"].update(loan_lines=loan_evidence(lg), no_loan_lines=len(NO_LOAN.findall(lg)), cancelled_mid_read=len(mid_reads(lg)),
                           crash=[l[:200] for l in lg.splitlines() if CRASH.search(l)][:10])
    rec["verdict"], rec["why"] = grade(rec); rec["regraded"] = True
    (d / "probe.regraded.json").write_text(json.dumps(rec, indent=1))
    print("VERDICT", rec["verdict"]); [print("grader:", x) for x in rec["why"]]
    return 0
if __name__ == "__main__": sys.exit(regrade(sys.argv[2]) if len(sys.argv) == 3 and sys.argv[1] == "--regrade" else main())

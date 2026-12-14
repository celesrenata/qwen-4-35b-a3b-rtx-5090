#!/usr/bin/env python3
"""FOXFIRE release benchmark of one serving configuration (stdlib only; run with the serve python). Derived from tools/crown cr14_stream.py (same request kinds,
same engine-line evidence) and extended to the release levels. Greedy, streamed.

  rel_bench.py --engine DIR --expect-engine-sha SHA --pack P --serve-py DIR --out DIR --label L --server-args "flags after the port" [--phases D,P] [--levels 1,2,4,6,8,12,16]

Phases
  D  decode: for each concurrency level C, max(12, 3*C) mixed requests (5 kinds, max_tokens 256, reasoning none), C at a time. Accepted output tokens
     per second = completion tokens of successful requests / wall (draft proposals are not counted). Reports aggregate and per-session throughput
     (completion tokens / (wall - ttft) per request and the engine's own decode tok/s), TTFT p50/p95, time per output token, and from the engine's
     `drafts accepted X of Y` lines the acceptance rate and (from the `dl=` field of the server's done lines) accepted tokens per verification window.
  P  prefill: prompts of about 8K, 32K, 64K, 100K, 128K and 250K tokens (unique nonce first line, token count calibrated with the server's own
     /v1/messages/count_tokens), each sent cold, then identically again (warm prefix). max_tokens 256, so each request also gives a long-context decode
     rate. Expert-cache loans are counted from the engine log inside the request window; VRAM, host MemAvailable and power from the 1 Hz telemetry.csv
     that the job writes beside OUT.
Evidence is the engine's own `prompt N tokens = R reused + P read in ... generated ...` lines; the client's completion_tokens must agree (+-2).
Writes OUT/result.json. The telemetry window of every step (epoch seconds) is stored so energy can be integrated afterwards."""
import argparse, concurrent.futures as cf, csv, hashlib, json, os, pathlib, random, re, shlex, signal, statistics, subprocess, sys, time, urllib.error, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--serve-py", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--label", required=True); ap.add_argument("--server-args", required=True)
ap.add_argument("--expect-engine-sha", default=""); ap.add_argument("--port", type=int, default=18621)
ap.add_argument("--phases", default="D,P"); ap.add_argument("--levels", default="1,2,4,6,8,12,16")
ap.add_argument("--prefill-targets", default="8000,32000,64000,100000,128000,250000"); ap.add_argument("--tel", default="")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"
DONE = re.compile(r"basalt serve: prompt (\d+) tokens = (\d+) reused \+ (\d+)(?: of (\d+))? read in ([\d.]+) ms \(([\d.]+) tok/s\), (\d+) generated in ([\d.]+) ms \(([\d.]+) tok/s\)(?:, drafts accepted (\d+) of (\d+))?")
SDONE = re.compile(r"\[server\] s\d+ done .*?tg=(\d+) .*?(?:acc=(\d+)% dl=([\d.]+))?")
CRASH = re.compile(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access|CUDA error|terminate called")
KINDS = {
    "prose": "Write a detailed explanation of how a log-structured merge tree handles writes, compaction and reads. Use plain paragraphs.",
    "code": "Write a complete Python module implementing an LRU cache with a doubly linked list and a dict, with type hints and docstrings, then three unit tests.",
    "json": "Produce a JSON array of 12 objects describing fictional servers, each with fields id, hostname, cpu_cores, ram_gib, tags (array of 3 strings), and online (bool). Output only the JSON.",
    "reason": "A train leaves at 09:10 and travels 214 km at 86 km/h with two stops of 7 and 11 minutes. When does it arrive? Work step by step and state the final time.",
    "tool": "You are given the function read_file(path). List, as numbered steps, how you would find where the configuration parser handles a missing key in a project with 300 source files, then write the exact calls you would make.",
}


def post(path, body, timeout=7200):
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
                if not line.startswith("data:"):
                    continue
                d = line[5:].strip()
                if d == "[DONE]":
                    break
                ev = json.loads(d)
                if ev.get("usage"):
                    usage = ev["usage"]
                for ch in ev.get("choices") or []:
                    c = (ch.get("delta") or {}).get("content")
                    if c:
                        if ttft is None:
                            ttft = time.time() - t0
                        out.append(c)
                    if ch.get("finish_reason"):
                        fin = ch["finish_reason"]
    except Exception as e:  # noqa: BLE001
        return {"error": repr(e)[:200], "t0": t0, "t1": time.time()}
    t = "".join(out)
    return {"sha": hashlib.sha256(t.encode()).hexdigest()[:16], "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
            "finish": fin, "ttft_s": round(ttft, 4) if ttft is not None else None, "t0": t0, "t1": time.time(), "wall_s": round(time.time() - t0, 4)}


def count(text):
    r = post("/v1/messages/count_tokens", {"model": "x", "max_tokens": 1, "messages": [{"role": "user", "content": text}]})
    return json.load(r)["input_tokens"]


WORDS = ["alpha", "beta", "gamma", "delta", "kernel", "buffer", "socket", "stream", "token", "index", "shard", "queue", "cache", "frame", "node", "route"]


def filler(n_records, nonce):
    r = random.Random(int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16))
    lines = [f"Session {nonce}."]
    for i in range(n_records):
        lines.append(f"Record {i}: " + " ".join(r.choice(WORDS) + str(r.randrange(10000)) for _ in range(8)) + ".")
    return "\n".join(lines)


ASK = "\n\nRepeat the first 40 Records above verbatim, one per line."


def prompt_for(target, nonce, rate):
    """records so that the prompt has about `target` tokens; rate = tokens per record, calibrated once per target"""
    n = max(20, int(target / rate))
    for _ in range(3):
        t = filler(n, nonce) + ASK
        c = count(t)
        if abs(c - target) < max(150, target // 150):
            return t, c, c / n
        rate = c / n
        n = max(20, int(n * target / c))
    return t, c, rate


def parse_ts(line):
    m = re.match(r"(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d) ", line)
    if not m:
        return None
    mo, d, H, M, S = map(int, m.groups())
    yr = time.localtime().tm_year
    return time.mktime((yr, mo, d, H, M, S, 0, 0, -1))


def pct(v, q):
    v = sorted(v)
    return round(v[min(len(v) - 1, int(q * (len(v) - 1) + 0.5))], 4) if v else None


def main():
    home = OUT / "home"; home.mkdir(exist_ok=True)
    sha = hashlib.sha256(open(a.engine + "/bin/basalt", "rb").read()).hexdigest()
    if a.expect_engine_sha and sha != a.expect_engine_sha:
        print("engine hash differs", sha); return 2
    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port)] + shlex.split(a.server_args)
    (OUT / "cmd.txt").write_text(" ".join(shlex.quote(x) for x in cmd) + "\n")
    fh = open(OUT / "server.out", "w")
    t0 = time.monotonic()
    p = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
    up = False
    while time.monotonic() - t0 < 1800:
        if p.poll() is not None:
            break
        try:
            if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded":
                up = True; break
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.5)
    res = {"label": a.label, "engine": a.engine, "engine_sha256": sha, "cmd": cmd, "boot_s": round(time.monotonic() - t0, 1), "up": up, "started_epoch": time.time(),
           "levels": {}, "prefill": []}
    spec = "--spec" in cmd and cmd[cmd.index("--spec") + 1] != "0"
    res["speculative"] = spec

    def log():
        return (OUT / "server.out").read_text(errors="replace") + "\n" + "".join(q.read_text(errors="replace") for q in sorted(home.glob(".cache/basalt/*/engine.log")))

    def nlines():
        return len(DONE.findall(log()))

    def since(n):
        return [m.groups() for m in list(DONE.finditer(log()))[n:]]

    def window_log(t_a, t_b):
        lends = keeps = 0
        for l in log().splitlines():
            ts = parse_ts(l)
            if ts is not None and t_a - 1 <= ts <= t_b + 1:
                lends += "a read lends cache slots" in l
                keeps += "a read keeps its buffers" in l
        return lends, keeps

    try:
        if not up:
            raise RuntimeError("server did not load")
        chat("Say hello.", 8); time.sleep(1.5)
        if "D" in a.phases.split(","):
            for C in [int(x) for x in a.levels.split(",")]:
                nreq = max(12, 3 * C)
                jobs = [KINDS[k] for k in (list(KINDS) * 20)[:nreq]]
                m = nlines(); t1 = time.time()
                with cf.ThreadPoolExecutor(C) as ex:
                    rs = list(ex.map(lambda tx: chat(tx, 256), jobs))
                t2 = time.time(); time.sleep(1.5)
                ok = [r for r in rs if not r.get("error")]
                eng = since(m)
                toks = sum(r["completion_tokens"] or 0 for r in ok)
                gen = sum(int(e[6]) for e in eng)
                acc = sum(int(e[9] or 0) for e in eng); drafted = sum(int(e[10] or 0) for e in eng)
                per = [(r["completion_tokens"] or 0) / max(1e-6, r["wall_s"] - (r["ttft_s"] or 0)) for r in ok if r.get("ttft_s") is not None]
                dec = [float(e[8]) for e in eng]
                res["levels"][C] = {"requests": len(rs), "errors": [r["error"] for r in rs if r.get("error")], "completion_tokens": toks, "engine_generated": gen,
                                    "counts_agree": abs(toks - gen) <= 2 * len(rs), "wall_s": round(t2 - t1, 2), "t0": t1, "t1": t2,
                                    "accepted_output_tok_s": round(toks / (t2 - t1), 1), "per_session_tok_s_mean": round(statistics.mean(per), 1) if per else None,
                                    "per_session_tok_s_min": round(min(per), 1) if per else None, "engine_decode_tok_s_mean": round(statistics.mean(dec), 1) if dec else None,
                                    "ttft_s_p50": pct([r["ttft_s"] for r in ok if r.get("ttft_s") is not None], .5), "ttft_s_p95": pct([r["ttft_s"] for r in ok if r.get("ttft_s") is not None], .95),
                                    "tpot_ms_mean": round(1000 / statistics.mean(per), 2) if per else None, "drafts_accepted": acc, "drafts_proposed": drafted,
                                    "acceptance": round(acc / drafted, 4) if drafted else None}
                print("D", C, res["levels"][C]["accepted_output_tok_s"], flush=True)
        if "P" in a.phases.split(","):
            for target in [int(x) for x in a.prefill_targets.split(",")]:
                nonce = f"{target}-{int(time.time())}"
                text, c, _rate = prompt_for(target, nonce, 33.0 if target < 20000 else 34.0)
                for kind in ("cold", "warm"):
                    m = nlines(); r = chat(text, 256); time.sleep(1.5)
                    eng = since(m)
                    e = eng[-1] if eng else None
                    lends, keeps = window_log(r["t0"], r["t1"])
                    res["prefill"].append({"target": target, "kind": kind, "prompt_tokens": r.get("prompt_tokens"), "error": r.get("error"), "ttft_s": r.get("ttft_s"),
                                           "wall_s": r.get("wall_s"), "t0": r["t0"], "t1": r["t1"], "completion_tokens": r.get("completion_tokens"), "sha": r.get("sha"),
                                           "engine_reused": int(e[1]) if e else None, "engine_read": int(e[2]) if e else None, "engine_prefill_tok_s": float(e[5]) if e else None,
                                           "engine_prefill_ms": float(e[4]) if e else None, "engine_decode_tok_s": float(e[8]) if e else None,
                                           "loans": lends, "own_buffer_reads": keeps})
                    print("P", target, kind, res["prefill"][-1]["engine_prefill_tok_s"], flush=True)
    except Exception as ex:  # noqa: BLE001
        res["error"] = repr(ex)[:300]
    finally:
        for s, w in ((signal.SIGINT, 120), (signal.SIGTERM, 60), (signal.SIGKILL, 30)):
            try:
                os.killpg(p.pid, s)
            except ProcessLookupError:
                break
            try:
                p.wait(timeout=w); break
            except subprocess.TimeoutExpired:
                continue
        fh.close()
    lg = log()
    res["crash"] = bool(CRASH.search(lg))
    res["server_line"] = next((l for l in lg.splitlines() if "[server]" in l and "ctx=" in l and "kv=" in l), "")
    res["ended_epoch"] = time.time()
    # telemetry-derived resources and energy per step (telemetry.csv written by the job, 1 Hz)
    tel = pathlib.Path(a.tel) if a.tel else None
    if tel and tel.exists():
        rows = list(csv.DictReader(open(tel)))

        def stats(t_a, t_b):
            w = [r for r in rows if r["ts"].isdigit() and t_a <= int(r["ts"]) <= t_b + 1]

            def num(k):
                out = []
                for r in w:
                    try:
                        out.append(float(r[k]))
                    except (ValueError, KeyError):
                        pass
                return out
            pw = num("power_w")
            return {"samples": len(w), "power_mean_w": round(statistics.mean(pw), 1) if pw else None, "power_max_w": max(pw) if pw else None,
                    "energy_j": round(sum(pw), 0) if pw else None,   # 1 Hz samples, one second each
                    "sm_mhz_mean": round(statistics.mean(num("sm_mhz")), 0) if num("sm_mhz") else None, "temp_c_max": max(num("temp_c") or [0]),
                    "vram_mib_max": max(num("vram_mib") or [0]), "host_avail_mib_min": min(num("host_avail_mib") or [0]), "swap_free_mib_min": min(num("swap_free_mib") or [0]),
                    "throttle_seen": sorted({r["throttle"] for r in w})}
        for C, d in res["levels"].items():
            d["telemetry"] = stats(d["t0"], d["t1"])
            if d["telemetry"]["energy_j"] and d["completion_tokens"]:
                d["accepted_tokens_per_joule"] = round(d["completion_tokens"] / d["telemetry"]["energy_j"], 4)
        for r in res["prefill"]:
            r["telemetry"] = stats(r["t0"], r["t1"])
    (OUT / "result.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    bad = [C for C, d in res["levels"].items() if d["errors"] or not d["counts_agree"]]
    bad += [f"{r['target']}{r['kind']}" for r in res["prefill"] if r.get("error") or r["engine_read"] is None]
    print("RESULT", json.dumps({"label": a.label, "up": up, "crash": res["crash"], "bad": bad, "error": res.get("error")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

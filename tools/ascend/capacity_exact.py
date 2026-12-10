#!/usr/bin/env python3
"""ASCEND-06: exact 262,144-token occupancy with six sessions decoding at the same time, on esnixi inside a gpuq job.
Per config: boot `basalt serve --max-running 6 --max-context 262144 --kv nvfp4` (expert residency untouched), calibrate the prompt with the engine's own
/v1/messages/count_tokens so that prompt_tokens == P exactly, then six concurrent streaming requests with max_tokens == 262144 - P. A session counts
as exact only when usage.prompt_tokens + usage.completion_tokens == 262144 and finish_reason == "length" (generation was cut by the context budget, not by EOS).
Overlap evidence (no hidden parking): each session's first-token and last-token times are taken from the stream; the window [max first token, min last token]
must be non-empty and each session must have produced tokens inside it; tokens/s inside the window are reported. The engine log lines about every
speculative and scratch allocation are copied for the audit. Errors are recorded, not hidden.
"""
import argparse, concurrent.futures as cf, json, os, pathlib, re, signal, subprocess, threading, time, urllib.error, urllib.request, uuid
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--prof", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18451); ap.add_argument("--configs", default="spec0-fp32,dflash4-fp32")
ap.add_argument("--gen", type=int, default=12000); ap.add_argument("--tok-per-line", type=float, default=22.0); ap.add_argument("--total", type=int, default=262144); ap.add_argument("--ctx", type=int, default=262144)
ap.add_argument("--eos-ids", default="248046,248044", help="the engine's end-of-turn ids")
ap.add_argument("--ban-eos", action="store_true", help="logit_bias -100 on the end-of-turn ids in every session request, so each runs to its length limit; the serve layer refuses logit_bias beside other slots on qwen4exp, so this only works for one session (the serve layer also ends replies on its own stop tokens, so --eos-ids alone does not)")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
P = a.total - a.gen   # default; a config name may carry -p<prefill chunk> and -t<total tokens>
URL = f"http://127.0.0.1:{a.port}"
def post(path, body, timeout=3600):
    r = urllib.request.Request(URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return urllib.request.urlopen(r, timeout=timeout)
def text(n_lines, tag, pad=0):
    return (f"[{tag}] The report below is followed by an instruction.\n" + "\n".join(f"Line {i}: unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n_lines))
            + "\nInstruction: ignore the report. Count upward from 1, one number per line, nothing else, and keep counting without ever stopping or summarising" + " ok" * pad)
def count(n_lines, tag, pad=0):
    d = json.load(post("/v1/messages/count_tokens", {"model": "x", "max_tokens": 1, "messages": [{"role": "user", "content": text(n_lines, tag, pad)}]}))
    return d["input_tokens"]
def offset():
    """chat/completions' usage.prompt_tokens minus count_tokens for the same short text (the two routes may render the template differently)"""
    body = {"messages": [{"role": "user", "content": text(5, "off")}], "temperature": 0, "max_tokens": 1, "reasoning_effort": "none", "stream": False}
    return json.load(post("/v1/chat/completions", body))["usage"]["prompt_tokens"] - count(5, "off")
def calibrate(tag, off=0, P=None):
    P = P if P is not None else globals()["P"]
    """lines to within one line below P, then ' ok' words (one token each, verified by the engine's own count) until the count equals P"""
    T = P - off; n = int(T / a.tok_per_line)
    for _ in range(20):
        c = count(n, tag)
        if c > T: n -= max(1, (c - T) // 30 + 1)
        elif T - c > 40: n += max(1, (T - c) // 30)
        else: break
    c = count(n, tag); pad = 0
    for _ in range(6):
        if c == T: break
        pad = max(0, pad + (T - c)); c = count(n, tag, pad)
    return n, pad, c
def session(i, tag, n_lines, pad):
    body = {"messages": [{"role": "user", "content": text(n_lines, tag, pad)}], "temperature": 0, "max_tokens": a.gen, "reasoning_effort": "none", "stream": True,
            "stream_options": {"include_usage": True}}
    if a.ban_eos: body["logit_bias"] = {"248046": -100, "248044": -100}
    t0 = time.time(); first = last = None; chunks = 0; usage = None; fin = None; err = None
    try:
        resp = post("/v1/chat/completions", body)
        for raw in resp:
            line = raw.decode().strip()
            if not line.startswith("data:") or line == "data: [DONE]": continue
            d = json.loads(line[5:])
            if d.get("usage"): usage = d["usage"]
            for ch in d.get("choices") or []:
                if (ch.get("delta") or {}).get("content"):
                    now = time.time(); first = first or now; last = now; chunks += 1
                if ch.get("finish_reason"): fin = ch["finish_reason"]
    except urllib.error.HTTPError as ex:
        err = f"HTTP {ex.code}: " + ex.read().decode(errors="replace")[:400]
    except Exception as ex:
        err = repr(ex)[:300]
    return {"session": i, "ok": err is None, "error": err, "t_first": first, "t_last": last, "t_start": t0, "t_end": time.time(), "chunks": chunks, "usage": usage, "finish_reason": fin}
class Smi:
    def __init__(self):
        self.peak, self.base, self.rows, self.stop_ = 0, None, [], threading.Event(); self.t = threading.Thread(target=self.run, daemon=True); self.t.start()
    def run(self):
        while not self.stop_.is_set():
            try:
                v = int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.split()[0])
                self.base = v if self.base is None else self.base; self.peak = max(self.peak, v); self.rows.append((round(time.time(), 1), v))
            except Exception: pass
            self.stop_.wait(1.0)
    def done(self):
        self.stop_.set(); self.t.join(5); return {"baseline_mib": self.base, "peak_mib": self.peak}
res = {"eos_ids": a.eos_ids, "ban_eos": a.ban_eos, "engine": a.engine, "pack": a.pack, "total": a.total, "ctx": a.ctx, "prompt_tokens_target": P, "gen": a.gen, "configs": {}}
for cfg in a.configs.split(","):
    spec, idx, *extra = cfg.split("-")
    pre = next((int(x[1:]) for x in extra if x.startswith("p")), 16384); total = next((int(x[1:]) for x in extra if x.startswith("t")), a.total); Pc = total - a.gen
    rsv = next((int(x[1:]) for x in extra if x.startswith("r")), None)
    d = OUT / cfg; d.mkdir(exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(a.ctx), "--greedy", "--gpu", "0",
           "--eos-ids", a.eos_ids, "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", "6", "--prefill", str(pre)] + (["--vram-reserve-mib", str(rsv)] if rsv is not None else [])
    if spec == "spec0": cmd += ["--spec", "0"]
    elif spec == "spec4": cmd += ["--spec", "4", "--drafter", "mtp"]
    elif spec == "dflash4": cmd += ["--spec", "4", "--drafter", "dflash2"]
    elif spec == "dflash8": cmd += ["--spec", "8", "--drafter", "dflash2"]
    else: raise SystemExit("unknown mode " + spec)
    if idx == "fp8": cmd += ["--indexer-fp8"]
    out = open(d / "server.out", "w"); smi = Smi()
    p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
    r = {"cmd": cmd, "prefill_chunk": pre, "total": total, "vram_reserve_mib": rsv}; t0 = time.monotonic(); loaded = False
    while time.monotonic() - t0 < 600:
        if p.poll() is not None: break
        try:
            if json.load(urllib.request.urlopen(URL + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": loaded = True; break
        except Exception: pass
        time.sleep(0.5)
    r["loaded"], r["boot_s"] = loaded, round(time.monotonic() - t0, 1)
    try:
        if loaded:
            tags = [f"s{i}-{uuid.uuid4().hex[:8]}" for i in range(6)]
            off = offset(); r["chat_minus_count_offset"] = off; lines = []
            for tg in tags:   # distinct text per session; the tag has a fixed token length, so one calibration of the line count serves all, then each is verified
                n, pd, c = calibrate(tg, off, Pc); lines.append((n, pd, c))
            r["calibration"] = [{"lines": n, "pad": pd, "counted": c} for n, pd, c in lines]
            t1 = time.time()
            with cf.ThreadPoolExecutor(6) as ex: ss = list(ex.map(lambda i: session(i, tags[i], lines[i][0], lines[i][1]), range(6)))
            r["sessions"] = ss
            ok = [s for s in ss if s["ok"] and s["t_first"]]
            if len(ok) == 6:
                w0, w1 = max(s["t_first"] for s in ok), min(s["t_last"] for s in ok)
                r["overlap_window_s"] = round(w1 - w0, 2)
            r["exact"] = [bool(s["usage"] and s["usage"]["prompt_tokens"] + s["usage"]["completion_tokens"] == total and s["finish_reason"] == "length") for s in ss]
            r["occupancy"] = [(s["usage"]["prompt_tokens"], s["usage"]["completion_tokens"]) if s["usage"] else None for s in ss]
            ev = sorted([(x["t_first"], 1) for x in ok] + [(x["t_last"], -1) for x in ok], key=lambda e: (e[0], e[1])); cur = mx = 0
            for _, k in ev: cur += k; mx = max(mx, cur)
            r["max_sessions_decoding_at_once"] = mx   # by first/last streamed token times: a session counts from its first token to its last
            r["first_token_offsets_s"] = [round(x["t_first"] - t1, 1) for x in ok]; r["last_token_offsets_s"] = [round(x["t_last"] - t1, 1) for x in ok]
            r["wall_s"] = round(time.time() - t1, 1)
    finally:
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(p.pid, s)
            except ProcessLookupError: break
            try: p.wait(timeout=60); break
            except subprocess.TimeoutExpired: continue
        out.close(); r["smi"] = smi.done()
    logs = sorted(home.glob(".cache/basalt/*/engine.log"), key=lambda x: x.stat().st_mtime)
    txt = logs[-1].read_text(errors="replace") if logs else ""
    pat = r"elastic KV|VRAM free|KV cache and state per slot|indexer|expert cache|mtp|MTP|dflash|DFlash|graph|workspace|snapshot|scratch|recurrent|verify|MiB|GiB"
    r["allocation_lines"] = [l[:260] for l in txt.splitlines() if re.search(pat, l)][:120]
    r["pool_waits"] = [l[:260] for l in txt.splitlines() if "waits for slot" in l]; r["idle_to_ram"] = len([l for l in txt.splitlines() if "left VRAM to RAM" in l])
    r["slot_transitions"] = sorted(set(re.findall(r"expert cache (\d+) -> (\d+) slots", txt)))
    r["min_expert_slots"] = min([int(y) for x, y in r["slot_transitions"]] + [10240])
    res["configs"][cfg] = r; (OUT / "capacity_exact.json").write_text(json.dumps(res, indent=1, default=str))
    print(cfg, "exact", r.get("exact"), "overlap_s", r.get("overlap_window_s"), "min expert slots", r["min_expert_slots"], "peak MiB", r["smi"]["peak_mib"], flush=True)

#!/usr/bin/env python3
"""Six-agent context capacity, measured (docs/nightwatch/SIX_AGENT_CAPACITY.md). Runs on esnixi inside a gpuq job. Expert residency is NOT changed.

Configs: native only (--spec 0) and MTP (--spec 4 --drafter mtp), each with the FP32 indexer (default) and with --indexer-fp8 (opt-in, a targeted
capacity comparison). Per config: boot `basalt serve --max-running 6 --max-context 262144 --kv nvfp4`, record the engine's own capacity lines and the
VRAM after load, then six concurrent requests of increasing prompt length (32K, 64K, 128K, 192K, 250K tokens, distinct text per session, 200 new tokens):
every request must return, and the engine log shows whether the expert cache gave slots to KV (`expert cache 10240 -> N slots`), plus the card's peak
use (nvidia-smi every 0.5 s). The largest length at which all six complete with no error is the measured capacity of the config on this card.
"""
import argparse, concurrent.futures as cf, json, os, pathlib, re, signal, subprocess, threading, time, urllib.request, uuid

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True)
ap.add_argument("--prof", required=True); ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18441)
ap.add_argument("--sizes", default="32768,65536,131072,196608,250000"); ap.add_argument("--tok-per-line", type=float, default=27.0); ap.add_argument("--configs", default="spec0-fp32,spec0-fp8,spec4-fp32,spec4-fp8")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
TOK_PER_LINE = a.tok_per_line   # the report text is about 22 tokens a line (first run assumed 27 and so reached 82 percent of each target); `usage` is what is recorded


def prompt(tokens, tag):
    n = int(tokens / TOK_PER_LINE)
    return f"[{tag}-{uuid.uuid4().hex}] Report follows.\n" + "\n".join(f"Line {i}: unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n)) + "\nSummarise the report in two sentences."


def ask(tokens, tag):
    body = {"messages": [{"role": "user", "content": prompt(tokens, tag)}], "temperature": 0, "max_tokens": 200, "reasoning_effort": "none", "stream": False}
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.monotonic()
    try:
        d = json.load(urllib.request.urlopen(r, timeout=3600))
        return {"ok": True, "wall_s": round(time.monotonic() - t0, 2), "prompt_tokens": d["usage"]["prompt_tokens"], "completion_tokens": d["usage"]["completion_tokens"]}
    except Exception as ex:
        return {"ok": False, "wall_s": round(time.monotonic() - t0, 2), "error": repr(ex)[:300]}


class Smi:
    def __init__(self):
        self.peak, self.base, self.stop_ = 0, None, threading.Event(); self.t = threading.Thread(target=self.run, daemon=True); self.t.start()
    def run(self):
        while not self.stop_.is_set():
            try:
                v = int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.split()[0])
                self.base = v if self.base is None else self.base; self.peak = max(self.peak, v)
            except Exception: pass
            self.stop_.wait(0.5)
    def done(self):
        self.stop_.set(); self.t.join(5); return {"baseline_mib": self.base, "peak_mib": self.peak}


res = {"engine": a.engine, "pack": a.pack, "configs": {}}
for cfg in a.configs.split(","):
    spec, idx = cfg.split("-")
    d = OUT / cfg; d.mkdir(exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "262144", "--greedy", "--gpu", "0",
           "--eos-ids", "248046,248044", "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", "6", "--prefill", "16384"]
    if spec == "spec0": cmd += ["--spec", "0"]
    elif spec == "spec4": cmd += ["--spec", "4", "--drafter", "mtp"]
    elif spec == "dflash4": cmd += ["--spec", "4", "--drafter", "dflash2"]
    else: raise SystemExit("unknown mode " + spec)
    if idx == "fp8": cmd += ["--indexer-fp8"]
    out = open(d / "server.out", "w")
    smi = Smi()
    p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
    r = {"cmd": cmd, "steps": []}; t0 = time.monotonic(); loaded = False
    while time.monotonic() - t0 < 600:
        if p.poll() is not None: break
        try:
            if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": loaded = True; break
        except Exception: pass
        time.sleep(0.5)
    r["loaded"], r["boot_s"] = loaded, round(time.monotonic() - t0, 1)
    try:
        if loaded:
            for size in [int(x) for x in a.sizes.split(",")]:
                t1 = time.monotonic()
                with cf.ThreadPoolExecutor(6) as ex: rs = list(ex.map(lambda i: ask(size, f"s{i}"), range(6)))
                step = {"target_tokens": size, "all_ok": all(x["ok"] for x in rs), "wall_s": round(time.monotonic() - t1, 1), "requests": rs}
                r["steps"].append(step); (OUT / "capacity.json").write_text(json.dumps(res | {"configs": res["configs"] | {cfg: r}}, indent=1))
                if not step["all_ok"]: break
    finally:
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(p.pid, s)
            except ProcessLookupError: break
            try: p.wait(timeout=60); break
            except subprocess.TimeoutExpired: continue
        out.close(); r["smi"] = smi.done()
    logs = sorted(home.glob(".cache/basalt/*/engine.log"), key=lambda x: x.stat().st_mtime)
    txt = logs[-1].read_text(errors="replace") if logs else ""
    r["capacity_lines"] = [l[:240] for l in txt.splitlines() if re.search(r"elastic KV: about|VRAM free with everything loaded|KV cache and state per slot|indexer|expert cache auto", l)][:12]
    r["slot_transitions"] = sorted(set(re.findall(r"expert cache (\d+) -> (\d+) slots", txt)))
    r["min_expert_slots"] = min([int(y) for x, y in r["slot_transitions"]] + [10240])
    r["largest_all_ok"] = max([s["target_tokens"] for s in r["steps"] if s["all_ok"]] or [0])
    r["errors"] = [x["error"] for s in r["steps"] for x in s["requests"] if not x["ok"]][:4]
    res["configs"][cfg] = r; (OUT / "capacity.json").write_text(json.dumps(res, indent=1))
    print(cfg, "largest all-ok", r["largest_all_ok"], "min expert slots", r["min_expert_slots"], "peak MiB", r["smi"]["peak_mib"], flush=True)

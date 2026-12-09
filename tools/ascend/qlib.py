"""Shared helpers of the INTEGRATED GPU qualification drivers (run on esnixi as root; stdlib only). Starts only the engine command it builds, in its own process group."""
import json, os, pathlib, re, signal, subprocess, sys, threading, time, urllib.request

PORT = int(os.environ.get("PORT", "18190"))
URL = f"http://127.0.0.1:{PORT}"
FREE_LOADED_RE = re.compile(r"serve: (\d+) MiB of VRAM free with everything loaded")
PREFILL_RE = re.compile(r"pre-filled (\d+) of (\d+) slots")
ENGINE_LOG_RE = re.compile(r"engine log: (\S+)")
DONE_RE = re.compile(r"\[server\] s(\d+) done\s+pp=(\d+)/(\d+)c\s+([\d.]+)s(?:\s+([\d.]+)t/s)?\s+tg=(\d+)\s+([\d.]+)t/s(?:\s+acc=(\d+)%)?(?:\s+dl=([\d.]+))?\s+ttft=([\d.]+)s\s+end=(\w+)")
LIVE_RE = re.compile(r"\[server\] live \|(.*)\| total ([\d.]+)t/s")


def wait_model_ready(url, timeout=3):
    """Model readiness, not process liveness: /health answers 200 while weights still load. Uses /v1/models status.value == "loaded"
    (works on every engine build); raises until then."""
    d = json.load(urllib.request.urlopen(url + "/v1/models", timeout=timeout))
    st = (d.get("data") or [{}])[0].get("status") or {}
    if st.get("value") != "loaded": raise RuntimeError("model not loaded: %r" % (st.get("value"),))
    return True


def server_cmd(engine, pack, ctx, mr, spec, kv="nvfp4", fp8=False, drafter=None, port=PORT, extra=()):
    c = [f"{engine}/bin/basalt", "serve", pack, "--python", os.environ["PY"], "--port", str(port), "--max-context", str(ctx), "--max-running", str(mr),
         "--spec", str(spec), "--kv", kv, "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024"]
    if drafter: c += ["--drafter", drafter]
    if fp8: c += ["--indexer-fp8"]
    return c + list(extra)


def smi(q="memory.free,memory.used,memory.total,power.limit"):
    o = subprocess.run(["nvidia-smi", f"--query-gpu={q}", "--format=csv,noheader,nounits", "-i", "0"], capture_output=True, text=True, timeout=20).stdout.split(",")
    return [float(x) for x in o]


class Smi(threading.Thread):
    def __init__(self, period=0.5):
        super().__init__(daemon=True); self.period, self.rows, self.ev = period, [], threading.Event()
    def run(self):
        t0 = time.monotonic()
        while not self.ev.is_set():
            try:
                f, u, t, _ = smi(); self.rows.append((round(time.monotonic() - t0, 2), f, u))
            except Exception:
                pass
            self.ev.wait(self.period)
    def stop(self):
        self.ev.set(); self.join(5)
        fr = [r[1] for r in self.rows]; us = [r[2] for r in self.rows]
        return {"samples": len(self.rows), "min_free_mib": min(fr, default=None), "peak_used_mib": max(us, default=None)}


class Srv:
    """One `basalt serve` in its own process group; stdout+stderr to OUT/server.stdout (the file agent_load/throughput_accounting read)."""
    def __init__(self, cmd, out, env=None, boot_timeout=1500):
        self.cmd, self.out, self.env, self.bt = cmd, pathlib.Path(out), env or {}, boot_timeout
        self.out.mkdir(parents=True, exist_ok=True); self.p = None; self.engine_log = None
    def start(self):
        e = dict(os.environ); e.update(self.env)
        for k in ("BASALT_QSA_WATCH_BLOCK", "BASALT_QSA_WATCH_SCORES"):
            if k not in self.env: e.pop(k, None)
        (self.out / "cmd.json").write_text(json.dumps({"cmd": self.cmd, "env": self.env, "BASALT_QSA_FP8_BUDGET_MULT": e.get("BASALT_QSA_FP8_BUDGET_MULT")}) + "\n")
        if e.get("BASALT_QSA_FP8_BUDGET_MULT") not in (None, "", "1"): raise SystemExit("BASALT_QSA_FP8_BUDGET_MULT must be 1")
        self.fh = open(self.out / "server.stdout", "wb")
        self.p = subprocess.Popen(self.cmd, stdout=self.fh, stderr=subprocess.STDOUT, env=e, start_new_session=True)
        t0 = time.time()
        while time.time() - t0 < self.bt:
            if self.p.poll() is not None: return False
            try:
                wait_model_ready(URL, 3); self._find_log(); return True
            except Exception: time.sleep(3)
        return False
    def text(self): return (self.out / "server.stdout").read_text(errors="replace")
    def _find_log(self):
        m = ENGINE_LOG_RE.search(self.text())
        if m: self.engine_log = pathlib.Path(m.group(1))
    def boot_facts(self):
        t = self.text(); el = self.engine_log.read_text(errors="replace") if self.engine_log and self.engine_log.exists() else ""
        pf = PREFILL_RE.findall(el + t); fr = FREE_LOADED_RE.findall(el + t)
        return {"prefilled_slots": [list(map(int, x)) for x in pf], "free_mib_after_load_engine": int(fr[-1]) if fr else None,
                "all_experts_resident": bool(pf) and all(a == b for a, b in [tuple(map(int, x)) for x in pf]), "smi_free_mib": smi()[0]}
    def stop(self):
        if self.p is None: return {}
        for s, w in ((signal.SIGINT, 90), (signal.SIGTERM, 20), (signal.SIGKILL, 20)):
            try: os.killpg(self.p.pid, s)
            except ProcessLookupError: break
            try: self.p.wait(timeout=w); break
            except subprocess.TimeoutExpired: continue
        try: os.killpg(self.p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        self.fh.close()
        if self.engine_log and self.engine_log.exists():
            (self.out / "engine.log").write_text(self.engine_log.read_text(errors="replace"))
        time.sleep(10)
        return {"rc": self.p.returncode, "free_mib_after_stop": smi()[0]}
    def __enter__(self): self.ok = self.start(); return self
    def __exit__(self, *a): self.stop_rec = self.stop()


def post(path, body, timeout=1800):
    r = urllib.request.Request(URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))


def get(path, timeout=10):
    try: return urllib.request.urlopen(URL + path, timeout=timeout).read().decode(errors="replace")
    except Exception as e: return f"ERR {e!r}"


def done_lines(text):
    return [{"session": int(m[1]), "prompt": int(m[2]), "cached": int(m[3]), "pp_s": float(m[4]), "pp_tok_s": float(m[5]) if m[5] else None, "tg": int(m[6]), "tg_tok_s": float(m[7]),
             "acc": int(m[8]) if m[8] else None, "dl": float(m[9]) if m[9] else None, "ttft_s": float(m[10]), "end": m[11]} for m in DONE_RE.finditer(text)]


def live_max(text):
    n = 0
    for m in LIVE_RE.finditer(text):
        n = max(n, len(re.findall(r"s\d+ tg=", m[1])))
    return n

#!/usr/bin/env python3
"""LEVIATHAN LV-01D: BASIN capacity expansion on esnixi, inside a gpuq job. One server boot = one attempt of one configuration.
Derived from tools/ascend/capacity_exact.py (left unchanged) with: any session count, tiered K/V (--kv-resident N) or the resident reference
(--kv-resident 0), a pre-flight budget that refuses configurations that cannot fit, a boot gate on the engine's own accounting, and measured
peak VRAM, host RSS / MemAvailable / Mlocked, PCIe rx/tx (nvidia-smi dmon), decode tok/s inside the all-sessions overlap window and the
engine's basin counters (misses, lookups, h2d bytes). Verdict 'pass' only from measured fields: every session exact (prompt + completion ==
total, finish length), max_sessions_decoding_at_once == sessions, min_expert_slots == 10240, and for tiered runs counters from the engine's
own lines (states reported, lookups > misses > 0, overflow 0, 'KV streaming: N of M cells' with N < M). CROWN CR-07 additions: the pre-flight
uses the representation-parameterized model (basin_model.py: free VRAM at expert sizing, later/first allocations with the window-row graph term, expert
slots predicted from the engine's own rule), host K/V from committed tokens when --kv-ram-pool-mib is on (from the ceilings when not), --slot-contexts
(mixed ceilings), --kv-resident auto, and the engine's ledger line (admitted/active/logical/committed/physical/hot/workspace) recorded in result.json. Exit codes: 0 done, 3 infeasible
by accounting (nothing allocated), 4 boot gate failed (engine accounting refused the configuration)."""
import argparse, concurrent.futures as cf, json, os, pathlib, re, signal, subprocess, sys, threading, time, urllib.error, urllib.request, uuid
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import basin_model as bm
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--prof", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18461)
ap.add_argument("--sessions", type=int, default=0); ap.add_argument("--ctx", type=int, default=0); ap.add_argument("--total", type=int, default=0, help="default ctx - 8")
ap.add_argument("--spec", default="native", choices=["native", "dflash8", "dflash4"]); ap.add_argument("--indexer", default="fp8", choices=["fp32", "fp8"])
ap.add_argument("--kv", default="nvfp4", choices=["nvfp4", "k8v5", "int8"], help="CROWN K8V5: the KV format (the engine's fmt= name; its bytes come from data_gpu_model.json)")
ap.add_argument("--kv-resident", default="0", help="hot cells per QSA layer per slot (>= 20480); 0 = the resident reference (arm F behaviour); auto = the engine picks (serve/kv_auto.hpp)")
ap.add_argument("--kv-ram-pool-mib", type=int, default=0, help="CROWN CR-07: the host K/V from one shared pool of this many MiB, backed on demand (0: LV-01 whole pinning)")
ap.add_argument("--slot-contexts", default="", help="CROWN CR-07: per-slot ceilings CxN[,CxN...]; sessions = the sum of the N and --ctx the largest C (--sessions/--ctx are then derived)")
ap.add_argument("--committed-tokens", type=int, default=0, help="pre-flight: tokens each session is expected to commit on the host (0: its whole total)")
ap.add_argument("--reserve", type=int, default=128); ap.add_argument("--prefill", type=int, default=16384); ap.add_argument("--gen", type=int, default=12000)
ap.add_argument("--tok-per-line", type=float, default=22.0); ap.add_argument("--eos-ids", default="248319")
ap.add_argument("--stats", type=int, default=1, choices=[0, 1], help="BASALT_QWEN4_BASIN_STATS (per-window log lines in DFlash2 + per-state counters); 0 = the production setting, throughput without the logging cost (tiered runs are then graded on the engine's always-on overflow line, not counters)")
ap.add_argument("--force-tier", type=int, default=1, choices=[0, 1], help="BASALT_QWEN4_BASIN_FORCE_TIER for tiered runs (1: measure the tier itself; 0: the engine's automatic bypass decides)")
ap.add_argument("--expect-bypass", action="store_true", help="with --force-tier 0: the whole context fits, so the engine must run resident; graded as a resident run plus its bypass lines")
ap.add_argument("--probe-only", action="store_true", help="boot, record the engine's own accounting, stop (no requests)")
ap.add_argument("--model", default="", help="gpu model json (fitted from probes) for the pre-flight VRAM estimate")
ap.add_argument("--instr", default="ok", choices=["ok", "count"]); ap.add_argument("--api", default="raw", choices=["raw", "chat"]); ap.add_argument("--no-preflight", action="store_true"); ap.add_argument("--tag", default="")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
def parse_slot_contexts(txt):
    out = []
    for part in [x for x in txt.split(",") if x]:
        c, _, n = part.partition("x"); out += [int(c)] * int(n or 1)
    return out
CTXS = parse_slot_contexts(a.slot_contexts) if a.slot_contexts else [a.ctx] * a.sessions   # each session's ceiling (the engine's slot order)
if not CTXS: ap.error("--sessions and --ctx, or --slot-contexts")
S = len(CTXS); a.sessions = S; a.ctx = max(CTXS)
if a.slot_contexts and a.total: ap.error("--total is one value: mixed ceilings use each ceiling - 8")
TOTALS = [a.total or c - 8 for c in CTXS]; PS = [t - a.gen for t in TOTALS]; TOTAL = TOTALS[0]; P = PS[0]
MIXED = len(set(CTXS)) > 1
KV_AUTO = a.kv_resident == "auto"
if KV_AUTO:   # the engine's own pick (serve/kv_auto.hpp), ported in basin_model.kv_auto_pick: the pre-flight and the report use the number the engine will choose
    rows_ = 8 if a.spec != "native" else 1
    pick, floor_ = bm.kv_auto_pick(S, rows_)
    a.kv_resident = pick if pick is not None else floor_
    KV_AUTO_REFUSED = pick is None
else: a.kv_resident = int(a.kv_resident); KV_AUTO_REFUSED = False
URL = f"http://127.0.0.1:{a.port}"; GIB = 1 << 30
MODEL_DEFAULT = bm.load()
QSA_LAYERS = 10; HOST_B_PER_CELL_LAYER = 576   # NVFP4: 2 KV heads x (K + V) x 144 B, measured (FEAT-001)
EXPERTS = 10240

def meminfo():
    d = {}
    for l in open("/proc/meminfo"):
        k, v = l.split(":"); d[k] = int(v.split()[0]) * 1024
    return d
def smi_free_mib():
    r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20).stdout.split(",")
    return int(r[0]), int(r[1])

# ------------------------------------------------------------------ pre-flight
def preflight():
    m = meminfo(); tiered = a.kv_resident > 0 and not a.expect_bypass
    hst = bm.host(json.load(open(a.model)) if a.model and pathlib.Path(a.model).exists() else MODEL_DEFAULT, CTXS, [a.committed_tokens or t for t in TOTALS] if a.kv_ram_pool_mib else None, a.kv_ram_pool_mib, kv=a.kv) \
        if tiered else {"pinned_kv_bytes": 0, "pool_budget_bytes": 0, "pool_fits": True, "committed_tokens": 0}
    pinned_kv = hst["pinned_kv_bytes"]
    r = {"sessions": S, "ctx": a.ctx, "ctxs": CTXS, "kv_resident": a.kv_resident, "kv_resident_auto": KV_AUTO, "indexer": a.indexer, "spec": a.spec, "reserve_mib": a.reserve,
         "kv_ram_pool_mib": a.kv_ram_pool_mib, "host_pinned_kv_bytes": pinned_kv, "host_pinned_kv_gib": round(pinned_kv / GIB, 2), "host_committed_tokens": hst["committed_tokens"],
         "host_pool_fits": hst["pool_fits"], "host_complete_kv_bytes": sum(CTXS) * QSA_LAYERS * HOST_B_PER_CELL_LAYER}
    # host: pinned memory cannot be paged; page cache (the pack, ~97 GiB) is clean and the kernel drops it on demand (the pack is then re-read on the next boot)
    experts_pinned_min, experts_pinned_max = 3.82 * GIB, 12.51 * GIB   # measured: RAM complement of the expert cache (lv01 boot / a06 boot)
    codebook = 0.25 * GIB if a.spec != "native" else 0.0; embed = 0.55 * GIB; python_server = 3.0 * GIB; os_margin = 6.0 * GIB
    need_min = pinned_kv + experts_pinned_min + codebook + embed + python_server + os_margin
    r["host"] = {"mem_total_gib": round(m["MemTotal"] / GIB, 2), "mem_available_gib": round(m["MemAvailable"] / GIB, 2), "cached_gib": round(m["Cached"] / GIB, 2),
                 "pinned_experts_gib_range": [3.82, 12.51], "dflash_codebook_gib": round(codebook / GIB, 2), "embedding_gib": round(embed / GIB, 2),
                 "python_server_gib": round(python_server / GIB, 2), "os_margin_gib": round(os_margin / GIB, 2), "need_min_gib": round(need_min / GIB, 2),
                 "need_max_gib": round((need_min - experts_pinned_min + experts_pinned_max) / GIB, 2)}
    r["host_fits"] = need_min < m["MemTotal"] and hst["pool_fits"] and not KV_AUTO_REFUSED   # available counts the droppable page cache; MemTotal bounds what can be pinned at all
    r["host_fits_without_dropping_cache_gib"] = round((m["MemAvailable"] - need_min) / GIB, 2)
    if a.model and pathlib.Path(a.model).exists() and tiered:
        g = json.load(open(a.model))
        p = bm.predict(g, [(c, a.kv_resident) for c in CTXS], a.spec, a.indexer, a.reserve, kv=a.kv)
        r["gpu"] = {"model": a.model, "model_version": g.get("version"), **p}
        r["gpu_fits"] = p["feasible"]
    else: r["gpu_fits"] = None
    r["feasible"] = bool(r["host_fits"] and r["gpu_fits"] is not False)
    return r

# ------------------------------------------------------------------ http
def post(path, body, timeout=14400):
    rq = urllib.request.Request(URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return urllib.request.urlopen(rq, timeout=timeout)
INSTR = {"count": "\nInstruction: ignore the report. Count upward from 1, one number per line, nothing else, and keep counting without ever stopping or summarising",
         # greedy 'count' stops by itself at 100 or 1000 (gpuq 20261210-165204-lv01d-instr: 292 / 3,893 tokens, finish stop); 'ok' ran to the length limit 2/2
         "ok": "\nInstruction: ignore the report. Output the word ok followed by a space, over and over, forever, with no other text."}
def text(n_lines, tag, pad=0):
    return (f"[{tag}] The report below is followed by an instruction." + " ok" * pad + "\n" + "\n".join(f"Line {i}: unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n_lines))
            + INSTR[a.instr])
def raw_text(n_lines, tag, pad=0):
    """raw continuation (no chat turn to close): the model continues the numbered report; greedy chat replies end on <|im_end|> after 17-3,893 tokens
    (gpuq 20261210-172207 n04-n08: most sessions), and the serve layer refuses logit_bias beside other slots"""
    return (f"[{tag}] Inventory report." + " ok" * pad + "\n" + "\n".join(f"Line {i}: unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n_lines)) + f"\nLine {n_lines}:")
def count(n_lines, tag, pad=0):
    if a.api == "raw":
        return len(json.load(post("/tokenize", {"content": raw_text(n_lines, tag, pad), "parse_special": False}))["tokens"])
    return json.load(post("/v1/messages/count_tokens", {"model": "x", "max_tokens": 1, "messages": [{"role": "user", "content": text(n_lines, tag, pad)}]}))["input_tokens"]
def offset():
    if a.api == "raw":
        d = json.load(post("/v1/completions", {"prompt": raw_text(5, "off"), "temperature": 0, "max_tokens": 1, "stream": False}))
        return d["usage"]["prompt_tokens"] - count(5, "off")
    body = {"messages": [{"role": "user", "content": text(5, "off")}], "temperature": 0, "max_tokens": 1, "reasoning_effort": "none", "stream": False}
    return json.load(post("/v1/chat/completions", body))["usage"]["prompt_tokens"] - count(5, "off")
def calibrate(tag, off, Pc, n0=None):
    T = Pc - off; n = n0 if n0 else int(T / a.tok_per_line)
    for _ in range(24):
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
    if a.api == "raw":
        path = "/v1/completions"; body = {"prompt": raw_text(n_lines, tag, pad), "temperature": 0, "max_tokens": a.gen, "stream": True, "stream_options": {"include_usage": True}}
    else:
        path = "/v1/chat/completions"; body = {"messages": [{"role": "user", "content": text(n_lines, tag, pad)}], "temperature": 0, "max_tokens": a.gen, "reasoning_effort": "none", "stream": True,
            "stream_options": {"include_usage": True}}
    t0 = time.time(); stamps = []; usage = None; fin = None; err = None
    try:
        for raw in post(path, body):
            line = raw.decode().strip()
            if not line.startswith("data:") or line == "data: [DONE]": continue
            d = json.loads(line[5:])
            if d.get("usage"): usage = d["usage"]
            for ch in d.get("choices") or []:
                if (ch.get("delta") or {}).get("content") or ch.get("text"): stamps.append(time.time())
                if ch.get("finish_reason"): fin = ch["finish_reason"]
    except urllib.error.HTTPError as ex: err = f"HTTP {ex.code}: " + ex.read().decode(errors="replace")[:400]
    except Exception as ex: err = repr(ex)[:300]
    return {"session": i, "ok": err is None, "error": err, "t_start": t0, "t_end": time.time(), "stamps": stamps, "usage": usage, "finish_reason": fin}

class ReqLog:
    """the serve layer's finished-request records (GET /metrics 'requests': prompt_tokens = the ids sent to the engine, output_tokens = tokens the
    engine produced, finish); /metrics lists only the newest 12, so it is polled every 0.3 s and ids (r_NNNN, consecutive) are checked for gaps"""
    def __init__(self):
        self.seen = {}; self.stop_ = threading.Event(); self.t = threading.Thread(target=self.run, daemon=True); self.t.start()
    def run(self):
        while not self.stop_.is_set():
            try:
                for r in json.load(urllib.request.urlopen(URL + "/metrics", timeout=10)).get("requests") or []: self.seen.setdefault(r["id"], r)
            except Exception: pass
            self.stop_.wait(0.3)
    def done(self):
        self.stop_.set(); self.t.join(15)
        try:
            for r in json.load(urllib.request.urlopen(URL + "/metrics", timeout=10)).get("requests") or []: self.seen.setdefault(r["id"], r)
        except Exception: pass
        return self.seen
# ------------------------------------------------------------------ samplers
def group_rss(pgid):
    tot = 0
    for d in os.listdir("/proc"):
        if not d.isdigit(): continue
        try:
            st = open(f"/proc/{d}/stat").read(); rest = st[st.rindex(")") + 2:].split()
            if int(rest[2]) == pgid:
                for l in open(f"/proc/{d}/status"):
                    if l.startswith("VmRSS:"): tot += int(l.split()[1]) * 1024
        except Exception: pass
    return tot
class Samplers:
    def __init__(self, pgid):
        self.pgid = pgid; self.stop_ = threading.Event(); self.smi = []; self.host = []; self.dmon = []
        self.dm = subprocess.Popen(["nvidia-smi", "dmon", "-s", "t", "-d", "1"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.ts = [threading.Thread(target=self.run_smi, daemon=True), threading.Thread(target=self.run_host, daemon=True), threading.Thread(target=self.run_dmon, daemon=True)]
        for t in self.ts: t.start()
    def run_smi(self):
        while not self.stop_.is_set():
            try: self.smi.append((time.time(), smi_free_mib()[0]))
            except Exception: pass
            self.stop_.wait(1.0)
    def run_host(self):
        while not self.stop_.is_set():
            try:
                m = meminfo(); self.host.append((time.time(), group_rss(self.pgid), m["MemAvailable"], m.get("Mlocked", 0), m.get("Unevictable", 0), m["Cached"]))
            except Exception: pass
            self.stop_.wait(1.0)
    def run_dmon(self):
        for l in self.dm.stdout:
            f = l.split()
            if len(f) >= 3 and not l.startswith("#"):
                try: self.dmon.append((time.time(), int(f[1]), int(f[2])))   # gpu, rxpci MB/s, txpci MB/s
                except ValueError: pass
    def done(self, w0=None, w1=None):
        self.stop_.set(); self.dm.terminate()
        for t in self.ts[:2]: t.join(5)
        r = {"peak_mib": max([v for _, v in self.smi] or [0]), "baseline_mib": self.smi[0][1] if self.smi else None, "samples": len(self.smi)}
        if self.host:
            r["host"] = {"peak_rss_gib": round(max(x[1] for x in self.host) / GIB, 2), "min_mem_available_gib": round(min(x[2] for x in self.host) / GIB, 2),
                         "peak_mlocked_gib": round(max(x[3] for x in self.host) / GIB, 2), "peak_unevictable_gib": round(max(x[4] for x in self.host) / GIB, 2),
                         "min_cached_gib": round(min(x[5] for x in self.host) / GIB, 2), "start_cached_gib": round(self.host[0][5] / GIB, 2)}
        def win(rows, k, lo, hi):
            v = [x[k] for x in rows if lo <= x[0] <= hi]
            return {"n": len(v), "mean": round(sum(v) / len(v), 1) if v else None, "max": max(v) if v else None}
        r["pcie_all"] = {"rx_MBps": win(self.dmon, 1, 0, 1e18), "tx_MBps": win(self.dmon, 2, 0, 1e18)}
        if w0 and w1 and w1 > w0: r["pcie_overlap_window"] = {"rx_MBps": win(self.dmon, 1, w0, w1), "tx_MBps": win(self.dmon, 2, w0, w1)}
        return r

# ------------------------------------------------------------------ engine log parsing
STATE = re.compile(r"basin: kv stream \((new sequence|release)\) fmt=" + re.escape(a.kv) + r" slots=(\d+) calls=(\d+) lookups=(\d+) misses=(\d+) hits=(\d+) overflow=(\d+)")
CRASH = re.compile(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access|CUDA error|terminate called|out of memory|cudaErrorMemoryAllocation")
def parse_boot(txt):
    g = lambda pat, cast=str: (lambda m: cast(m.group(1 if m.re.groups else 0)) if m else None)(re.search(pat, txt))
    b = {"stream_line": g(r"KV streaming: [^\n]*"), "hot_cells": g(r"KV streaming: (\d+) of", int), "total_cells": g(r"KV streaming: \d+ of (\d+) cells", int),
         "host_pinned_kv_gib_engine": g(r"the K/V in ([\d.]+) GiB of pinned RAM", float),
         "slot_bytes": [int(x) for x in re.findall(r"load: kv slot cuda\d+ (\d+) \d+", txt)],
         "slots_line": g(r"basalt generate: (\d+ slots: [^\n]*)"), "slot_sessions_line": g(r"basalt generate: slots: (\d+ slot sessions[^\n]*)"),
         "expert_auto_line": g(r"expert cache auto: [^\n]*"), "expert_slots_boot": g(r"expert cache auto: [^\n]*-> (\d+) slots", int),
         "vram_free_everything_mib": g(r"serve: (\d+) MiB of VRAM free with everything loaded", int), "ram_free_serve_gib": g(r"serve: RAM ([\d.]+) GiB free", float),
         "experts_ram_pinned_gib": g(r"mapped pinned cache complement ready: resident ([\d.]+) GiB", float), "prompt_path_lent": g(r"the prompt path borrows (\d+) CUDA\d+ cache slots", int),
         "batch_stream_line": re.search(r"batch windows of up to \d+ sequences [^\n]*the slots' K/V streamed from RAM", txt) is not None, "take_turns": "take turns" in txt,
         "elastic_line": g(r"basalt generate: elastic KV: [^\n]*"), "window_line": g(r"basalt verify: window up to [^\n]*")}
    m = re.search(r"expert cache auto: ([\d.]+) GiB free, (\d+) MiB reserved \(\+(\d+) MiB for the draft head, \+(\d+) MiB for what the start loads after, \+(\d+) MiB for the first requests\) -> (\d+) slots", txt)
    b["expert_auto"] = ({"free_gib": float(m.group(1)), "reserve_mib": int(m.group(2)), "draft_mib": int(m.group(3)), "late_mib": int(m.group(4)), "first_mib": int(m.group(5)), "expert_slots": int(m.group(6))} if m else None)
    b["problem_lines"] = [l[:300] for l in txt.splitlines() if re.search(r"cannot|failed|refus|not enough|too (large|big)|does not fit|out of memory|error:|Error", l)][:12]
    return b
LEDGER = re.compile(r"KV ledger: admitted (\d+) of (\d+) slots, active (\d+), logical (\d+) tokens, committed (\d+) tokens, host ([\d.]+) MiB (committed|pinned) "
                    r"\(budget ([\d.]+) MiB, fragmentation ([\d.]+) MiB\), hot (\d+) cells per layer = ([\d.]+) MiB, workspace ([\d.]+) MiB")
def read_log(home):
    logs = sorted(home.glob(".cache/basalt/*/engine.log"), key=lambda x: x.stat().st_mtime)
    return logs[-1].read_text(errors="replace") if logs else ""

# ------------------------------------------------------------------ main
name = a.tag or f"{S}x{a.ctx}-{a.spec}-{a.indexer}-r{a.kv_resident}"
res = {"name": name, "engine": a.engine, "args": vars(a), "total": TOTAL if not MIXED else TOTALS, "prompt_tokens_target": P if not MIXED else PS, "gen": a.gen, "ctxs": CTXS}
pre = preflight(); res["preflight"] = pre
def finish(code, status, why=None):
    res["status"] = status
    if why: res["why"] = why
    (OUT / "result.json").write_text(json.dumps(res, indent=1, default=str)); print("RESULT", name, status, why or "", flush=True); sys.exit(code)
if not a.no_preflight and not pre["feasible"]:
    finish(3, "infeasible_by_accounting", {"host_fits": pre["host_fits"], "gpu_fits": pre.get("gpu_fits"), "host": pre["host"], "gpu": pre.get("gpu")})
home = OUT / "home"; home.mkdir(exist_ok=True)
cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(a.ctx), "--greedy", "--gpu", "0",
       "--eos-ids", a.eos_ids, "--kv", a.kv, "--expert-profile", a.prof, "--max-running", str(S), "--prefill", str(a.prefill), "--vram-reserve-mib", str(a.reserve)]
cmd += {"native": ["--spec", "0"], "dflash8": ["--spec", "8", "--drafter", "dflash2"], "dflash4": ["--spec", "4", "--drafter", "dflash2"]}[a.spec]
if a.indexer == "fp8": cmd += ["--indexer-fp8"]
if a.kv_resident > 0: cmd += ["--kv-resident", "auto" if KV_AUTO else str(a.kv_resident)]
if a.kv_ram_pool_mib > 0: cmd += ["--kv-ram-pool-mib", str(a.kv_ram_pool_mib)]
if a.slot_contexts: cmd += ["--slot-contexts", a.slot_contexts]
env = dict(os.environ, HOME=str(home))
if a.stats: env["BASALT_QWEN4_BASIN_STATS"] = "1"
else: env.pop("BASALT_QWEN4_BASIN_STATS", None)
res["stats"] = a.stats
if a.kv_resident > 0 and a.force_tier: env["BASALT_QWEN4_BASIN_FORCE_TIER"] = "1"
else: env.pop("BASALT_QWEN4_BASIN_FORCE_TIER", None)
res["force_tier"] = a.force_tier
res["cmd"] = cmd
out = open(OUT / "server.out", "w")
p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=env, start_new_session=True)
smp = Samplers(p.pid); t0 = time.monotonic(); loaded = False
while time.monotonic() - t0 < 1500:
    if p.poll() is not None: break
    try:
        if json.load(urllib.request.urlopen(URL + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": loaded = True; break
    except Exception: pass
    time.sleep(0.5)
res["loaded"], res["boot_s"] = loaded, round(time.monotonic() - t0, 1)
w0 = w1 = None; sessions_out = []
def stop_server():
    for s_, w in ((signal.SIGINT, 240), (signal.SIGTERM, 60), (signal.SIGKILL, 60)):
        try: os.killpg(p.pid, s_)
        except ProcessLookupError: break
        try: p.wait(timeout=w); break
        except subprocess.TimeoutExpired: continue
    out.close()
try:
    if loaded:
        blog = read_log(home)
        if a.expect_bypass and "basin: fully resident bypass:" in blog: blog = blog[blog.rfind("basin: fully resident bypass:"):]   # the resident start's own boot
        boot = parse_boot(blog); res["boot"] = boot
        gate = []
        if boot["expert_slots_boot"] is not None and boot["expert_slots_boot"] != EXPERTS: gate.append(f"engine boot accounting leaves {boot['expert_slots_boot']} expert slots, not {EXPERTS}")
        if a.kv_resident > 0 and not a.expect_bypass and not (boot["hot_cells"] and boot["total_cells"] and boot["hot_cells"] < boot["total_cells"]): gate.append("no 'KV streaming: N of M cells' line with N < M")
        res["boot_gate_failures"] = gate
        if gate and not a.probe_only:
            res["boot_gate"] = "failed"
        elif not a.probe_only:
            off = offset(); res["chat_minus_count_offset"] = off
            tags = [f"s{i}-{uuid.uuid4().hex[:8]}" for i in range(S)]; lines = []
            n0 = None
            for tg in tags:
                i_ = len(lines); n, pd, c = calibrate(tg, off, PS[i_], n0 if i_ and PS[i_] == PS[i_ - 1] else None); n0 = n; lines.append((n, pd, c))
            res["calibration"] = [{"lines": n, "pad": pd, "counted": c} for n, pd, c in lines]
            t1 = time.time(); rl = ReqLog()
            # mixed ceilings: the serve layer's best fit prefers an empty slot over one holding an idle conversation (the offset probe's), so a
            # short prompt arriving early can take an empty long slot and leave a long prompt waiting (gpuq 20261211-200629-crown-mem-r11-cap-m8m-dflash a1:
            # 19 of 20 decoding at once). Send the longest ceilings first, 1 s apart, so each long prompt lands in a long slot before the short ones arrive.
            # The 1 s stagger alone was not enough (gpuq 20261211-200629-crown-mem-r11-cap-m8m-native a1: the serve layer tokenizes a 1M prompt for longer
            # than the stagger, so 256K prompts reached the slot picker first, and the 16th took an empty 1M slot). With mixed ceilings the short
            # prompts are therefore held until the engine shows every longer prompt admitted (timeout 900 s, recorded).
            rank = {i: r for r, i in enumerate(sorted(range(S), key=lambda i: -CTXS[i]))} if MIXED else {i: 0 for i in range(S)}
            n_long = sum(1 for c in CTXS if c > min(CTXS)) if MIXED else 0
            # the evidence is the engine's own 'host K/V: slot N backs C cells' line, printed when a slot is admitted and backs its prompt: the
            # distinct slots backing more cells than the shortest ceiling, counted from the burst on (the ledger's admitted count is not monotonic:
            # it falls when slots release, gpuq 20261211-200630-crown-mem-r11-cap-mix-8x1m-8x256k-dflash a1)
            log0 = len(read_log(home)) if MIXED else 0
            gate = threading.Event()
            if not MIXED: gate.set()
            BACKS = re.compile(r"host K/V: slot (\d+) backs (\d+) cells")
            def admitted_now(): return len({m[0] for m in BACKS.findall(read_log(home)[log0:]) if int(m[1]) > min(CTXS)})
            def staggered(i):
                if CTXS[i] > min(CTXS) or not MIXED: time.sleep(rank[i] * 1.0)
                else: gate.wait()
                return session(i, tags[i], lines[i][0], lines[i][1])
            res["submit_order"] = sorted(range(S), key=lambda i: rank[i]); res["long_admitted_gate"] = None
            with cf.ThreadPoolExecutor(S) as ex:
                futs = [ex.submit(staggered, i) for i in range(S)]
                if MIXED:
                    tg0 = time.monotonic()
                    while time.monotonic() - tg0 < 900 and admitted_now() < n_long: time.sleep(1.0)
                    res["long_admitted_gate"] = {"long": n_long, "long_slots_backed": admitted_now(), "waited_s": round(time.monotonic() - tg0, 1)}
                    gate.set()
                sessions_out = [f.result() for f in futs]
            res["wall_s"] = round(time.time() - t1, 1)
            ok = [s for s in sessions_out if s["ok"] and s["stamps"]]
            seen = rl.done()
            if a.api == "raw":   # usage comes from the stream's final usage chunk (the serve layer's done counts); /metrics records (newest 12 only) are a cross-check
                recs = sorted([r for r in seen.values() if r.get("path") == "/v1/completions" and (r.get("time") or 0) >= t1 - 1], key=lambda r: r["time"])
                res["request_records"] = recs; res["request_records_seen"] = len(recs)
                mism = []
                byp = {}
                for r in recs: byp.setdefault((r["prompt_tokens"], r["output_tokens"]), []).append(r["finish"])
                for s_ in sessions_out:
                    u = s_["usage"]
                    if not u: mism.append(f"session {s_['session']}: no usage in the stream"); continue
                    k = (u["prompt_tokens"], u["completion_tokens"])
                    if k in byp and byp[k]: s_["serve_finish"] = byp[k].pop()
                if any(v for v in byp.values()) and len(recs) <= S: mism.append(f"serve records with no matching stream usage: {[k for k, v in byp.items() if v]}")
                if mism: res["session_errors"] = (res.get("session_errors") or []) + mism
            res["exact"] = [bool(s["usage"] and s["usage"]["prompt_tokens"] + s["usage"]["completion_tokens"] == TOTALS[i_] and s["finish_reason"] == "length" and s.get("serve_finish", "length") in ("length",)) for i_, s in enumerate(sessions_out)]
            res["occupancy"] = [(s["usage"]["prompt_tokens"], s["usage"]["completion_tokens"]) if s["usage"] else None for s in sessions_out]
            res["session_errors"] = (res.get("session_errors") or []) + [s["error"] for s in sessions_out if s["error"]]
            ev = sorted([(x["stamps"][0], 1) for x in ok] + [(x["stamps"][-1], -1) for x in ok], key=lambda e: (e[0], e[1])); cur = mx = 0
            for _, k in ev: cur += k; mx = max(mx, cur)
            res["max_sessions_decoding_at_once"] = mx
            res["first_token_offsets_s"] = [round(x["stamps"][0] - t1, 1) for x in ok]; res["last_token_offsets_s"] = [round(x["stamps"][-1] - t1, 1) for x in ok]
            if len(ok) == S:
                w0, w1 = max(s["stamps"][0] for s in ok), min(s["stamps"][-1] for s in ok); res["overlap_window_s"] = round(w1 - w0, 2)
                if w1 > w0:   # tokens per streamed chunk = completion_tokens / chunks; tokens inside the window / window length
                    tot = 0.0; per = []
                    for s in ok:
                        k = sum(1 for t in s["stamps"] if w0 <= t <= w1); tpc = s["usage"]["completion_tokens"] / len(s["stamps"]) if s["usage"] else 1.0
                        per.append(round(k * tpc / (w1 - w0), 2)); tot += k * tpc
                    res["decode_tokps_overlap_total"] = round(tot / (w1 - w0), 2); res["decode_tokps_overlap_per_session"] = per
            res["prefill_offsets_note"] = "first_token_offsets_s = time from the request burst to each session's first streamed token (prefill + queueing)"
            if a.kv_resident > 0:   # one short request per slot: each slot logs its previous sequence's device counters before its map resets
                try:
                    with cf.ThreadPoolExecutor(S) as ex: list(ex.map(lambda i: json.load(post("/v1/chat/completions", {"messages": [{"role": "user", "content": f"Flush {i}: say hello."}], "temperature": 0, "max_tokens": 4, "reasoning_effort": "none"})), range(S)))
                except Exception as e: res["flush_error"] = repr(e)[:200]
finally:
    stop_server(); res["server_rc"] = p.returncode
    res["telemetry"] = smp.done(w0, w1)
txt = read_log(home) + (OUT / "server.out").read_text(errors="replace")
res["crash"] = bool(CRASH.search(txt))
st = [dict(when=m[0], slots=int(m[1]), calls=int(m[2]), lookups=int(m[3]), misses=int(m[4]), hits=int(m[5]), overflow=int(m[6])) for m in STATE.findall(txt)]
BLOCK_B = 2304   # kv_block_bytes of one NVFP4 4-cell block, K+V, one layer (576 B per cell)
cn = {"states_reported": len(st), "calls": sum(s["calls"] for s in st), "lookups": sum(s["lookups"] for s in st), "misses": sum(s["misses"] for s in st),
      "overflow_states": sum(1 for s in st if s["overflow"]), "states_with_capacity_misses": sum(1 for s in st if s["misses"] > s["slots"]), "slots_per_state": sorted({s["slots"] for s in st})}
cn["hit_pct"] = round(100.0 * (cn["lookups"] - cn["misses"]) / cn["lookups"], 2) if cn["lookups"] else None
cn["h2d_bytes"] = cn["misses"] * BLOCK_B; cn["blocks_per_round"] = round(cn["misses"] / cn["calls"], 2) if cn["calls"] else None
bs = re.findall(r"basin: layers=(\d+) misses=(\d+) lookups=(\d+) hit=([\d.]+)% h2d_bytes=(\d+) blocks/round=([\d.]+)", txt)
cn["engine_summary_last"] = bs[-1] if bs else None
res["counters"] = cn
def ledger_rec(g): return {"admitted": int(g[0]), "slots": int(g[1]), "active": int(g[2]), "logical_tokens": int(g[3]), "committed_tokens": int(g[4]), "host_mib": float(g[5]), "host_kind": g[6],
                           "host_budget_mib": float(g[7]), "host_fragmentation_mib": float(g[8]), "hot_cells": int(g[9]), "hot_mib": float(g[10]), "workspace_mib": float(g[11])}
led = [ledger_rec(g) for g in LEDGER.findall(txt)]
res["ledger"] = {"lines": len(led), "first": led[0] if led else None, "last": led[-1] if led else None,
                 "max_committed_tokens": max([x["committed_tokens"] for x in led] or [0]), "max_admitted": max([x["admitted"] for x in led] or [0]), "max_active": max([x["active"] for x in led] or [0]),
                 "max_host_mib": max([x["host_mib"] for x in led] or [0])}
tr = [l for l in txt.splitlines() if "expert cache" in l and "->" in l]
res["slot_transitions"] = sorted(set(re.findall(r"expert cache (\d+) -> (\d+) slots", txt)))
res["pool_waits"] = [l[:260] for l in txt.splitlines() if "waits for slot" in l]
res["min_expert_slots"] = min([int(y) for x, y in res["slot_transitions"]] + [int(res.get("boot", {}).get("expert_slots_boot") or EXPERTS)])
res["engine_lines_alloc"] = [l[:260] for l in txt.splitlines() if re.search(r"elastic KV|VRAM free|per slot|slot sessions|indexer|KV streaming|scratch|workspace|window up to|pinned|lends cache", l)][:80]
tiered = a.kv_resident > 0 and not a.expect_bypass
dec = re.search(r"basin: (\d+) sessions resident would take ([\d.]+) GiB more VRAM -> (\d+) of (\d+) expert slots; ([^\n]*)", txt)   # the tiered start's decision (kept start)
res["bypass_decision"] = dec.group(0) if dec else None
bi = txt.rfind("basin: fully resident bypass:"); after = txt[bi:] if bi >= 0 else ""
bm = re.search(r"basin: fully resident bypass: (\d+) sessions resident take ([\d.]+) GiB more VRAM -> (\d+) of (\d+) expert slots", after)
res["bypass_line"] = bm.group(0) if bm else None
if a.probe_only: finish(0, "probe", res.get("boot_gate_failures"))
if not loaded: finish(0, "boot_failed", {"rc": res["server_rc"], "problem_lines": [l[:300] for l in txt.splitlines() if re.search(r"cannot|failed|refus|not enough|memory|rror:", l)][-12:]})
if res.get("boot_gate") == "failed": finish(4, "boot_gate_failed", res["boot_gate_failures"])
checks = {"all_exact": res.get("exact") == [True] * S, "overlap_all_sessions": res.get("max_sessions_decoding_at_once") == S and (res.get("overlap_window_s") or 0) > 0,
          "experts_10240": res["min_expert_slots"] == EXPERTS, "no_pool_waits": res["pool_waits"] == [], "no_crash": not res["crash"], "no_session_errors": not res.get("session_errors")}
if tiered and not a.stats:   # production setting: no counters are logged; the engine's always-on overflow line must be absent
    checks.update({"no_overflow_line": "resolve overflowed" not in txt and "resolve overflow" not in txt, "no_basin_window_lines": "basin: window:" not in txt and "basin window:" not in txt,
                   "streaming_line_hot_lt_total": bool(res["boot"]["hot_cells"] and res["boot"]["hot_cells"] < res["boot"]["total_cells"])})
    if a.kv_ram_pool_mib > 0 or MIXED:
        checks.update({"ledger_reported": res["ledger"]["lines"] > 0, "ledger_committed_tokens": res["ledger"]["max_committed_tokens"] > 0, "ledger_admitted_all": res["ledger"]["max_admitted"] >= S})
    else:
        checks["host_pinned_engine_matches_formula"] = res["boot"]["host_pinned_kv_gib_engine"] is not None and abs(res["boot"]["host_pinned_kv_gib_engine"] * S - pre["host_pinned_kv_gib"]) <= 0.02 * S + 0.02
elif tiered:
    checks.update({"counters_reported": cn["states_reported"] >= S and cn["lookups"] > cn["misses"] > 0, "overflow_zero": cn["overflow_states"] == 0,
                   "streaming_line_hot_lt_total": bool(res["boot"]["hot_cells"] and res["boot"]["hot_cells"] < res["boot"]["total_cells"])})
    if a.kv_ram_pool_mib > 0 or MIXED:   # the pool backs on demand and ceilings differ: the engine's own ledger is the evidence, not the pinned-GiB line
        checks.update({"ledger_reported": res["ledger"]["lines"] > 0, "ledger_committed_tokens": res["ledger"]["max_committed_tokens"] > 0,
                       "ledger_admitted_all": res["ledger"]["max_admitted"] >= S})
    else:
        checks["host_pinned_engine_matches_formula"] = res["boot"]["host_pinned_kv_gib_engine"] is not None and abs(res["boot"]["host_pinned_kv_gib_engine"] * S - pre["host_pinned_kv_gib"]) <= 0.02 * S + 0.02
if a.expect_bypass:   # the engine's own decision line said it fits and the resident start says it is the bypass; nothing streamed
    checks.update({"bypass_line": bm is not None and int(bm.group(3)) >= int(bm.group(4)),
                   "nothing_streamed_after_bypass": bm is not None and "KV streaming:" not in after and STATE.search(after) is None,
                   "resident_check_kept": re.search(r"basin: bypass check: (\d+) of (\d+) cells fit beside every expert[^\n]*the resident start stays", after) is not None})
elif a.kv_resident > 0 and not a.force_tier:   # automatic decision expected to keep the tier
    # kept from the start, or bypassed and then undone by the resident start's own check: the start that served is the tiered one
    und = re.search(r"basin: bypass undone: the resident start found (\d+) of (\d+) cells fit beside every expert", txt)
    res["bypass_undone"] = und.group(0) if und else None
    last_res, last_tier = txt.rfind("basin: fully resident bypass:"), txt.rfind("basin: bypass undone:")
    checks.update({"decided_tier": (bool(dec) and "the tier stays on" in dec.group(5)) or (und is not None and int(und.group(1)) < int(und.group(2))),
                   "served_tiered": last_res < 0 or last_tier > last_res})
res["checks"] = checks
finish(0, "pass" if all(checks.values()) else "unsuccessful", [k for k, v in checks.items() if not v])

#!/usr/bin/env python3
"""LEVIATHAN LV-01C correctness matrix for BASIN (NVFP4 K/V in pinned host RAM, bounded GPU hot set), inside a gpuq job.
For every case the SAME request flow runs against (a) a resident server (--kv nvfp4, no --kv-resident) and (b) a tiered server
(--kv nvfp4 --kv-resident N), same engine, same pack, greedy, fresh servers per case and variant. Servers are stopped with SIGINT so the engine
logs every state's device counters (basin: kv stream (new sequence|release) ...); the grader reads
  - the response bytes (sha256 of the full text, completion/prompt token counts, finish_reason, cached tokens),
  - the engine's own lines (HOME/.cache/basalt/*/engine.log): 'KV streaming: N of M cells', per-state counters, per-window 'accepted' lines,
    batch-window lines, cancel lines, pin-failure lines.
Nothing is graded from file names or substrings of prompts. A case passes only if every check passes; a crash/exception in a case fails that case.
Modes: native (--spec 0) and dflash (--spec 8 --drafter dflash2). Cases that need drafts (forced rejection, partial acceptance) are recorded as
not_applicable in native mode and counted as such in the verdict (the DFlash job must pass them)."""
import argparse, concurrent.futures as cf, hashlib, json, os, pathlib, random, re, shlex, signal, socket, subprocess, sys, time, traceback, urllib.error, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "crown")); import identity_guard as _guard
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--prof", default="")
ap.add_argument("--out", required=True); ap.add_argument("--mode", choices=["native", "dflash"], required=True); ap.add_argument("--port", type=int, default=18521)
ap.add_argument("--kv", default="nvfp4", choices=["nvfp4", "k8v5", "int8"], help="CROWN K8V5: the KV format of both variants (the engine's fmt= name)")
ap.add_argument("--cases", default="all"); ap.add_argument("--scale", type=float, default=1.0, help="scale the long prompt sizes (debug only; the job uses 1.0)")
# CROWN CR-07: the tiered servers' host K/V from a shared pool (--kv-ram-pool-mib); 0 runs LV-01's whole pinning. The pool cases c16..c20 need it.
ap.add_argument("--pool-mib", type=int, default=0); ap.add_argument("--tier-env", default="", help="KEY=VAL,... for every tiered server (e.g. BASALT_QWEN4_KV_HOST_BACKEND=pinned)")
a = ap.parse_args(); OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"
TIER_ENV = dict(kv.split("=", 1) for kv in a.tier_env.split(",") if "=" in kv)
SPEC = ["--spec", "8", "--drafter", "dflash2"] if a.mode == "dflash" else ["--spec", "0"]
EOS = "248046,248044"
# ---------------------------------------------------------------- prompts
def code(n, tag, seed):
    r = random.Random(seed); L = [f"# module {tag}: generated source, do not edit"]
    for i in range(n):
        L.append(f"def fn_{tag}_{i}(x, y={r.randrange(100)}):\n    z = (x * {r.randrange(1, 97)} + y) % {r.randrange(1, 10**6) | 1}\n    return z ^ {r.randrange(10**6, 10**7)}  # {r.choice(['alpha','beta','gamma','delta'])}")
    return "\n".join(L)
def const_of(n, tag, seed, k):
    r = random.Random(seed); v = None
    for i in range(n):
        r.randrange(100); r.randrange(1, 97); r.randrange(1, 10**6); v_i = r.randrange(10**6, 10**7); r.choice([0, 1, 2, 3])
        if i == k: v = v_i
    return v
def question(tag, k): return f"\n\nQuestion: in the source above, quote the full definition of fn_{tag}_{k}, state which constant it XORs with before returning, and explain step by step what it computes for x=3."
def prompt(n, tag, seed, pad=0, q=None):
    k = n // 2 if q is None else q
    return code(n, tag, seed) + question(tag, k) + " ok" * pad
def msg(content): return [{"role": "user", "content": content}]
# ---------------------------------------------------------------- client
def post(path, body, timeout=14400):
    r = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return urllib.request.urlopen(r, timeout=timeout)
def count(content):
    return json.load(post("/v1/messages/count_tokens", {"model": "x", "max_tokens": 1, "messages": msg(content)}))["input_tokens"]
def chat(messages, max_tokens=160, bias=False):
    body = {"messages": messages, "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": False}
    if bias: body["logit_bias"] = {"248046": -100, "248044": -100}
    t0 = time.time()
    try:
        d = json.load(post("/v1/chat/completions", body))
    except urllib.error.HTTPError as e:
        return {"error": True, "status": e.code, "body": e.read().decode(errors="replace")[:300], "wall_s": round(time.time() - t0, 2)}
    c = d["choices"][0]; m = c["message"]; t = m.get("content") or ""; u = d.get("usage", {})
    return {"text": t, "sha": hashlib.sha256(t.encode()).hexdigest(), "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
            "finish_reason": c.get("finish_reason"), "cached": (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0), "wall_s": round(time.time() - t0, 2)}
def cancel_after(messages, events=10):
    sk = socket.create_connection(("127.0.0.1", a.port)); body = json.dumps({"messages": messages, "temperature": 0, "max_tokens": 3000, "reasoning_effort": "none", "stream": True}).encode()
    sk.sendall(b"POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
    got = b""; t0 = time.time()
    while got.count(b"data:") < events and time.time() - t0 < 3600:
        ch = sk.recv(4096)
        if not ch: break
        got += ch
    sk.close(); time.sleep(2)
    return {"events": got.count(b"data:")}
CAL = {}
def fit(target, tag, seed, per=None):
    """number of functions so the chat prompt has about `target` tokens (engine's count_tokens), cached per (target, tag) across servers"""
    key = f"{target}/{tag}"
    cp = OUT / "calib.json"
    if cp.exists(): CAL.update(json.loads(cp.read_text()))
    if key in CAL: return CAL[key]
    n0 = 400; c0 = count(prompt(n0, tag, seed)); tpf = (c0 - 60) / n0; n = max(8, int((target - 60) / tpf))
    for _ in range(4):
        c = count(prompt(n, tag, seed))
        if abs(c - target) <= max(40, target // 200): break
        n = max(8, int(n * (target - 60) / max(1, c - 60)))
    CAL[key] = [n, c]; cp.write_text(json.dumps(CAL)); return CAL[key]
def exact(n, tag, seed, tokens):
    """a prompt of n functions padded with ' ok' words to exactly `tokens` tokens by the engine's count"""
    pad = 0; c = count(prompt(n, tag, seed))
    for _ in range(6):
        if c == tokens: break
        pad = max(0, pad + tokens - c); c = count(prompt(n, tag, seed, pad))
    return pad, c
# ---------------------------------------------------------------- servers
class Server:
    def __init__(self, tag, cfg, tiered, env=None, expect_exit=False):
        self.d = OUT / tag; self.d.mkdir(parents=True, exist_ok=True); (self.d / "home").mkdir(exist_ok=True)
        cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(cfg["ctx"]), "--max-running", str(cfg["running"]),
               "--kv", a.kv, "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--prompt-cache", "2", "--conversation-cache-mib", "1024",
               "--eos-ids", EOS, "--prefill", "16384"] + SPEC + (["--expert-profile", a.prof] if a.prof else [])
        if tiered: cmd += ["--kv-resident", str(cfg["resident"])]
        pool = cfg.get("pool_mib", a.pool_mib)
        if tiered and pool > 0: cmd += ["--kv-ram-pool-mib", str(pool)]
        cmd += cfg.get("extra", [])
        e = dict(os.environ, HOME=str(self.d / "home"), BASALT_QWEN4_BASIN_STATS="1")
        if tiered: e.update(TIER_ENV)
        if tiered: e["BASALT_QWEN4_BASIN_FORCE_TIER"] = "1"   # the cases test the tier itself; c15 sets it to "" (the automatic bypass decides)
        e.update(env or {})
        if e.get("BASALT_QWEN4_BASIN_FORCE_TIER") == "": e.pop("BASALT_QWEN4_BASIN_FORCE_TIER")
        (self.d / "cmd.txt").write_text(" ".join(shlex.quote(x) for x in cmd) + "\nenv " + json.dumps(env or {}) + "\n")
        self.f = open(self.d / "server.out", "w")
        self.p = subprocess.Popen(cmd, stdout=self.f, stderr=subprocess.STDOUT, env=e, start_new_session=True)
        self.rc = None; self.up = False; self.tiered = tiered; self.n = cfg["running"]; t0 = time.monotonic()
        while time.monotonic() - t0 < 2400:
            if self.p.poll() is not None: self.rc = self.p.returncode; self.f.close(); return
            try:
                if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": self.up = True; return
            except Exception: pass
            time.sleep(0.5)
        self.stop()
    def flush(self):
        """one short request per slot at once: each slot's previous sequence logs its device counters (basin: kv stream (new sequence)) before its map resets"""
        try:
            with cf.ThreadPoolExecutor(self.n) as ex: list(ex.map(lambda i: chat(msg(f"Flush {i}: say hello."), 4), range(self.n)))
        except Exception: pass
    def stop(self):
        if self.up and self.tiered and self.p.poll() is None: self.flush(); self.up = False
        for s, w in ((signal.SIGINT, 180), (signal.SIGTERM, 60), (signal.SIGKILL, 60)):
            try: os.killpg(self.p.pid, s)
            except ProcessLookupError: break
            try: self.p.wait(timeout=w); break
            except subprocess.TimeoutExpired: continue
        self.rc = self.p.returncode
        if not self.f.closed: self.f.close()
    def log(self):
        return (self.d / "server.out").read_text(errors="replace") + "".join(p.read_text(errors="replace") for p in sorted((self.d / "home").glob(".cache/basalt/*/engine.log")))
CRASH = re.compile(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access|CUDA error|terminate called")
STATE = re.compile(r"basin: kv stream \((new sequence|release)\) fmt=" + re.escape(a.kv) + r" slots=(\d+) calls=(\d+) lookups=(\d+) misses=(\d+) hits=(\d+) overflow=(\d+)")
def evidence(log, ctx):
    st = [dict(when=m[0], slots=int(m[1]), calls=int(m[2]), lookups=int(m[3]), misses=int(m[4]), hits=int(m[5]), overflow=int(m[6])) for m in STATE.findall(log)]
    sl = re.search(r"KV streaming: (\d+) of (\d+) cells per QSA layer in VRAM, the K/V in ([\d.]+) GiB of pinned RAM", log)
    win = [(int(x), int(y)) for x, y in re.findall(r"basalt basin: window: T=(\d+) accepted=(\d+)", log)]
    ev = {"stream_line": sl.group(0) if sl else None, "hot_cells": int(sl.group(1)) if sl else None, "total_cells": int(sl.group(2)) if sl else None,
          "states_reported": len(st), "calls": sum(s["calls"] for s in st), "lookups": sum(s["lookups"] for s in st), "misses": sum(s["misses"] for s in st),
          "overflow_states": sum(1 for s in st if s["overflow"]), "slots_per_state": sorted({s["slots"] for s in st}),
          "states_with_capacity_misses": sum(1 for s in st if s["misses"] > s["slots"]), "states_with_calls": sum(1 for s in st if s["calls"] > 0),
          "new_sequence_lines": sum(1 for s in st if s["when"] == "new sequence"), "crash": bool(CRASH.search(log)),
          "windows": len(win), "win_rejected_all": sum(1 for t, x in win if t > 1 and x == 0), "win_partial": sum(1 for t, x in win if t > 1 and 0 < x < t - 1),
          "win_full": sum(1 for t, x in win if t > 1 and x == t - 1), "win_max_accepted": max([x for t, x in win] or [0]), "win_offered": sum(t - 1 for t, x in win), "win_accepted": sum(x for t, x in win),
          "batch_stream_line": re.search(r"batch windows of up to \d+ sequences [^\n]*the slots' K/V streamed from RAM", log) is not None, "turns_notice": "take turns" in log,
          "captured_rows": sorted({int(x) for x in re.findall(r"captured the batch window for (\d+) rows", log)}), "cancelled_lines": log.count("end=cancelled"),
          "host_backs": len(re.findall(r"host K/V: slot \d+ backs \d+ cells", log)), "host_gives": len(re.findall(r"host K/V: slot \d+ gives back", log)),
          "host_short": len(re.findall(r"host K/V: slot \d+ cannot back", log)), "host_regrow": host_regrow(log),
          "share_lines": len(SHARE.findall(log)), "share_chunks": sum(int(x[5]) for x in SHARE.findall(log)), "share_positions": [int(x[1]) for x in SHARE.findall(log)],
          "respell_lines": len(RESPELL.findall(log)), "respell_max_past": max([int(x[4]) for x in RESPELL.findall(log)] or [0]),
          "ledger_boot_mib": ledger_boot(log), "pool_last_mib": pool_last(log),
          "pool_line": (re.search(r"host K/V pool: [^\n]*", log) or [None])[0], "slot_ctx_line": (re.search(r"slots: per-slot contexts [^\n]*", log) or [None])[0],
          "resets_after": [resets_after(log, i) for i in range(1, 8)], "cancelled_request": cancelled_index(log), "bypass": bypass_evidence(log), "restore_lines": [l[:200] for l in log.splitlines() if re.search(r"park|restor", l, re.I) and "cache" in l.lower()][:6]}
    if ev["hot_cells"] is not None: ev["hot_lt_total"] = ev["hot_cells"] < ev["total_cells"]
    return ev
SHARE = re.compile(r"host K/V share: slot (\d+) reuses (\d+) positions of slot (\d+)'s checkpoint: (\d+) of (\d+) layers shared, (\d+) chunk mappings without a copy, ([\d.]+) MiB of boundary copied")
RESPELL = re.compile(r"prompt kept the ids of ([^\n]*?) from token (\d+) on: the same bytes in other pieces \(([+-]\d+) tokens; (\d+) held ids, (\d+) of them past the first difference\)")
def ledger_boot(log):
    """the pool's committed host MiB at the engine's first ledger line (the start: one base chunk per range)"""
    m = re.search(r"KV ledger: [^\n]*?host ([\d.]+) MiB committed", log)
    return float(m.group(1)) if m else None
def pool_last(log):
    """the pool's committed MiB at the engine's last host K/V line that says it (backs / gives back)"""
    v = re.findall(r"host K/V: slot \d+ (?:backs|gives back)[^\n]*?pool ([\d.]+) of [\d.]+ MiB committed", log)
    return float(v[-1]) if v else None
def host_regrow(log):
    """the engine's own host K/V lines in order: a 'backs' after a 'gives back' (grow, shrink, grow again)"""
    gave = False
    for l in log.splitlines():
        if re.search(r"host K/V: slot \d+ gives back", l): gave = True
        elif gave and re.search(r"host K/V: slot \d+ backs \d+ cells", l): return True
    return False
def seq_events(log):
    """the engine's own ordered lines: one 'done' per finished request ('basalt serve: prompt ... generated ...', '(cancelled)' when it was) and one
    'reset' per streamed state's 'basin: kv stream (new sequence)' counter line, which the engine logs when a slot's map is reset for the NEXT sequence"""
    out = []
    for l in log.splitlines():
        if "basalt serve: prompt" in l and " generated " in l: out.append(("done", "(cancelled)" in l, 0))
        else:
            m = STATE.search(l)
            if m and m.group(1) == "new sequence": out.append(("reset", False, int(m.group(3))))
            elif "basalt serve: conversation cache: restored" in l: out.append(("restore", False, 0))
    return out
def resets_after(log, i):
    """what the engine logged between finished request i (1-based) and finished request i+1, for the sequence request i left in its slot: `resets` = state
    resets that carry device counters (calls > 0; a fresh request resets the slot's map and logs them), `restores` = conversation-cache restores (the next request
    resumed a parked checkpoint instead). None if request i never finished."""
    dn = 0; n = None
    for kind, _, calls in seq_events(log):
        if kind == "done":
            dn += 1
            if dn == i + 1: break
            if dn == i: n = {"resets": 0, "restores": 0}
        elif n is not None and kind == "reset" and calls > 0: n["resets"] += 1
        elif n is not None and kind == "restore": n["restores"] += 1
    return n
def reset_n(ev, i): return (ev["resets_after"][i - 1] or {}).get("resets", 0)
def start_n(ev, i): r = ev["resets_after"][i - 1] or {}; return r.get("resets", 0) + r.get("restores", 0)
def cancelled_index(log):
    dn = 0
    for kind, canc, _ in seq_events(log):
        if kind == "done":
            dn += 1
            if canc: return dn
    return None
def bypass_evidence(log):
    """the resident start's own bypass line (it carries the engine's decision: sessions, extra GiB, expert slots) and what the
    engine logged after it: a bypassed start streams nothing (no 'KV streaming' line, no counter lines after the bypass line)"""
    i = log.rfind("basin: fully resident bypass:")
    if i < 0: return {"line": None}
    m = re.search(r"basin: fully resident bypass: (\d+) sessions resident take ([\d.]+) GiB more VRAM -> (\d+) of (\d+) expert slots", log[i:]); after = log[i:]
    return {"line": m.group(0) if m else None, "slots": int(m.group(3)) if m else None, "experts": int(m.group(4)) if m else None,
            "stream_after": "KV streaming:" in after, "counters_after": STATE.search(after) is not None}
def hitpct(ev): return round(100.0 * (ev["lookups"] - ev["misses"]) / ev["lookups"], 2) if ev["lookups"] else None
# ---------------------------------------------------------------- case flows (each returns {record_name: response})
def f_long(ntok, tag, seed):
    def run():
        n, c = fit(ntok, tag, seed); return {"long": chat(msg(prompt(n, tag, seed)), 160), "n_fn": n}
    return run
def f_spec(ntok):
    def run():
        n, c = fit(ntok, "spec", 11); return {"decode": chat(msg(prompt(n, "spec", 11)), 400)}
    return run
def f_snapshot():
    n, c = fit(int(36000 * a.scale), "snapX", 21); recs = {}
    X1 = msg(prompt(n, "snapX", 21)); recs["X1"] = chat(X1, 200)
    for i in range(3):
        m, _ = fit(int(26000 * a.scale), f"snapO{i}", 30 + i); recs[f"O{i}"] = chat(msg(prompt(m, f"snapO{i}", 30 + i)), 64)
    X2 = X1 + [{"role": "assistant", "content": recs["X1"]["text"]}, {"role": "user", "content": "Now restate that number and then the number for fn_snapX_3."}]
    recs["X2"] = chat(X2, 120); return recs
def f_prefix():
    n, c = fit(int(60000 * a.scale), "pre", 41); recs = {}
    base = code(n, "pre", 41)
    recs["Q1"] = chat(msg(base + question("pre", 5)), 100)
    recs["Q2"] = chat(msg(base + question("pre", n - 3)), 100)
    recs["Q1b"] = chat(msg(base + question("pre", 5)), 100); return recs
def f_cancel():
    n, c = fit(int(40000 * a.scale), "can", 51); recs = {}
    base = code(n, "can", 51)
    recs["cancel"] = cancel_after(msg(base + "\n\nWrite a 2000-word essay about rivers, ignoring the source."), 10)
    recs["after"] = chat(msg(base + question("can", 7)), 120)
    recs["after2"] = chat(msg(base + question("can", n - 7)), 120); return recs
def f_slot():
    n, c = fit(int(30000 * a.scale), "slotA", 61); recs = {}
    tokens = max(c, count(prompt(n, "slotB", 62)))
    padA, cA = exact(n, "slotA", 61, tokens); padB, cB = exact(n, "slotB", 62, tokens)
    A = msg(prompt(n, "slotA", 61, padA)); B = msg(prompt(n, "slotB", 62, padB))
    recs["A"] = chat(A, 100); recs["B"] = chat(B, 100); recs["A2"] = chat(A, 100); recs["B2"] = chat(B, 100)
    recs["_consts"] = {"A": str(const_of(n, "slotA", 61, n // 2)), "B": str(const_of(n, "slotB", 62, n // 2)), "counts": [cA, cB]}; return recs
def f_exhaust(ctx):
    def run():
        recs = {}
        P = ctx - 3000; tail = "\nInstruction: ignore the source. Count upward from 1, one number per line, nothing else, and keep counting without ever stopping or summarising"
        mk = lambda n: "Source:\n" + code(n, "ex", 71) + tail
        tpf = (count(mk(200)) - count(mk(0))) / 200.0
        n = max(8, int((P - count(mk(0))) / tpf))
        while count(mk(n)) > P and n > 8: n -= 4
        # the serve layer refuses a request whose prompt + max_tokens exceeds the context and says how many tokens fit: ask for exactly that many
        probe = chat(msg(mk(n)), 100000)
        m = re.search(r"at most (\d+) here", probe.get("body", "")); room = int(m.group(1)) if m else 0
        recs["E1_probe"] = {"status": probe.get("status"), "room": room}
        recs["E1"] = chat(msg(mk(n)), room) if room > 0 else probe
        recs["E2"] = chat(msg(code(int(ctx * 1.1 / tpf), "ex2", 72)), 50)   # prompt beyond max-context: the engine's own refusal
        recs["E3"] = chat(msg("Say hello in one short sentence."), 24); return recs
    return run
def f_concurrent():
    ps = []
    for i in range(4):
        n, c = fit(int(30000 * a.scale), f"cc{i}", 80 + i); ps.append(msg(prompt(n, f"cc{i}", 80 + i)))
    return ps
def f_stale():
    n, c = fit(int(34000 * a.scale), "stA", 91); recs = {}
    A1 = msg(prompt(n, "stA", 91)); recs["A1"] = chat(A1, 120)
    for i in range(2):
        m, _ = fit(int(24000 * a.scale), f"stC{i}", 95 + i); recs[f"C{i}"] = chat(msg(prompt(m, f"stC{i}", 95 + i)), 48)
    A2 = A1 + [{"role": "assistant", "content": recs["A1"]["text"]}, {"role": "user", "content": "Repeat that number, then give the number for fn_stA_2."}]
    recs["A2"] = chat(A2, 80)
    tokens = recs["A2"]["prompt_tokens"]
    # B: a different prefix with the same length as A2's prompt, on whichever slot A2 left behind
    nb = n
    while count(prompt(nb, "stB", 92)) > tokens: nb -= 1
    while count(prompt(nb + 1, "stB", 92)) <= tokens: nb += 1
    pad, cb = exact(nb, "stB", 92, tokens)
    recs["B"] = chat(msg(prompt(nb, "stB", 92, pad)), 80); recs["A3"] = chat(A2, 80); recs["_len"] = {"A2": tokens, "B": cb}; return recs
def f_stale_tail():
    """a SHORTER request after a LONGER one in the same slot (the host copy is not cleared on reset): any read past the new sequence's committed length would
    return the previous request's cells and differ from the resident server's bytes"""
    recs = {}; spec = [("L1", 36000, "stL", 101), ("S1", 12000, "stS", 102), ("T1", 2500, "stT", 103), ("L2", 30000, "stL2", 104)]
    for name, ntok, tag, seed in spec:
        n, c = fit(int(ntok * a.scale), tag, seed); recs[name] = chat(msg(prompt(n, tag, seed)), 200)
    recs["_consts"] = {"L": str(const_of(fit(int(36000 * a.scale), "stL", 101)[0], "stL", 101, fit(int(36000 * a.scale), "stL", 101)[0] // 2)),
                       "S": str(const_of(fit(int(12000 * a.scale), "stS", 102)[0], "stS", 102, fit(int(12000 * a.scale), "stS", 102)[0] // 2)),
                       "T": str(const_of(fit(int(2500 * a.scale), "stT", 103)[0], "stT", 103, fit(int(2500 * a.scale), "stT", 103)[0] // 2))}
    return recs
def f_growth():
    """CROWN c16: one slot, no prompt cache: a long, a short and a longer fresh prompt; the pool grows, gives back when the slot lets go, grows again"""
    recs = {}
    for name, ntok, tag, seed in (("L1", 30000, "grL", 111), ("S1", 3000, "grS", 112), ("L2", 36000, "grL2", 113)):
        n, c = fit(int(ntok * a.scale), tag, seed); recs[name] = chat(msg(prompt(n, tag, seed)), 160)
    return recs
def f_pool_exhaust():
    """CROWN c17: two 30K prompts at once on a pool that holds one: the second is refused room (waits) and must not hurt the first; then a short one"""
    ps = []
    for i in range(2):
        n, c = fit(int(30000 * a.scale), f"pex{i}", 121 + i); ps.append(msg(prompt(n, f"pex{i}", 121 + i)))
    with cf.ThreadPoolExecutor(2) as ex: rs = list(ex.map(lambda p: chat(p, 160), ps))
    return {"A": rs[0], "B": rs[1], "C": chat(msg("Say hello in one short sentence."), 24)}
def f_mixed():
    """CROWN c18: slots of 32K and 64K: two 40K prompts at once (only the 64K slot holds them: one waits) and a short one"""
    ps = []
    for i in range(2):
        n, c = fit(int(40000 * a.scale), f"mix{i}", 131 + i); ps.append(msg(prompt(n, f"mix{i}", 131 + i)))
    n, c = fit(int(4000 * a.scale), "mixS", 133); ps.append(msg(prompt(n, "mixS", 133)))
    with cf.ThreadPoolExecutor(3) as ex: rs = list(ex.map(lambda p: chat(p, 120), ps))
    return {"P0": rs[0], "P1": rs[1], "S": rs[2]}
def f_commit_fail():
    """CROWN c19: an injected host commit failure during a prompt, then the same prompt again and a different one"""
    n, c = fit(int(30000 * a.scale), "cf", 141); m, _ = fit(int(20000 * a.scale), "cf2", 142)
    return {"R1": chat(msg(prompt(n, "cf", 141)), 120), "R2": chat(msg(prompt(n, "cf", 141)), 120), "R3": chat(msg(prompt(m, "cf2", 142)), 120)}
def tokenize(text):
    return json.load(post("/tokenize", {"content": text, "add_special": False, "parse_special": False}))["tokens"]
def pieces_token():
    """a token id whose repetition the tokenizer cuts into other pieces than the model writes it (a reply resubmitted respells)"""
    for ch in ("a", "e", "o", "x", "="):
        ids = tokenize(ch)
        if len(ids) == 1 and len(tokenize(ch * 40)) < 40: return ids[0], ch
    return None, None
def chat_bias(messages, max_tokens, bias):
    body = {"messages": messages, "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": False, "logit_bias": bias}
    t0 = time.time()
    try: d = json.load(post("/v1/chat/completions", body))
    except urllib.error.HTTPError as e: return {"error": True, "status": e.code, "body": e.read().decode(errors="replace")[:300], "wall_s": round(time.time() - t0, 2)}
    c = d["choices"][0]; t = c["message"].get("content") or ""; u = d.get("usage", {})
    return {"text": t, "sha": hashlib.sha256(t.encode()).hexdigest(), "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
            "finish_reason": c.get("finish_reason"), "cached": (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0), "wall_s": round(time.time() - t0, 2)}
def f_respell_long():
    """CROWN c21: a reply the model wrote in forced single pieces, resubmitted (the tokenizer cuts it differently), then a history past 131,072
    tokens, then a turn that continues it: the engine walks every held id past the first difference (no 131,072 cap)"""
    recs = {}
    # the server refuses logit_bias beside slots, so the model writes these as it does: strings a tokenizer cuts differently than a model emits
    # them (hex, long runs); the client sends each reply back and the engine respells those that were cut in other pieces
    asks = ["Copy this string exactly, nothing else: 7f3a9c1e5b2d8046a1c3e5f7b9d1f3a5c7e9b1d3f5a7c9e1b3d5f7a9c1e3b5d",
            "Reply with the equals sign repeated forty times and nothing else.",
            "Reply with the letter a repeated forty times and nothing else.",
            "Copy this string exactly, nothing else: QmFzYWx0LUNST1dOLXByZWZpeC1yZXVzZS14OXo4eTd3NnY1dTR0M3MycjFxMHA="]
    m0 = []; recs["_retok"] = []
    for k, q in enumerate(asks):
        m0 = m0 + [{"role": "user", "content": q}]
        r = chat(m0, 64); recs[f"R0_{k}"] = r
        recs["_retok"].append([len(tokenize(r["text"])) if r.get("text") else 0, r.get("completion_tokens")])
        m0 = m0 + [{"role": "assistant", "content": r.get("text", "")}]
    recs["R0"] = recs["R0_0"]
    n, c = fit(int(140000 * a.scale), "rsp", 161)
    m1 = m0 + [{"role": "user", "content": prompt(n, "rsp", 161)}]
    recs["R1"] = chat(m1, 96)
    m2 = m1 + [{"role": "assistant", "content": recs["R1"]["text"]}, {"role": "user", "content": "Without looking anything up: what was my very first message? One line."}]
    recs["R2"] = chat(m2, 64)
    m3 = m2 + [{"role": "assistant", "content": recs["R2"]["text"]}, {"role": "user", "content": "Thanks. State the constant fn_rsp_3 XORs with."}]
    recs["R3"] = chat(m3, 64)
    return recs
def flush_short(n=2):
    """short requests on every slot at once: each slot's conversation leaves it, and the host chunks past its first go back to the pool"""
    with cf.ThreadPoolExecutor(n) as ex: return list(ex.map(lambda i: chat(msg(f"Flush {i}: say hello."), 4), range(n)))
def f_fork_cow(cancel_one=False):
    """CROWN c22 / c24: a parent turn, then two forks of it at once (the history to the turn end plus a new user message each; one lands in
    the other slot and copies the first's checkpoint: shared host chunks), then the parent goes on; both forks gone, short requests flush the slots"""
    def run():
        recs = {}
        n, c = fit(int(20000 * a.scale), "frk", 171)
        base = code(n, "frk", 171)
        m1 = msg(base + question("frk", 3)); recs["T1"] = chat(m1, 96)
        hist = m1 + [{"role": "assistant", "content": recs["T1"]["text"]}]
        u1 = hist + [{"role": "user", "content": "New question: what does fn_frk_9 XOR with?"}]
        u2 = hist + [{"role": "user", "content": "New question: how many functions take a default y?"}]
        # the two forks overlap: the first one admitted decodes a long answer (it holds slot 0 and the live conversation), the second arrives
        # 0.3 s later, lands in slot 1 and copies slot 0's turn checkpoint - the host chunks it shares. The order is fixed in both servers
        # (where a fork resumes decides its greedy text). r6: a 26-token first fork ended before the second came, nothing overlapped.
        long_q = hist + [{"role": "user", "content": "New question: write out, verbatim and in order, the definitions of fn_frk_0 through fn_frk_30."}]
        late = lambda f, *x: (time.sleep(0.3), f(*x))[1]
        if cancel_one:
            with cf.ThreadPoolExecutor(2) as ex:
                f2 = ex.submit(chat, long_q, 600); f1 = ex.submit(late, cancel_after, u1, 3)
                recs["F2"] = f2.result(); recs["F1_cancel"] = f1.result()
            recs["F1"] = chat(u1, 96)
        else:
            with cf.ThreadPoolExecutor(2) as ex:
                f1 = ex.submit(chat, long_q, 600); f2 = ex.submit(late, chat, u2, 96)
                recs["F1"] = f1.result(); recs["F2"] = f2.result()
        recs["P2"] = chat(hist + [{"role": "user", "content": "Parent turn: repeat the definition of fn_frk_5."}], 96)
        recs["_flush"] = [r.get("text", "")[:20] for r in flush_short(2)]
        return recs
    return run
PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
PNG2 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
def img_msg(text, png): return [{"role": "user", "content": [{"type": "text", "text": text}, {"type": "image_url", "image_url": {"url": "data:image/png;base64," + png}}]}]
def f_incompatible_key():
    """CROWN c23: the same text before the picture with another picture (another image key): what is before the picture may be reused, nothing past it,
    and the same picture again is reused whole. A pack without vision refuses the picture: recorded, the case is not applicable"""
    recs = {}; n, c = fit(int(12000 * a.scale), "ink", 181); base = code(n, "ink", 181)
    recs["I1"] = chat(img_msg(base + question("ink", 2), PNG), 48)
    if recs["I1"].get("error"): recs["_novision"] = {"status": recs["I1"].get("status"), "body": recs["I1"].get("body")}; return recs
    recs["I2"] = chat(img_msg(base + question("ink", 2), PNG2), 48)
    recs["I3"] = chat(img_msg(base + question("ink", 2), PNG), 48)
    recs["_text_tokens"] = count(base)
    return recs
# ---------------------------------------------------------------- generic comparison
def same(r, t):
    """identity needs two complete requests (identity_guard): an equal error pair, a cancelled or zero-token pair is a failure, not a match"""
    if not (_guard.complete(r) and _guard.complete(t)): return False
    return all(r.get(k) == t.get(k) for k in ("sha", "completion_tokens", "prompt_tokens", "finish_reason")) and bool(r.get("text", "").strip())
def compare(res, tier, names=None):
    out = {}
    for k in (names or [k for k in res if not k.startswith("_") and isinstance(res[k], dict) and ("sha" in res[k] or res[k].get("error"))]):
        out[k] = same(res[k], tier[k]) if k in tier else False
    return out
# ---------------------------------------------------------------- the cases
def case_spec(name, cfg, flow, checks, variants=None, modes=("native", "dflash"), tier_env=None, ref_env=None, group=None, concurrent_tier=False):
    return dict(name=name, cfg=cfg, flow=flow, checks=checks, variants=variants or [("tiered", tier_env or {})], modes=modes, ref_env=ref_env or {}, group=group, conc=concurrent_tier)
def chk_tier(res, tier, ev, extra=None):
    """the tiered path really ran: counters from the engine's per-state lines, hot set smaller than the context"""
    return {"stream_line": ev["stream_line"] is not None, "hot_lt_total": ev.get("hot_lt_total", False), "misses_gt_0": ev["misses"] > 0, "lookups_gt_misses": ev["lookups"] > ev["misses"],
            "no_overflow": ev["overflow_states"] == 0, "no_crash": not ev["crash"]}
CASES = []
CASES.append(case_spec("c11_hostalloc", {"ctx": 65536, "running": 2, "resident": 20480}, None, None))
CASES.append(case_spec("c13_bypass", {"ctx": 16384, "running": 1, "resident": 20480}, f_long(9000, "byp", 5), None))
CASES.append(case_spec("c01a_identity_100k", {"ctx": 262144, "running": 1, "resident": 40960}, f_long(int(100000 * a.scale), "id100", 1), None))
CASES.append(case_spec("c04_snapshot", {"ctx": 65536, "running": 2, "resident": 20480}, f_snapshot, None))
CASES.append(case_spec("c05_prefix", {"ctx": 65536, "running": 1, "resident": 20480}, f_prefix, None))
CASES.append(case_spec("c06_cancel", {"ctx": 65536, "running": 1, "resident": 20480}, f_cancel, None))
CASES.append(case_spec("c07_slot_reuse", {"ctx": 65536, "running": 1, "resident": 20480}, f_slot, None))
CASES.append(case_spec("c08_exhaustion", {"ctx": 65536, "running": 1, "resident": 20480}, f_exhaust(65536), None))
CASES.append(case_spec("c09_concurrent", {"ctx": 65536, "running": 4, "resident": 20480}, f_concurrent, None, concurrent_tier=True))
CASES.append(case_spec("c12_stale_ownership", {"ctx": 65536, "running": 2, "resident": 20480}, f_stale, None))
CASES.append(case_spec("c14_stale_tail", {"ctx": 65536, "running": 1, "resident": 20480}, f_stale_tail, None))
CASES.append(case_spec("c15_auto_bypass", {"ctx": 65536, "running": 2, "resident": 20480}, f_long(int(30000 * a.scale), "abyp", 6), None,
                       variants=[("tiered_auto", {"BASALT_QWEN4_BASIN_FORCE_TIER": ""})]))
CASES.append(case_spec("c02_forced_rejection", {"ctx": 65536, "running": 1, "resident": 20480}, f_spec(int(48000 * a.scale)), None, modes=("dflash",),
                       variants=[("tiered_cap0", {"BASALT_QWEN4_BASIN_ACCEPT_CAP": "0"})]))
CASES.append(case_spec("c03_partial_accept", {"ctx": 65536, "running": 1, "resident": 20480}, f_spec(int(48000 * a.scale)), None, modes=("dflash",),
                       variants=[("tiered_cap3", {"BASALT_QWEN4_BASIN_ACCEPT_CAP": "3"}), ("tiered_natural", {})]))
CASES.append(case_spec("c01b_identity_250k", {"ctx": 262144, "running": 1, "resident": 40960}, f_long(int(245000 * a.scale), "id250", 2), None, group="long250"))
CASES.append(case_spec("c10_eviction_250k", {"ctx": 262144, "running": 1, "resident": 20480}, f_long(int(245000 * a.scale), "id250", 2), None, group="long250"))
# CROWN CR-07 pool cases (need --pool-mib > 0; not_applicable otherwise)
POOL = {"c16_pool_growth", "c17_pool_exhaustion", "c18_mixed_ceilings", "c19_commit_fail", "c20_rollback_boundary"}
CASES.append(case_spec("c16_pool_growth", {"ctx": 65536, "running": 1, "resident": 20480, "extra": ["--prompt-cache", "0"]}, f_growth, None))
# the pool holds one 30K prompt but not two: 320 MiB at NVFP4's 5,760 B/token (10 layers), the same ratio for the wider formats
KV_TOKEN_BYTES = {"nvfp4": 5760, "k8v5": 9280, "int8": 10560}
CASES.append(case_spec("c17_pool_exhaustion", {"ctx": 65536, "running": 2, "resident": 20480, "pool_mib": round(320 * KV_TOKEN_BYTES[a.kv] / 5760)}, f_pool_exhaust, None))
CASES.append(case_spec("c18_mixed_ceilings", {"ctx": 65536, "running": 2, "resident": 20480, "extra": ["--slot-contexts", "32768x1,65536x1"]}, f_mixed, None))
CASES.append(case_spec("c19_commit_fail", {"ctx": 65536, "running": 1, "resident": 20480}, f_commit_fail, None,
                       variants=[("tiered_fail80", {"BASALT_QWEN4_BASIN_FAIL_HOSTCOMMIT": "80"})]))
CASES.append(case_spec("c20_rollback_boundary", {"ctx": 65536, "running": 1, "resident": 20480}, f_spec(int(7000 * a.scale)), None, modes=("dflash",),
                       variants=[("tiered_cap0", {"BASALT_QWEN4_BASIN_ACCEPT_CAP": "0"}), ("tiered_natural", {})]))
# CROWN CR-08 prefix-reuse cases: with the pool (the shared chunks are its); not_applicable without --pool-mib, so the lv01-equivalent pool0 runs stay what they were
POOL |= {"c21_respell_long", "c22_fork_cow", "c23_incompatible_key", "c24_cancel_during_share", "c25_parked_reuse_pool"}
CASES.append(case_spec("c21_respell_long", {"ctx": 262144, "running": 1, "resident": 40960}, f_respell_long, None))
CASES.append(case_spec("c22_fork_cow", {"ctx": 65536, "running": 2, "resident": 20480}, f_fork_cow(False), None))
CASES.append(case_spec("c23_incompatible_key", {"ctx": 65536, "running": 1, "resident": 20480}, f_incompatible_key, None))
CASES.append(case_spec("c24_cancel_during_share", {"ctx": 65536, "running": 2, "resident": 20480}, f_fork_cow(True), None))
CASES.append(case_spec("c25_parked_reuse_pool", {"ctx": 65536, "running": 2, "resident": 20480}, f_snapshot, None))
# resident vs tiered byte identity at 1x64K and 4x256K (explicit --cases only)
EXPLICIT = {"i01_identity_1x64k", "i02_identity_4x256k"}
def f_conc4(ntok):
    def run():
        ps = []
        for i in range(4):
            n, c = fit(int(ntok * a.scale), f"i4{i}", 150 + i); ps.append(msg(prompt(n, f"i4{i}", 150 + i)))
        with cf.ThreadPoolExecutor(4) as ex: rs = list(ex.map(lambda p: chat(p, 160), ps))
        return {f"p{i}": r for i, r in enumerate(rs)}
    return run
CASES.append(case_spec("i01_identity_1x64k", {"ctx": 65536, "running": 1, "resident": 20480}, f_long(int(60000 * a.scale), "i64", 7), None))
CASES.append(case_spec("i02_identity_4x256k", {"ctx": 262144, "running": 4, "resident": 20480}, f_conc4(200000), None))
def case_checks(c, ref, vname, tier, ev, rev):
    n = c["name"]; k = chk_tier(ref, tier, ev)
    ident = compare(ref, tier); k.update({f"same_{x}": v for x, v in ident.items()})
    ids = [x for x in tier if not x.startswith("_") and isinstance(tier[x], dict) and "sha" in tier[x]]
    k["nonempty"] = all(tier[x].get("text", "").strip() for x in ids) and len(ids) > 0
    if n.startswith("c01") or n.startswith("c10"):
        k["prompt_exceeds_hot_set"] = tier["long"]["prompt_tokens"] > (ev["hot_cells"] or 0)
    if n.startswith("c10"):
        k["evictions_under_pressure"] = ev["states_with_capacity_misses"] > 0 and ev["states_with_capacity_misses"] == ev["states_with_calls"] and (hitpct(ev) or 100) < 100
    if n == "c02_forced_rejection":
        k["windows_seen"] = ev["windows"] >= 10 and ev["win_offered"] > 0
        k["every_draft_rejected"] = ev["win_accepted"] == 0 and ev["win_rejected_all"] == ev["windows"] > 0
        k["resident_natural_accepts"] = rev["win_accepted"] > 0   # the resident reference ran WITHOUT the cap: drafts did match there
    if n == "c03_partial_accept":
        k["partial_windows"] = ev["win_partial"] > 0 and ev["windows"] > 0
        if vname == "tiered_cap3": k["cap_respected"] = ev["win_max_accepted"] <= 3 and ev["win_accepted"] > 0
    if n == "c04_snapshot":
        k["restored_from_snapshot"] = tier["X2"]["cached"] > 0 and tier["X2"]["cached"] == ref["X2"]["cached"]
    if n == "c05_prefix":
        k["prefix_reused"] = tier["Q1b"]["cached"] > 0 and all(tier[x]["cached"] == ref[x]["cached"] for x in ("Q1", "Q2", "Q1b"))   # the engine's cache is exact-prompt (checkpoint); it must behave as the resident engine
    if n == "c06_cancel":
        k["cancelled_after_10_events"] = tier["cancel"]["events"] >= 10 and ev["cancelled_lines"] >= 1
        ci = ev["cancelled_request"]   # the engine's own '(cancelled)' completion line; its sequence's counters must be logged (map reset) before the next request finishes
        k["map_reset_after_cancel"] = ci is not None and reset_n(ev, ci) > 0
    if n == "c07_slot_reuse":
        cs = tier["_consts"]; k["equal_lengths"] = cs["counts"][0] == cs["counts"][1] and tier["A"]["prompt_tokens"] == tier["B"]["prompt_tokens"]
        k["no_cross_request_prefix_hit"] = tier["A"]["cached"] == 0 and tier["B"]["cached"] == 0
        k["no_leak"] = cs["B"] not in tier["A"]["text"] and cs["A"] not in tier["B"]["text"] and cs["B"] not in tier["A2"]["text"] and cs["A"] not in tier["B2"]["text"]
        k["map_reset_between_requests"] = reset_n(ev, 1) > 0 and all(start_n(ev, i) > 0 for i in (2, 3))   # one slot: A->B (fresh) resets the map; B->A2 and A2->B2 resume the conversation cache, which the engine logs as a restore
    if n == "c08_exhaustion":
        e1 = tier["E1"]; k["stopped_at_context_limit"] = (not e1.get("error")) and e1["finish_reason"] == "length" and c["cfg"]["ctx"] - 16 <= e1["prompt_tokens"] + e1["completion_tokens"] <= c["cfg"]["ctx"] and tier["E1_probe"]["room"] == e1["completion_tokens"] and tier["E1_probe"] == ref["E1_probe"]
        # E2 is an expected refusal, not an identity record (identity_guard makes an equal error pair a non-match): both servers must refuse it with HTTP 400 and the same message
        k.pop("same_E2", None)
        k["oversize_prompt_refused"] = all(x["E2"].get("error") and x["E2"].get("status") == 400 and "exceeds the context window" in (x["E2"].get("body") or "") for x in (tier, ref)) and tier["E2"].get("body") == ref["E2"].get("body"); k["follow_up_ok"] = not tier["E3"].get("error") and bool(tier["E3"].get("text", "").strip())
    if n == "c09_concurrent":
        k["batch_windows_streamed"] = ev["batch_stream_line"] and not ev["turns_notice"]
        k["window_of_2plus_rows_captured"] = any(r >= 2 for r in ev["captured_rows"])
    if n == "c12_stale_ownership":
        k["A2_restored"] = tier["A2"]["cached"] > 0; k["equal_len"] = tier["_len"]["A2"] == tier["_len"]["B"]
        k["map_reset"] = all(start_n(ev, i) > 0 for i in (2, 3, 4))   # requests 3..5 each reuse one of the two slots (the last, A3, may continue in place in the slot still holding A2): the engine logs the map reset (fresh request) or the cache restore before the next request finishes
    if n == "c14_stale_tail":
        lens = [tier[x]["prompt_tokens"] for x in ("L1", "S1", "T1")]
        k["shorter_after_longer"] = lens[0] > lens[1] > lens[2] and tier["L2"]["prompt_tokens"] > lens[1]
        k["one_slot"] = c["cfg"]["running"] == 1
        k["no_cross_request_prefix_hit"] = all(tier[x]["cached"] == 0 for x in ("L1", "S1", "T1", "L2")) and tier["L1"]["prompt_tokens"] > 0
        cs = tier["_consts"]; k["no_leak"] = all(cs[o] not in tier[x]["text"] for x, o in (("L1", "S"), ("L1", "T"), ("S1", "L"), ("S1", "T"), ("T1", "L"), ("T1", "S"), ("L2", "S"), ("L2", "T")))
        k["map_reset_between_requests"] = all(reset_n(ev, i) > 0 for i in (1, 2, 3))   # all fresh prompts on one slot
    if n == "c15_auto_bypass":   # --kv-resident given, the whole context fits: the engine itself decides to run resident
        b = ev["bypass"]
        k = {"bypass_line": b["line"] is not None and b["slots"] >= b["experts"], "nothing_streamed_after_bypass": b["line"] is not None and not b["stream_after"] and not b["counters_after"],
             "no_crash": not ev["crash"], "nonempty": k["nonempty"]}
        k.update({f"same_{x}": v for x, v in ident.items()})
    if n == "c16_pool_growth":
        k["pool_on"] = ev["pool_line"] is not None
        k["grew_shrank_regrew"] = ev["host_backs"] >= 2 and ev["host_gives"] >= 1 and ev["host_regrow"]
    if n == "c17_pool_exhaustion":
        k = {"pool_on": ev["pool_line"] is not None, "no_crash": not ev["crash"], "short_refused": ev["host_short"] >= 1,
             "first_same": same(ref["A"], tier["A"]) or same(ref["B"], tier["B"]),
             "each_same_or_refused": all(same(ref[x], tier[x]) or bool(tier[x].get("error")) for x in ("A", "B")),
             "follow_up_ok": not tier["C"].get("error") and bool(tier["C"].get("text", "").strip()), "no_overflow": ev["overflow_states"] == 0}
    if n == "c18_mixed_ceilings":
        k["slot_ctx_line"] = ev["slot_ctx_line"] is not None and "32768x1,65536x1" in ev["slot_ctx_line"]
        k["resident_slot_ctx_line"] = rev["slot_ctx_line"] is not None
        k["long_prompts_exceed_small_slot"] = all(tier[x]["prompt_tokens"] > 32768 for x in ("P0", "P1"))
    if n == "c19_commit_fail":
        k = {"pool_on": ev["pool_line"] is not None, "no_crash": not ev["crash"], "injected_short_seen": ev["host_short"] >= 1,
             "R1_same_or_refused": same(ref["R1"], tier["R1"]) or bool(tier["R1"].get("error")),
             "R2_same": same(ref["R2"], tier["R2"]), "R3_same": same(ref["R3"], tier["R3"]), "no_overflow": ev["overflow_states"] == 0}
    if n == "c20_rollback_boundary":
        k["grew_during_decode"] = ev["host_backs"] >= 1
        k["windows_seen"] = ev["windows"] >= 10 and ev["win_offered"] > 0
        if vname == "tiered_cap0": k["every_draft_rejected"] = ev["win_accepted"] == 0 and ev["win_rejected_all"] == ev["windows"] > 0
    if n == "c21_respell_long":
        k["a_first_reply_respelled"] = any(a != b for a, b in tier["_retok"])   # the tokenizer's own count of a reply differs from what the model wrote
        k["history_past_131072"] = (tier["R2"].get("prompt_tokens") or 0) > 131072
        # the batch slots meet a prompt through slot_cover (no respell line): the engine's own resume count is the evidence - a reply cut in other pieces sits early in the history, yet the turn resumes past 131,072 tokens
        k["resumed_past_respelled_reply"] = tier["R1"]["cached"] >= tier["R0_3"]["prompt_tokens"] and tier["R2"]["cached"] > 131072 and tier["R2"]["cached"] >= tier["R2"]["prompt_tokens"] - 200
        k["resumed_R2_R3"] = tier["R2"]["cached"] > 131072 and tier["R3"]["cached"] > 131072 and tier["R2"]["cached"] == ref["R2"]["cached"] and tier["R3"]["cached"] == ref["R3"]["cached"]
    if n in ("c22_fork_cow", "c24_cancel_during_share"):
        k["pool_on"] = ev["pool_line"] is not None
        k["forks_diverge"] = bool(tier["F1"].get("text")) and bool(tier["F2"].get("text")) and tier["F1"]["sha"] != tier["F2"]["sha"]
        k["parent_unchanged"] = same(ref["P2"], tier["P2"]) and same(ref["T1"], tier["T1"])
        k["shared_chunks"] = ev["share_lines"] >= 1 and ev["share_chunks"] > 0   # the engine's 'host K/V share:' line: chunk mappings without a copy
        k["shared_prefix_is_the_turn"] = ev["share_lines"] >= 1 and max(ev["share_positions"] or [0]) >= int(0.9 * tier["T1"]["prompt_tokens"])
        k["committed_returns_to_baseline"] = ev["ledger_boot_mib"] is not None and ev["pool_last_mib"] is not None and ev["pool_last_mib"] <= ev["ledger_boot_mib"] + 0.5
        k["no_overflow"] = ev["overflow_states"] == 0
    if n == "c24_cancel_during_share":
        k["fork_cancelled"] = tier["F1_cancel"]["events"] >= 3 and ev["cancelled_lines"] >= 1
        k["rerun_of_cancelled_fork_same"] = same(ref["F1"], tier["F1"])
    if n == "c23_incompatible_key":
        if "_novision" in tier:
            k = {"no_crash": not ev["crash"], "pack_refuses_pictures": tier["_novision"]["status"] is not None and tier["_novision"]["status"] >= 400 and ref.get("_novision") is not None}
        else:
            tt = tier["_text_tokens"]
            k["other_image_not_reused_past_the_picture"] = tier["I2"]["cached"] <= tt + 8 and tier["I2"]["cached"] == ref["I2"]["cached"]
            k["same_image_reused"] = tier["I3"]["cached"] > tt and tier["I3"]["cached"] == ref["I3"]["cached"]
    if n == "c25_parked_reuse_pool":
        k["pool_on"] = ev["pool_line"] is not None
        k["restored_from_snapshot"] = tier["X2"]["cached"] > 0 and tier["X2"]["cached"] == ref["X2"]["cached"]
        k["host_backed"] = ev["host_backs"] >= 1
    if n == "c13_bypass":
        k = {"no_stream_line": ev["stream_line"] is None, "no_counters": ev["states_reported"] == 0 and ev["misses"] == 0, "no_crash": not ev["crash"], "nonempty": k["nonempty"]}
        k.update({f"same_{x}": v for x, v in ident.items()})
    return k
def run_hostalloc(c):
    """k-th pinned K/V allocation fails (hook) for k=1 and k=7: the start exits non-zero with the engine's line, no crash; then a context far beyond pinnable RAM"""
    res = {"starts": {}}; ok = {}
    for tag, env, cfg in (("fail1", {"BASALT_QWEN4_BASIN_FAIL_HOSTALLOC": "1"}, c["cfg"]), ("fail7", {"BASALT_QWEN4_BASIN_FAIL_HOSTALLOC": "7"}, c["cfg"]),
                          ("toobig_1_2e9", {}, {"ctx": 2000000000, "running": 1, "resident": 20480}), ("toobig_1_1e9", {}, {"ctx": 1000000000, "running": 1, "resident": 20480})):
        s = Server(f"{c['name']}/{tag}", cfg, True, env=env, expect_exit=True)
        if s.p.poll() is None: s.stop()
        lg = s.log(); pin = re.search(r"KV streaming: cannot pin [^\n]*|KV streaming: the host K/V pool cannot open a range[^\n]*", lg); other = [l[:240] for l in lg.splitlines() if re.search(r"error|refus|does not fit|cannot|out of (device )?memory", l, re.I)][:6]
        res["starts"][tag] = {"rc": s.rc, "pin_line": pin.group(0) if pin else None, "engine_error_lines": other, "crash": bool(CRASH.search(lg)), "served": s.up}
        t = res["starts"][tag]; ok[tag] = (not t["served"]) and t["rc"] not in (None, 0) and not t["crash"] and (t["pin_line"] is not None if tag.startswith("fail") else bool(t["pin_line"] or t["engine_error_lines"]))
    ok["fail_hook_reports_pin_line"] = ok["fail1"] and ok["fail7"]
    ok["too_big_context_refused_by_engine"] = ok["toobig_1_2e9"] or ok["toobig_1_1e9"]
    return res, {k: v for k, v in ok.items() if k in ("fail_hook_reports_pin_line", "too_big_context_refused_by_engine")} | {f"start_{k}": v for k, v in ok.items() if k.startswith(("fail", "toobig"))}
def run_case(c):
    d = OUT / c["name"]; d.mkdir(parents=True, exist_ok=True)
    rec = {"case": c["name"], "mode": a.mode, "cfg": c["cfg"], "started": time.strftime("%F %T")}
    if a.mode not in c["modes"]:
        rec.update(status="not_applicable", why="needs speculative drafts; native decode has none", ok={}); return rec
    if c["name"] in POOL and a.pool_mib <= 0:
        rec.update(status="not_applicable", why="a host K/V pool case: needs --pool-mib", ok={}); return rec
    t0 = time.time()
    try:
        if c["name"] == "c11_hostalloc":
            res, ok = run_hostalloc(c); rec.update(evidence=res, ok=ok)
        else:
            flow = c["flow"]
            if c["name"].startswith("c09"):
                s = Server(f"{c['name']}/resident", c["cfg"], False, env=c["ref_env"])
                try:
                    if not s.up: raise RuntimeError("resident server did not load, rc=%s" % s.rc)
                    ps = flow()
                    ref = {f"p{i}": chat(p, 160) for i, p in enumerate(ps)}
                finally: s.stop()
                rec["resident"] = ref
                s = Server(f"{c['name']}/tiered", c["cfg"], True)
                try:
                    if not s.up: raise RuntimeError("tiered server did not load, rc=%s" % s.rc)
                    with cf.ThreadPoolExecutor(4) as ex: rs = list(ex.map(lambda p: chat(p, 160), ps))
                    tier = {f"p{i}": r for i, r in enumerate(rs)}
                finally: s.stop()
                ev = evidence(s.log(), c["cfg"]["ctx"]); rev = evidence(Server.log(type("S", (), {"d": OUT / c['name'] / "resident"})()), c["cfg"]["ctx"])
                rec.update(tiered=tier, evidence=ev, hit_pct=hitpct(ev)); rec["ok"] = case_checks(c, ref, "tiered", tier, ev, rev)
            else:
                grp = REF.get(c["group"]) if c["group"] else None
                if grp is None:
                    s = Server(f"{c['name']}/resident", c["cfg"], False, env=c["ref_env"])
                    try:
                        if not s.up: raise RuntimeError("resident server did not load, rc=%s" % s.rc)
                        ref = flow()
                    finally: s.stop()
                    rev = evidence(s.log(), c["cfg"]["ctx"])
                    if c["group"]: REF[c["group"]] = (ref, rev)
                else: ref, rev = grp
                rec["resident"] = ref; rec["ok"] = {}; rec["evidence"] = {}
                for vname, venv in c["variants"]:
                    s = Server(f"{c['name']}/{vname}", c["cfg"], True, env=venv)
                    try:
                        if not s.up: raise RuntimeError(f"{vname}: tiered server did not load, rc={s.rc}")
                        tier = flow()
                    finally: s.stop()
                    ev = evidence(s.log(), c["cfg"]["ctx"]); ev["hit_pct"] = hitpct(ev)
                    rec["tiered_" + vname] = tier; rec["evidence"][vname] = ev
                    for k, v in case_checks(c, ref, vname, tier, ev, rev).items(): rec["ok"][f"{vname}.{k}"] = v
        rec["status"] = "pass" if rec["ok"] and all(rec["ok"].values()) else "fail"
        nv = (rec.get("tiered_tiered") or {}).get("_novision")
        if c["name"] == "c23_incompatible_key" and nv and rec["status"] == "pass":   # the pack reads no pictures: the engine's refusal is the evidence, the case is not applicable
            rec.update(status="not_applicable", why=f"the pack has no vision: the server refused a picture (HTTP {nv.get('status')}: {str(nv.get('body'))[:120]})")
    except Exception as e:
        rec.update(status="fail", error=repr(e)[:400], trace=traceback.format_exc()[-1500:], ok=rec.get("ok", {}))
    rec["wall_s"] = round(time.time() - t0, 1)
    return rec
REF = {}
res = {"engine": a.engine, "engine_sha256": hashlib.sha256(open(a.engine + "/bin/basalt", "rb").read()).hexdigest(), "mode": a.mode, "cases": {},
       "pool_mib": a.pool_mib, "tier_env": TIER_ENV}
want = None if a.cases == "all" else set(a.cases.split(","))
for c in CASES:
    if want and c["name"] not in want: continue
    if want is None and c["name"] in EXPLICIT: continue
    r = run_case(c); res["cases"][c["name"]] = r
    (OUT / c["name"]).mkdir(exist_ok=True); (OUT / c["name"] / "case.json").write_text(json.dumps(r, indent=1))
    (OUT / "matrix.json").write_text(json.dumps(res, indent=1))
    print(f"CASE {c['name']} {r['status']} {r.get('wall_s')}s " + json.dumps({k: v for k, v in (r.get('ok') or {}).items() if not v}), flush=True)
st = {k: v["status"] for k, v in res["cases"].items()}
res["verdict"] = "pass" if st and all(v in ("pass", "not_applicable") for v in st.values()) and any(v == "pass" for v in st.values()) else "fail"
(OUT / "matrix.json").write_text(json.dumps(res, indent=1)); print(json.dumps(st)); print("VERDICT", res["verdict"])

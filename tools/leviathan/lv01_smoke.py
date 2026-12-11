#!/usr/bin/env python3
"""LEVIATHAN LV-01 smoke: NVFP4 K/V streamed from pinned host RAM (--kv nvfp4 --kv-resident N) against the same engine fully resident.
Runs inside a gpuq job. Two servers on one engine (Basalt lv01-basin), arm F environment, greedy, --spec 0:
  resident   --kv nvfp4 (no --kv-resident)
  streamed   --kv nvfp4 --kv-resident 20480, BASALT_QWEN4_BASIN_STATS=1
Requests: prompts 0,1 solo, then both at once (cached prefixes); prompts 2,3 cold at once (batch prefill + windows); a short one.
Also: arm F (baseline engine) resident on prompt 0 must give the lv01 resident bytes (unset flags == arm F), and a start with
BASALT_QWEN4_BASIN_FAIL_HOSTALLOC=1 must exit non-zero with the engine's "KV streaming: cannot pin" line and no crash.
Verdict "pass" only when, from the engine's own output and the response bytes:
  - the streamed server logged the KV-streaming line (cells in VRAM, GiB pinned) and basin counter lines (the device ctl block, read by
    the engine) with calls > 0, hits > 0, misses > 0, lookups > misses and overflow 0
  - every streamed answer (solo and concurrent) is byte-equal to the resident answer of the same prompt, and the answers are non-empty
  - the engine logged batch windows with streamed K/V and captured a 2-row window, and no slot-turns notice
Prints the JSON and a last line "VERDICT pass|fail"; the caller writes the gpuq verdict from it."""
import argparse, concurrent.futures as cf, hashlib, json, os, pathlib, re, shlex, signal, subprocess, time, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18511)
ap.add_argument("--resident-cells", type=int, default=20480); ap.add_argument("--max-context", type=int, default=65536)
ap.add_argument("--lines", type=int, default=900); ap.add_argument("--extra", default="")
ap.add_argument("--armf-engine", default=""); ap.add_argument("--armf-sha256", default="")
a = ap.parse_args(); OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"
def text(n, tag):
    return f"[{tag}] Report.\n" + "\n".join(f"Line {i}: unit {(i * 7 + len(tag)) % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n))
def chat(messages, max_tokens=96):
    body = {"messages": messages, "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": False}
    r = urllib.request.Request(U + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(r, timeout=3600))
    c = d["choices"][0]["message"].get("content") or ""
    return {"text": c, "sha": hashlib.sha256(c.encode()).hexdigest(), "usage": d.get("usage", {})}
class Server:
    def __init__(self, tag, kv_resident, stats, engine=None, env_extra=None, expect_exit=False, spec=None):
        d = OUT / tag; d.mkdir(exist_ok=True); (d / "home").mkdir(exist_ok=True)
        cmd = [(engine or a.engine) + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(a.max_context),
               "--max-running", "2"] + (spec or ["--spec", "0"]) + ["--kv", "nvfp4", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--prompt-cache", "2",
               "--conversation-cache-mib", "1024"] + (["--kv-resident", str(kv_resident)] if kv_resident else []) + shlex.split(a.extra)
        env = dict(os.environ, HOME=str(d / "home"))
        if stats: env["BASALT_QWEN4_BASIN_STATS"] = "1"
        if kv_resident: env["BASALT_QWEN4_BASIN_FORCE_TIER"] = "1"   # the smoke tests the tier; the bypass server below removes it
        for k_, v_ in (env_extra or {}).items():
            if v_ == "": env.pop(k_, None)
        env_extra = {k_: v_ for k_, v_ in (env_extra or {}).items() if v_ != ""}
        env.update(env_extra or {})
        self.d = d
        self.f = open(d / "server.out", "w")
        (d / "cmd.txt").write_text(" ".join(shlex.quote(x) for x in cmd) + "\n")
        self.p = subprocess.Popen(cmd, stdout=self.f, stderr=subprocess.STDOUT, env=env, start_new_session=True)
        t0 = time.monotonic()
        if expect_exit:   # a start that must fail: wait for the exit; a server that comes up instead is stopped at once (rc None = it served)
            self.rc = None
            while time.monotonic() - t0 < 900:
                if self.p.poll() is not None: self.rc = self.p.returncode; break
                try:
                    if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": break
                except Exception: pass
                time.sleep(0.5)
            if self.rc is None: self.stop()
            if not self.f.closed: self.f.close()
            return
        while time.monotonic() - t0 < 1500:
            if self.p.poll() is not None: raise SystemExit(f"{tag}: server exited rc={self.p.returncode}")
            try:
                if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": return
            except Exception: pass
            time.sleep(0.5)
        raise SystemExit(f"{tag}: not loaded")
    def stop(self):
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(self.p.pid, s)
            except ProcessLookupError: break
            try: self.p.wait(timeout=90); break
            except subprocess.TimeoutExpired: continue
        self.f.close()
P = [[{"role": "user", "content": text(a.lines, f"smoke{i}") + "\nWhich unit lists the most items on line 100? Explain briefly."}] for i in range(4)]
def engine_log(tag):
    d = OUT / tag
    return (d / "server.out").read_text(errors="replace") + "".join(p.read_text(errors="replace") for p in sorted((d / "home").glob(".cache/basalt/*/engine.log")))
res = {"engine": a.engine, "engine_sha256": hashlib.sha256(open(a.engine + "/bin/basalt", "rb").read()).hexdigest(), "resident_cells": a.resident_cells}
def save(): (OUT / "smoke.json").write_text(json.dumps(res, indent=1))
# prompts 0,1: solo, then both at once (their prefixes cached by then); prompts 2,3: cold, both at once (batch prefill + windows)
s = Server("resident", 0, False)
try: base = [chat(m) for m in P]
finally: s.stop()
res["resident"] = [{"sha": x["sha"], "usage": x["usage"], "text": x["text"][:200]} for x in base]; save()
s = Server("streamed", a.resident_cells, True)
try:
    solo = [chat(m) for m in P[:2]]
    with cf.ThreadPoolExecutor(2) as ex: conc = list(ex.map(chat, P[:2]))
    with cf.ThreadPoolExecutor(2) as ex: cold = list(ex.map(chat, P[2:]))
    chat([{"role": "user", "content": "Say hello."}], 8)   # a further sequence: the engine logs the previous one's counters when its map resets
finally: s.stop()
# the engine writes its own log under the server's HOME (server.out has only the wrapper's lines)
logs = sorted((OUT / "streamed" / "home").glob(".cache/basalt/*/engine.log"))
res["engine_logs"] = [str(p) for p in logs]
log = (OUT / "streamed" / "server.out").read_text(errors="replace") + "".join(p.read_text(errors="replace") for p in logs)
res["streamed_solo"] = [{"sha": x["sha"], "usage": x["usage"]} for x in solo]
res["streamed_concurrent"] = [{"sha": x["sha"], "usage": x["usage"]} for x in conc]
res["streamed_cold_concurrent"] = [{"sha": x["sha"], "usage": x["usage"]} for x in cold]
save()
# arm F (the baseline engine) resident on prompt 0: lv01 with no tiering flag must give the same bytes
armf = None
if a.armf_engine:
    got = hashlib.sha256(open(a.armf_engine + "/bin/basalt", "rb").read()).hexdigest()
    res["armf_sha256"] = got
    if got == a.armf_sha256:
        s = Server("armf", 0, False, engine=a.armf_engine)
        try: armf = chat(P[0])
        finally: s.stop()
        res["armf"] = {"sha": armf["sha"], "usage": armf["usage"]}
save()
# host allocation failure: the first pinned K/V allocation fails; the start must exit non-zero with the engine's line, not crash
hf = Server("hostalloc_fail", a.resident_cells, False, env_extra={"BASALT_QWEN4_BASIN_FAIL_HOSTALLOC": "1"}, expect_exit=True)
hlog = engine_log("hostalloc_fail")
res["hostalloc_fail"] = {"rc": hf.rc, "pin_line": (re.search(r"KV streaming: cannot pin [^\n]*", hlog) or [None])[0],
                         "crash": bool(re.search(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access", hlog))}
# LV-01 fully resident bypass: --kv-resident given, 2 x 65,536 fits resident: the engine decides to run resident (no FORCE_TIER), and its
# answer must be the resident server's bytes
bs = Server("auto_bypass", a.resident_cells, False, env_extra={"BASALT_QWEN4_BASIN_FORCE_TIER": ""})
try: byp = chat(P[0])
finally: bs.stop()
blog = engine_log("auto_bypass")
bi = blog.rfind("basin: fully resident bypass:"); bafter = blog[bi:] if bi >= 0 else ""
bm = re.search(r"basin: fully resident bypass: (\d+) sessions resident take ([\d.]+) GiB more VRAM -> (\d+) of (\d+) expert slots", bafter)
res["auto_bypass"] = {"sha": byp["sha"], "bypass_line": bm.group(0) if bm else None, "stream_after": "KV streaming:" in bafter}
# LV-01 review fix: a slot window wider than the hot pool can hold (--spec 16 with the suffix drafter off keeps 16-row windows per slot: 16 x 514 blocks
# > 5,120 slots at --kv-resident 20480; with the suffix drafter on, the engine caps --spec at 8 rows per slot, which fits, so it must start)
# must be refused at start by the engine, naming N, the window width and the smallest N that fits, and must never serve
rf = Server("refuse_wide_window", a.resident_cells, False, spec=["--spec", "16", "--drafter", "dflash2", "--suffix-draft", "0"], expect_exit=True)
rlog = engine_log("refuse_wide_window")
rm = re.search(r"basin: --kv-resident (\d+) \((\d+) slots of (\d+) cells per layer\) cannot hold a (\d+)-row window, which can select (\d+) blocks at once; raise --kv-resident to at least (\d+) cells", rlog)
res["refuse_wide_window"] = {"rc": rf.rc, "line": rm.group(0) if rm else None, "crash": bool(re.search(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access", rlog)),
                             "served": "KV streaming:" in rlog and "listening" in rlog.lower()}
stream_line = re.search(r"KV streaming: (\d+) of (\d+) cells per QSA layer in VRAM, the K/V in ([\d.]+) GiB of pinned RAM", log)
pat = r"basin: kv stream \([a-z ]+\) fmt=nvfp4 slots=\d+ calls=(\d+) lookups=(\d+) misses=(\d+) hits=(\d+) overflow=(\d+)"
cnt = [dict(calls=int(m[0]), lookups=int(m[1]), misses=int(m[2]), hits=int(m[3]), overflow=int(m[4])) for m in re.findall(pat, log)]
res["stream_line"] = stream_line.group(0) if stream_line else None
res["counter_lines"] = len(cnt)
tot = {k: sum(c[k] for c in cnt) for k in ("calls", "lookups", "misses", "hits")}
tot["overflow"] = any(c["overflow"] for c in cnt)
res["counters"] = tot
ok = {}
ok["stream_line"] = stream_line is not None
ok["counters"] = len(cnt) > 0 and tot["calls"] > 0 and tot["misses"] > 0 and tot["hits"] > 0 and tot["lookups"] > tot["misses"] and not tot["overflow"]
# the summary line (running totals over the states reported so far, last one = whole run) must equal the sum of the per-state counter lines
sm = re.findall(r"basin: layers=(\d+) misses=(\d+) lookups=(\d+) hit=([\d.]+)% h2d_bytes=(\d+) blocks/round=([\d.]+) overflow_states=(\d+)", log)
res["summary_lines"] = len(sm)
if sm:
    L, M_, K_, H_, B_, R_, O_ = sm[-1]
    L, M_, K_, B_ = int(L), int(M_), int(K_), int(B_)
    res["summary_last"] = {"layers": L, "misses": M_, "lookups": K_, "hit_pct": float(H_), "h2d_bytes": B_, "blocks_per_round": float(R_)}
    ok["summary_matches_counters"] = (len(sm) == len(cnt) and L == len(cnt) and M_ == tot["misses"] and K_ == tot["lookups"] and M_ > 0
        and B_ % M_ == 0 and 512 <= B_ // M_ <= 8192 and abs(float(H_) - 100.0 * (K_ - M_) / K_) < 0.01
        and abs(float(R_) - M_ / tot["calls"]) < 0.06)
    res["summary_block_bytes"] = B_ // M_ if M_ else None
else:
    ok["summary_matches_counters"] = False
ok["nonempty"] = all(x["text"].strip() for x in base)
ok["solo_equal"] = all(x["sha"] == y["sha"] for x, y in zip(base, solo))
ok["concurrent_equal"] = all(x["sha"] == y["sha"] for x, y in zip(base, conc))
ok["cold_concurrent_equal"] = all(x["sha"] == y["sha"] for x, y in zip(base[2:], cold))
ok["armf_equal"] = armf is not None and armf["sha"] == base[0]["sha"]
h = res["hostalloc_fail"]
ok["hostalloc_fail_reported"] = h["rc"] not in (None, 0) and h["pin_line"] is not None and not h["crash"]
# the prompts must exceed the hot set, else every block could stay resident and nothing would come from RAM
ok["prompt_exceeds_hot_set"] = all(x["usage"].get("prompt_tokens", 0) > a.resident_cells for x in base)
ok["batch_windows"] = "take turns" not in log and re.search(r"batch windows of up to \d+ sequences .*the slots' K/V streamed from RAM", log) is not None
ok["two_row_window"] = "captured the batch window for 2 rows" in log   # the concurrent pair ran in one window
rw = res["refuse_wide_window"]
ok["wide_window_refused"] = rw["rc"] not in (None, 0) and rm is not None and int(rm.group(1)) == a.resident_cells and int(rm.group(4)) > 9 and int(rm.group(5)) > int(rm.group(2)) and int(rm.group(6)) > a.resident_cells and not rw["crash"]
# the always-on overflow flag must not fire in the tested 9-row configuration (streamed run above had stats on and overflow 0); and its error line must be absent
ok["no_overflow_line"] = "resolve overflowed" not in log
ab = res["auto_bypass"]
ok["auto_bypass"] = ab["bypass_line"] is not None and not ab["stream_after"] and ab["sha"] == base[0]["sha"]
res["ok"] = ok; res["verdict"] = "pass" if all(ok.values()) else "fail"; save()
print(json.dumps(res, indent=1)); print("VERDICT", res["verdict"])

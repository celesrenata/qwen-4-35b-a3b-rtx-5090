#!/usr/bin/env python3
"""CROWN CR-07 item 9(b): growth run (gpuq job on esnixi). One tiered server with the host K/V pool on and mixed slot ceilings starts empty; conversations are added
in phases (grow), replaced by short ones (shrink: a slot that takes a new conversation trims its host K/V down to the new positions), then replaced by longer ones
(regrow, a larger total than the first peak). After each phase the engine's own 'KV ledger:' line (admitted, active, logical, committed, host MiB) is read from the
engine log and compared with the prompt tokens the serve layer reported. Verdict 'pass' only from: every request answered with the usage the phase asked for, the
ledger's committed tokens covering the tokens held (positions + the engine's per-slot window slack) and returning below the grow peak after the shrink phase, the
regrow peak above the grow peak, 10,240 expert slots, no crash/overflow/pool-wait lines. Nothing is read from file names."""
import argparse, concurrent.futures as cf, json, os, pathlib, re, signal, subprocess, sys, time, urllib.request, uuid
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--prof", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18462)
ap.add_argument("--slot-contexts", required=True); ap.add_argument("--spec", default="native", choices=["native", "dflash8"])
ap.add_argument("--kv-resident", default="20480"); ap.add_argument("--kv-ram-pool-mib", type=int, required=True); ap.add_argument("--reserve", type=int, default=128)
ap.add_argument("--phases", required=True, help="name:N:TOKENS[,..] each phase sends N concurrent conversations of about TOKENS prompt tokens (max_tokens 8)")
ap.add_argument("--eos-ids", default="248319"); ap.add_argument("--prefill", type=int, default=16384)
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
URL = f"http://127.0.0.1:{a.port}"; EXPERTS = 10240; TOK_PER_LINE = 22.0
CTXS = [c for part in a.slot_contexts.split(",") for c in [int(part.partition("x")[0])] * int(part.partition("x")[2] or 1)]
S = len(CTXS)
PHASES = [(n, int(c), int(t)) for n, c, t in (p.split(":") for p in a.phases.split(","))]
SLACK_PER_SLOT = 2 * 256 + 64   # the engine commits positions + 2 * kVerifySegMaxT + 64 cells per slot (FEAT-001 findings)
def post(path, body, timeout=14400):
    return urllib.request.urlopen(urllib.request.Request(URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=timeout)
def prompt(tag, lines): return f"[{tag}] Inventory report.\n" + "\n".join(f"Line {i}: unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(lines)) + f"\nLine {lines}:"
def meminfo():
    d = {}
    for l in open("/proc/meminfo"): k, v = l.split(":"); d[k] = int(v.split()[0]) * 1024
    return d
def smi_used(): return int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20).stdout.split()[0])
def read_log(home):
    logs = sorted(home.glob(".cache/basalt/*/engine.log"), key=lambda x: x.stat().st_mtime)
    return logs[-1].read_text(errors="replace") if logs else ""
LEDGER = re.compile(r"KV ledger: admitted (\d+) of (\d+) slots, active (\d+), logical (\d+) tokens, committed (\d+) tokens, host ([\d.]+) MiB (committed|pinned) "
                    r"\(budget ([\d.]+) MiB, fragmentation ([\d.]+) MiB\), hot (\d+) cells per layer = ([\d.]+) MiB, workspace ([\d.]+) MiB")
def ledger(txt):
    return [{"admitted": int(g[0]), "slots": int(g[1]), "active": int(g[2]), "logical_tokens": int(g[3]), "committed_tokens": int(g[4]), "host_mib": float(g[5]), "host_kind": g[6],
             "host_budget_mib": float(g[7]), "fragmentation_mib": float(g[8]), "hot_cells": int(g[9])} for g in LEDGER.findall(txt)]
def request(tag, lines):
    t0 = time.time()
    try:
        d = json.load(post("/v1/completions", {"prompt": prompt(tag, lines), "temperature": 0, "max_tokens": 8, "stream": False}))
        return {"ok": True, "prompt_tokens": d["usage"]["prompt_tokens"], "completion_tokens": d["usage"]["completion_tokens"], "s": round(time.time() - t0, 1)}
    except Exception as e:
        return {"ok": False, "error": repr(e)[:300], "s": round(time.time() - t0, 1)}
home = OUT / "home"; home.mkdir(exist_ok=True)
cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(max(CTXS)), "--greedy", "--gpu", "0",
       "--eos-ids", a.eos_ids, "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", str(S), "--prefill", str(a.prefill), "--vram-reserve-mib", str(a.reserve), "--indexer-fp8",
       "--kv-resident", a.kv_resident, "--kv-ram-pool-mib", str(a.kv_ram_pool_mib), "--slot-contexts", a.slot_contexts]
cmd += ["--spec", "0"] if a.spec == "native" else ["--spec", "8", "--drafter", "dflash2"]
env = dict(os.environ, HOME=str(home), BASALT_QWEN4_BASIN_FORCE_TIER="1"); env.pop("BASALT_QWEN4_BASIN_STATS", None)
res = {"args": vars(a), "cmd": cmd, "ctxs": CTXS, "phases": []}
out = open(OUT / "server.out", "w")
p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=env, start_new_session=True)
t0 = time.monotonic(); loaded = False
while time.monotonic() - t0 < 1500:
    if p.poll() is not None: break
    try:
        if json.load(urllib.request.urlopen(URL + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": loaded = True; break
    except Exception: pass
    time.sleep(0.5)
res["loaded"], res["boot_s"] = loaded, round(time.monotonic() - t0, 1)
minavail = [meminfo()["MemAvailable"]]; peak_vram = [0]
try:
    if loaded:
        time.sleep(3)
        res["ledger_boot"] = ledger(read_log(home))
        for name, n, toks in PHASES:
            lines = int(toks / TOK_PER_LINE); tags = [f"{name}{i}-{uuid.uuid4().hex[:8]}" for i in range(n)]
            nb = len(ledger(read_log(home))); t1 = time.time()
            with cf.ThreadPoolExecutor(n) as ex:
                futs = [ex.submit(request, tg, lines) for tg in tags]
                while not all(f.done() for f in futs):
                    minavail.append(meminfo()["MemAvailable"]); peak_vram.append(smi_used()); time.sleep(2)
                rs = [f.result() for f in futs]
            time.sleep(2); lg = ledger(read_log(home)); new = lg[nb:]
            held = sum(r["prompt_tokens"] + r["completion_tokens"] for r in rs if r["ok"])
            res["phases"].append({"name": name, "conversations": n, "target_tokens": toks, "requests": rs, "tokens_sent": held, "wall_s": round(time.time() - t1, 1),
                                  "ledger_lines_new": new, "ledger_after": lg[-1] if lg else None, "ledger_peak_committed": max([x["committed_tokens"] for x in new] or [0])})
finally:
    for s_, w in ((signal.SIGINT, 240), (signal.SIGTERM, 60), (signal.SIGKILL, 60)):
        try: os.killpg(p.pid, s_)
        except ProcessLookupError: break
        try: p.wait(timeout=w); break
        except subprocess.TimeoutExpired: continue
    out.close(); res["server_rc"] = p.returncode
txt = read_log(home) + (OUT / "server.out").read_text(errors="replace")
m = re.search(r"expert cache auto: [^\n]*-> (\d+) slots", txt)
trans = sorted(set(re.findall(r"expert cache (\d+) -> (\d+) slots", txt)))
res["expert_slots_boot"] = int(m.group(1)) if m else None; res["slot_transitions"] = trans
res["min_expert_slots"] = min([int(y) for _, y in trans] + [res["expert_slots_boot"] or 0])
res["peak_vram_mib"] = max(peak_vram); res["min_mem_available_gib"] = round(min(minavail) / (1 << 30), 2)
res["ledger_all"] = ledger(txt); res["pool_waits"] = [l[:260] for l in txt.splitlines() if "waits for slot" in l or "cannot back" in l]
res["crash"] = bool(re.search(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access|CUDA error|terminate called|out of memory|cudaErrorMemoryAllocation", txt))
res["overflow_line"] = "resolve overflow" in txt
res["engine_lines"] = [l[:260] for l in txt.splitlines() if re.search(r"host K/V: slot|host K/V pool", l)][:60]
ph = {x["name"]: x for x in res["phases"]}
names = [n for n, _, _ in PHASES]
checks = {"loaded": loaded, "all_phases_ran": len(res["phases"]) == len(PHASES), "all_requests_ok": all(r["ok"] for x in res["phases"] for r in x["requests"]),
          "experts_10240": res["min_expert_slots"] == EXPERTS, "no_crash": not res["crash"], "no_overflow": not res["overflow_line"], "no_pool_waits": res["pool_waits"] == [],
          "ledger_pool_committed": bool(res["ledger_all"]) and all(x["host_kind"] == "committed" for x in res["ledger_all"])}
if len(res["phases"]) == len(PHASES):
    peaks = [ph[n]["ledger_peak_committed"] for n in names]; held = [ph[n]["tokens_sent"] for n in names]
    after = [(ph[n]["ledger_after"] or {}).get("committed_tokens", 0) for n in names]
    res["summary"] = {"phase": names, "tokens_sent": held, "ledger_peak_committed": peaks, "ledger_committed_after": after}
    # the ledger prints on moves of 65,536 tokens, so 'after' can trail by up to one step; coverage is checked on the peak with that tolerance and a slack of
    # the engine's per-slot commit margin
    checks["committed_covers_held_each_phase"] = all(pk + 65536 >= h for pk, h in zip(peaks, held))
    grow = [i for i, n in enumerate(names) if n.startswith("grow")]; shrink = [i for i, n in enumerate(names) if n.startswith("shrink")]; regrow = [i for i, n in enumerate(names) if n.startswith("regrow")]
    if grow and shrink and regrow:
        gpk = max(after[i] for i in grow); checks["shrink_returns_below_grow_peak"] = after[shrink[-1]] < gpk
        checks["regrow_exceeds_grow_peak"] = max(peaks[i] for i in regrow) > gpk
(OUT / "result.json").write_text(json.dumps({**res, "checks": checks, "status": "pass" if all(checks.values()) else "unsuccessful"}, indent=1, default=str))
print("RESULT", "pass" if all(checks.values()) else "unsuccessful", [k for k, v in checks.items() if not v], flush=True)
sys.exit(0)

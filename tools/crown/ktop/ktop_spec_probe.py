#!/usr/bin/env python3
"""CROWN KTOP copy of tools/crown/spec_probe_crown.py (esnixi /var/lib/foxfire/crown/rc/jobs/spec_probe_crown.py) with one change: --kv KV (default nvfp4, as the original).
OVERCLOCK drafter/strategy probe on esnixi inside a gpuq job. One server per mode; per mode and workload kind:
  - equivalence: one fixed prompt at concurrency 1, greedy; the response text (and tool calls) hash is compared by the Mac with the native (spec0) hash
  - throughput: --nreq closed-loop requests at concurrency 1, 2, 4, 6 on unique prompts (nothing cached), aggregate committed tokens per second, latency list
Modes: spec0 | mtp<d> | dflash<d> | dmtp<d> | dmtpnv<d> (DMTP with --dmtp-weights nvfp4); the pack and engine are arguments; --extra adds server flags (e.g. --exp gdn_fold=1).
Kinds: text, code, reasoning, json, tool. The server's `done` lines (acc=, dl=) and engine.log are kept for acceptance and committed tokens per window."""
import argparse, concurrent.futures as cf, hashlib, json, os, pathlib, re, shlex, signal, statistics, subprocess, time, urllib.request, uuid
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--prof", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18431); ap.add_argument("--modes", default="spec0,dflash8")
ap.add_argument("--kinds", default="text,code,reasoning,json,tool"); ap.add_argument("--conc", default="1,2,4,6"); ap.add_argument("--nreq", type=int, default=12)
ap.add_argument("--lines", type=int, default=160); ap.add_argument("--max-tokens", type=int, default=256); ap.add_argument("--extra", default=""); ap.add_argument("--max-running", type=int, default=6); ap.add_argument("--kv", default="nvfp4")
ap.add_argument("--eq-conc", default="", help="also hash fixed prompts sent N at a time (distinct fixed nonces), e.g. 2,4,6: equivalence_conc[kind_cN] = [sha...]")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
def body_text(n):
    return "\n".join(f"Line {i}: the quarterly report for unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n))
TOOLS = [{"type": "function", "function": {"name": "unit_status", "description": "Status of one report unit", "parameters": {"type": "object", "properties": {"unit": {"type": "integer"}}, "required": ["unit"]}}}]
INSTR = {
    "text": "Write a very long, detailed analysis of this report, section by section, with many examples. Do not stop early.",
    "code": "Write a complete Python module with a parser for lines of this form, a dataclass, unit tests, and a CLI. Reply with code only. Do not stop early.",
    "reasoning": "Work step by step: for each of the first 12 units compute the total items and the total exceptions from the lines, check every addition, then conclude. Do not stop early.",
    "json": "Output a JSON array with one object per line of the report, with keys line, unit, items, exceptions, and nothing else. Do not stop early.",
    "tool": "Call unit_status for each of the units 0 to 7, one call per unit, in a single reply.",
}
def req(kind, fixed=False, max_tokens=None):
    nonce = fixed if isinstance(fixed, str) else "fixed" if fixed else uuid.uuid4().hex
    body = {"messages": [{"role": "user", "content": f"[{nonce}] Below is a report.\n" + body_text(a.lines) + "\n" + INSTR[kind]}], "temperature": 0,
            "max_tokens": max_tokens or a.max_tokens, "reasoning_effort": "none", "stream": False}
    if kind == "tool": body["tools"] = TOOLS
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.monotonic(); d = json.load(urllib.request.urlopen(r, timeout=1800)); wall = time.monotonic() - t0
    m = d["choices"][0]["message"]; calls = [{"name": (c.get("function") or {}).get("name"), "arguments": (c.get("function") or {}).get("arguments")} for c in (m.get("tool_calls") or [])]
    text = (m.get("content") or "") + json.dumps(calls, sort_keys=True)
    u = d.get("usage", {})
    return {"wall_s": round(wall, 3), "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"), "sha": hashlib.sha256(text.encode()).hexdigest(), "head": text[:120]}
def boot(mode):
    d = OUT / mode; d.mkdir(exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "98304", "--greedy", "--gpu", "0",
           "--eos-ids", "248046,248044", "--kv", a.kv, "--expert-profile", a.prof, "--max-running", str(a.max_running), "--prefill", "16384"]
    if mode == "spec0": cmd += ["--spec", "0"]
    else:
        m = re.match(r"(mtp|dflash|dmtpnv|dmtpbf|dmtp)(\d+)$", mode)
        name, depth = m.group(1), m.group(2)
        cmd += ["--spec", depth, "--drafter", {"mtp": "mtp", "dflash": "dflash2", "dmtp": "dmtp", "dmtpnv": "dmtp", "dmtpbf": "dmtp"}[name]]
        if name == "dmtpnv": cmd += ["--dmtp-weights", "nvfp4"]
        if name == "dmtpbf": cmd += ["--dmtp-weights", "bf16"]
    cmd += shlex.split(a.extra)
    out = open(d / "server.out", "w")
    p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
    t0 = time.monotonic(); ok = False
    while time.monotonic() - t0 < 900:
        if p.poll() is not None: break
        try:
            if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": ok = True; break
        except Exception: pass
        time.sleep(0.5)
    return p, out, d, cmd, ok, round(time.monotonic() - t0, 1)
def stop(p, out):
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, s)
        except ProcessLookupError: break
        try: p.wait(timeout=60); break
        except subprocess.TimeoutExpired: continue
    out.close()
res = {"engine": a.engine, "pack": a.pack, "extra": a.extra, "modes": {}}
for mode in a.modes.split(","):
    p, out, d, cmd, ok, boot_s = boot(mode); cells = []; eq = {}; eqc = {}; err = None
    try:
        if ok:
            req("text", max_tokens=16)   # warm-up
            for kind in a.kinds.split(","):
                try: eq[kind] = req(kind, fixed=True, max_tokens=a.max_tokens)
                except Exception as ex: eq[kind] = {"error": repr(ex)[:200]}
                for n in [int(x) for x in a.eq_conc.split(",") if x]:
                    try:
                        with cf.ThreadPoolExecutor(n) as ex: rs = list(ex.map(lambda i: req(kind, fixed=f"fixed-c{n}-{i}", max_tokens=a.max_tokens), range(n)))
                        eqc[f"{kind}_c{n}"] = [r["sha"] for r in rs]
                    except Exception as ex: eqc[f"{kind}_c{n}"] = {"error": repr(ex)[:200]}
                for conc in [int(x) for x in a.conc.split(",")]:
                    try:
                        t0 = time.monotonic()
                        with cf.ThreadPoolExecutor(conc) as ex: rs = list(ex.map(lambda _: req(kind), range(a.nreq)))
                        wall = time.monotonic() - t0; toks = sum(r["completion_tokens"] or 0 for r in rs); L = sorted(r["wall_s"] for r in rs)
                        cells.append({"kind": kind, "conc": conc, "requests": a.nreq, "wall_s": round(wall, 2), "completion_tokens": toks, "aggregate_tok_s": round(toks / wall, 1),
                                      "latencies_s": L, "p50": L[len(L) // 2], "p99": L[min(len(L) - 1, int(0.99 * (len(L) - 1) + 0.5))]})
                    except Exception as ex:
                        cells.append({"kind": kind, "conc": conc, "error": repr(ex)[:300]})
        else: err = "did not load"
    finally:
        stop(p, out)
    txt = (d / "server.out").read_text(errors="replace")
    logs = sorted((d / "home").glob(".cache/basalt/*/engine.log"), key=lambda x: x.stat().st_mtime)
    elog = logs[-1].read_text(errors="replace") if logs else ""
    done = [{"tg": int(m.group(1)), "acc": int(m.group(3)) if m.group(3) else None, "dl": float(m.group(4)) if m.group(4) else None}
            for m in re.finditer(r"done\s+pp=\d+/\d+c?\s+[\d.]+s\s+(?:\d+t/s\s+)?tg=(\d+)\s+([\d.]+)t/s(?:\s+acc=(\d+)%\s+dl=([\d.]+))?", txt)]
    tgs = sum(x["tg"] for x in done if x["acc"] is not None)
    res["modes"][mode] = {"cmd": cmd, "loaded": ok, "boot_s": boot_s, "error": err, "equivalence": eq, "equivalence_conc": eqc, "cells": cells,
                          "acc_pct": round(sum(x["tg"] * x["acc"] for x in done if x["acc"] is not None) / tgs, 1) if tgs else None,
                          "tokens_per_window": round(sum(x["tg"] * x["dl"] for x in done if x["dl"] is not None) / tgs, 2) if tgs else None,
                          "free_vram_line": next((l for l in (elog + txt).splitlines() if "VRAM free with everything loaded" in l), None),
                          "drafter_lines": [l[:220] for l in (elog + txt).splitlines() if re.search(r"dmtp|dflash2|basalt mtp", l, re.I)][:6],
                          "windows": sum(1 for x in done if x["acc"] is not None),   # requests whose server `done` line carries acc= (speculation ran)
                          "engine_lines": [l[:220] for l in (elog + txt).splitlines() if re.search(r"session is up \(engine|draft vocabulary: \d+ tokens|draft head over \d+ listed tokens", l)][:8],
                          "errors": [l[:220] for l in (elog + txt).splitlines() if re.search(r"error|refus|fail", l, re.I)][:8]}
    (OUT / "probe.json").write_text(json.dumps(res, indent=1))
print("done", {m: (v["loaded"], len(v["cells"])) for m, v in res["modes"].items()})

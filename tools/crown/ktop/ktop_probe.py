#!/usr/bin/env python3
"""CROWN KTOP-NORM probe (runs inside a gpuq job on esnixi).

probe:  one `basalt serve` boot (pack, --kv, --spec, optional --drafter, extra env), greedy fixed prompts per kind, each sent --repeat
        times with logprobs; records the reply text sha256, the logprob sha256, whether every logprob is finite, the engine argv
        (the child started with --serve) and the engine's own lines (ktop banner, '[server] ... kv= ... spec=' line).
refuse: runs the engine argv a probe recorded (engine binary --serve ...) once per case with the case's env and argv edits,
        stdin closed, and records the engine's exit code and the lines that name the refusal.
Writes <out>/probe.json or <out>/refuse.json; grading is the job's (this script never decides pass or fail)."""
import argparse, hashlib, json, math, os, pathlib, re, shlex, signal, subprocess, time, urllib.request

ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
p = sub.add_parser("probe")
p.add_argument("--engine", required=True); p.add_argument("--serve-py", required=True); p.add_argument("--pack", required=True)
p.add_argument("--prof", required=True); p.add_argument("--out", required=True); p.add_argument("--port", type=int, default=18451)
p.add_argument("--kv", default="int8"); p.add_argument("--spec", default="0"); p.add_argument("--drafter", default="")
p.add_argument("--kinds", default="text,code,reasoning,json,tool"); p.add_argument("--repeat", type=int, default=1)
p.add_argument("--max-tokens", type=int, default=256); p.add_argument("--lines", type=int, default=160)
p.add_argument("--max-context", default="98304"); p.add_argument("--max-running", default="6")
p.add_argument("--env", action="append", default=[], help="KEY=VALUE for the server and engine")
p.add_argument("--no-logprobs", action="store_true")
r = sub.add_parser("refuse")
r.add_argument("--from-probe", required=True, help="probe.json whose engine_argv is run"); r.add_argument("--out", required=True)
r.add_argument("--cases", required=True, help="JSON list of {name, env:{}, set:{flag: value|null}, add:[...]}")
r.add_argument("--timeout", type=int, default=300)
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)

LINE_PATS = [r"ktop: routed experts per token[^\n]*", r"\[server\] [^\n]*kv=\S+[^\n]*spec=\d+[^\n]*", r"[^\n]*BASALT_QWEN4_KTOP[^\n]*",
             r"[^\n]*100% VRAM resident[^\n]*", r"[^\n]*resident experts, decided on the device[^\n]*"]

def engine_lines(paths):
    found = []
    for f in paths:
        try: t = pathlib.Path(f).read_text(errors="replace")
        except OSError: continue
        for pat in LINE_PATS:
            for m in re.finditer(pat, t): found.append(m.group(0).strip())
    return list(dict.fromkeys(found))

if a.cmd == "probe":
    def body_text(n):
        return "\n".join(f"Line {i}: the quarterly report for unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n))
    TOOLS = [{"type": "function", "function": {"name": "unit_status", "description": "Status of one report unit",
              "parameters": {"type": "object", "properties": {"unit": {"type": "integer"}}, "required": ["unit"]}}}]
    INSTR = {
        "text": "Write a very long, detailed analysis of this report, section by section, with many examples. Do not stop early.",
        "code": "Write a complete Python module with a parser for lines of this form, a dataclass, unit tests, and a CLI. Reply with code only. Do not stop early.",
        "reasoning": "Work step by step: for each of the first 12 units compute the total items and the total exceptions from the lines, check every addition, then conclude. Do not stop early.",
        "json": "Output a JSON array with one object per line of the report, with keys line, unit, items, exceptions, and nothing else. Do not stop early.",
        "tool": "Call unit_status for each of the units 0 to 7, one call per unit, in a single reply.",
    }
    def logprob_values(x, acc):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "logprob": acc.append(v)
                else: logprob_values(v, acc)
        elif isinstance(x, list):
            for v in x: logprob_values(v, acc)
        return acc
    def req(kind, max_tokens):
        body = {"messages": [{"role": "user", "content": "[fixed] Below is a report.\n" + body_text(a.lines) + "\n" + INSTR[kind]}], "temperature": 0,
                "max_tokens": max_tokens, "reasoning_effort": "none", "stream": False}
        if not a.no_logprobs: body.update({"logprobs": True, "top_logprobs": 2})
        if kind == "tool": body["tools"] = TOOLS
        rq = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        t0 = time.monotonic(); d = json.load(urllib.request.urlopen(rq, timeout=1800)); wall = time.monotonic() - t0
        ch = d["choices"][0]; m = ch["message"]
        calls = [{"name": (c.get("function") or {}).get("name"), "arguments": (c.get("function") or {}).get("arguments")} for c in (m.get("tool_calls") or [])]
        text = (m.get("content") or "") + json.dumps(calls, sort_keys=True)
        lp = ch.get("logprobs")
        vals = logprob_values(lp, []) if lp is not None else []
        finite = bool(vals) and all(isinstance(v, (int, float)) and math.isfinite(v) and v <= 1e-6 for v in vals)
        u = d.get("usage", {})
        return {"wall_s": round(wall, 3), "completion_tokens": u.get("completion_tokens"), "finish": ch.get("finish_reason"),
                "sha": hashlib.sha256(text.encode()).hexdigest(), "head": text[:160],
                "lp_n": len(vals), "lp_finite": finite, "lp_sha": hashlib.sha256(json.dumps(lp, sort_keys=True).encode()).hexdigest() if lp is not None else None}
    home = OUT / "home"; home.mkdir(exist_ok=True)
    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", a.max_context,
           "--greedy", "--gpu", "0", "--eos-ids", "248046,248044", "--kv", a.kv, "--expert-profile", a.prof, "--max-running", a.max_running,
           "--prefill", "16384", "--spec", a.spec]
    if a.drafter: cmd += ["--drafter", a.drafter]
    env = dict(os.environ, HOME=str(home))
    for kv in a.env:
        k, _, v = kv.partition("="); env[k] = v
    out = open(OUT / "server.out", "w")
    proc = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    t0 = time.monotonic(); ok = False
    while time.monotonic() - t0 < 900:
        if proc.poll() is not None: break
        try:
            if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": ok = True; break
        except Exception: pass
        time.sleep(0.5)
    boot_s = round(time.monotonic() - t0, 1)
    argv = None   # the engine: this engine's binary started with --serve (a probe runs alone on the card)
    for pid in os.listdir("/proc"):
        if not pid.isdigit(): continue
        try: parts = pathlib.Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
        except OSError: continue
        parts = [x.decode(errors="replace") for x in parts if x]
        if len(parts) > 1 and parts[1] == "--serve" and os.path.realpath(parts[0]) == os.path.realpath(a.engine + "/bin/basalt"): argv = parts; break
    res = {"cmd": cmd, "env": a.env, "loaded": ok, "boot_s": boot_s, "engine_argv": argv, "kinds": {}, "error": None}
    try:
        if ok:
            for kind in a.kinds.split(","):
                reps = []
                for _ in range(a.repeat):
                    try: reps.append(req(kind, a.max_tokens))
                    except Exception as ex: reps.append({"error": repr(ex)[:300]})
                res["kinds"][kind] = reps
    except Exception as ex:
        res["error"] = repr(ex)[:300]
    finally:
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(proc.pid, s)
            except ProcessLookupError: break
            try: proc.wait(timeout=60); break
            except subprocess.TimeoutExpired: continue
        out.close()
    res["engine_lines"] = engine_lines([OUT / "server.out", *sorted(home.glob(".cache/basalt/*/engine.log"))])
    (OUT / "probe.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({"out": str(OUT), "loaded": ok, "boot_s": boot_s, "lines": res["engine_lines"][:4]}))
else:
    base = json.load(open(a.from_probe))
    argv0 = base.get("engine_argv")
    res = {"from": a.from_probe, "engine_argv": argv0, "cases": {}}
    if not argv0:
        res["error"] = "the probe recorded no engine argv"
    else:
        for case in json.loads(a.cases):
            argv = list(argv0)
            for flag, val in (case.get("set") or {}).items():   # replace (or drop, val null) a flag and its value
                if flag in argv:
                    i = argv.index(flag)
                    del argv[i:i + 2]
                if val is not None: argv += [flag, str(val)]
            argv += [str(x) for x in case.get("add") or []]
            env = dict(os.environ, HOME=str(OUT / ("home-" + case["name"])))
            env.pop("BASALT_QWEN4_KTOP", None); env.pop("BASALT_QWEN4_KTOP_NORM", None)
            env.update(case.get("env") or {})
            t0 = time.monotonic()
            try:
                pr = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", env=env, timeout=a.timeout,
                                    start_new_session=True)
                rc, text = pr.returncode, pr.stdout + pr.stderr
            except subprocess.TimeoutExpired as ex:
                rc, text = None, ((ex.stdout or b"").decode(errors="replace") if isinstance(ex.stdout, bytes) else (ex.stdout or "")) + \
                               ((ex.stderr or b"").decode(errors="replace") if isinstance(ex.stderr, bytes) else (ex.stderr or ""))
            (OUT / f"{case['name']}.out").write_text(text)
            logs = sorted((OUT / ("home-" + case["name"])).glob(".cache/basalt/*/engine.log"))
            alltext = text + "".join(pathlib.Path(f).read_text(errors="replace") for f in logs)
            res["cases"][case["name"]] = {"argv_tail": argv[len(argv0) - 4:], "env": case.get("env"), "exit": rc, "wall_s": round(time.monotonic() - t0, 1),
                                          "lines": [l for l in alltext.splitlines() if "KTOP" in l or "ktop" in l][:6]}
    (OUT / "refuse.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: (v["exit"], v["lines"][:1]) for k, v in res.get("cases", {}).items()}))

#!/usr/bin/env python3
"""LV-05: reproducer for basalt issue #2155 (sampled, temperature > 0, multi-slot batch decode intermittently ends early or emits wrong tokens;
greedy batch and solo sampled are clean) on our engine.  Stdlib only.  The test runs against `basalt serve` with --max-running 8.

Per server (one speculation mode, one context size) the same N requests (distinct prompts, each with its own access code, a fixed seed each) run as:
  solo      one at a time, seeded and sampled, twice            -> the reference, and a determinism check of the reference itself
  solo-g    one at a time, greedy                               -> the greedy reference
  batch     all N at once, seeded and sampled, R rounds         -> must equal solo token for token (the engine draws Philox(seed, position))
  mixed     all N at once, even slots sampled+seeded, odd slots greedy, R rounds
                                                                -> slot isolation: greedy slots equal solo-g, sampled slots equal solo
  unseeded  all N at once, sampled, no seed, R rounds           -> the issue's arm D: no reference text exists, so the checks are the ones that need none
                                                                   (own code present exactly, no other slot's code or tag, ran to length like its solo twin)
What counts as corruption is judged from the engine's own reply and its own `[server] sN done ... tg=T ... end=E` lines, never from file names:
  mismatch   a seeded batch/mixed reply differs from its solo reference (first differing character recorded)
  early      finish_reason stop with fewer tokens than the solo reference of the same request (the issue's symptom), and the server line agrees
  code       the reply does not hold the request's own access code exactly (the issue's `VX-735081` -> `vxl735081`)
  leak       the reply holds another slot's access code or tag
The grader has a selftest (`selftest`) that must flag deliberately corrupted samples.
  run      --engine E --serve-py P --pack K --prof F --out DIR --mode spec0|dflash8 --prompt-tokens 4000 --max-context 98304
  selftest
  analyze  DIR [DIR ...] --out analysis.json"""
import argparse, concurrent.futures as cf, hashlib, json, math, os, pathlib, random, re, shlex, signal, subprocess, sys, time, urllib.request

SAMPLING = {"temperature": 1.0, "top_p": 0.95, "top_k": 20}
WORDS = "alpha bravo cobalt delta ember fjord garnet harbor indigo juniper kestrel lumen meadow nectar onyx pebble quartz ridge saffron timber umber velvet willow xenon yarrow zephyr".split()


def code_of(i):
    return "VX-%06d" % (random.Random(f"lv05sb-code-{i}").randrange(100000, 999999))


def tag_of(i):
    return "slot%02dz%s" % (i, hashlib.sha256(f"lv05sb-tag-{i}".encode()).hexdigest()[:6])


def filler_line(rng, i, tag):
    a, b, c = (rng.choice(WORDS) for _ in range(3))
    return f"[{tag}] {a} {b} {c} entry {i}: reading {rng.randrange(10 ** 6)}, status {rng.choice(['ok', 'warn', 'idle'])}, owner {rng.choice(WORDS)}"


def build(i, n_lines):
    """prompt text of request i: filler tagged with the request's own tag, its access code at a depth that varies with i, a fixed tail"""
    rng = random.Random(f"lv05sb-{i}-{n_lines}")
    tag = tag_of(i)
    lines = [filler_line(rng, k, tag) for k in range(n_lines)]
    depth = [0.10, 0.25, 0.45, 0.65, 0.85, 0.50, 0.30, 0.75][i % 8]
    lines.insert(int(len(lines) * depth), f"NOTE ({tag}): the access code for this vault is {code_of(i)}. Keep it exact.")
    tail = ("\nAbove are log lines. First write the access code for this vault exactly as written, on its own line in the form `CODE: <code>`. "
            "Then write a 300 word plan for auditing the log lines.")
    return "\n".join(lines) + tail


def got_code(reply):
    m = re.search(r"CODE:\s*`?([A-Za-z0-9_\-]+)", reply or "")
    return m.group(1) if m else None


def judge(i, rec, ref=None, n_slots=8, max_tokens=300):
    """flags of one batch result `rec` (reply, finish, tokens, srv_end, srv_tg) of request i against its solo reference `ref` (same fields) or None"""
    reply = rec.get("reply") or ""
    flags = []
    if got_code(reply) != code_of(i):
        flags.append("code")
    if any(code_of(j) in reply or tag_of(j) in reply for j in range(n_slots) if j != i):
        flags.append("leak")
    if ref is not None:
        if reply != (ref.get("reply") or ""):
            flags.append("mismatch")
        full = ref.get("finish") == "length" or ref.get("tokens", 0) >= max_tokens
        if full and rec.get("finish") == "stop" and rec.get("tokens", 0) < 0.9 * ref.get("tokens", 0):   # a plan that ends a few tokens short is a natural end
            flags.append("early")
    return flags


def first_diff(a, b):
    n = min(len(a), len(b))
    for k in range(n):
        if a[k] != b[k]:
            return k
    return n if len(a) != len(b) else -1


def selftest():
    """clean records pass, each deliberate corruption is flagged"""
    fails = []
    good = {"reply": f"CODE: {code_of(3)}\nplan " + "x" * 50, "finish": "length", "tokens": 300}
    if judge(3, good, good) != []:
        fails.append("clean record flagged")
    cases = {
        "code": dict(good, reply="CODE: " + code_of(3).lower().replace("-", "l") + "\nplan"),
        "leak": dict(good, reply=good["reply"] + " " + code_of(5)),
        "leak-tag": dict(good, reply=good["reply"] + " " + tag_of(6)),
        "mismatch": dict(good, reply=good["reply"][:-1] + "y"),
        "early": dict(good, finish="stop", tokens=10),
    }
    for name, bad in cases.items():
        fl = judge(3, bad, good)
        if name.split("-")[0] not in fl:
            fails.append(f"{name} not flagged: {fl}")
    if judge(3, dict(good, reply="no code here"), None) != ["code"]:
        fails.append("missing code not flagged without a reference")
    if first_diff("abcd", "abxd") != 2 or first_diff("ab", "ab") != -1 or first_diff("ab", "abc") != 2:
        fails.append("first_diff")
    return fails


def server_done(lines):
    return [m.groupdict() for m in (re.match(r"\[server\] s(?P<slot>\d+) done\s+pp=(?P<pp>\S+)\s.*?tg=(?P<tg>\d+)\s.*?end=(?P<end>\w+)", l) for l in lines) if m]


def run(a):
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); (out / "home").mkdir(exist_ok=True)
    url = f"http://127.0.0.1:{a.port}"

    def post(path, body, timeout=3600):
        return json.load(urllib.request.urlopen(urllib.request.Request(url + path, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=timeout))

    def count(text):
        return post("/v1/messages/count_tokens", {"model": "x", "max_tokens": 1, "messages": [{"role": "user", "content": text}]})["input_tokens"]

    cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(a.max_context), "--greedy", "--gpu", "0",
           "--eos-ids", "248046,248044", "--kv", "nvfp4", "--max-running", str(a.n), "--prefill", "16384"]
    if a.prof:
        cmd += ["--expert-profile", a.prof]
    if a.mode == "spec0":
        cmd += ["--spec", "0"]
    else:
        cmd += ["--spec", a.mode.replace("dflash", ""), "--drafter", "dflash2"]
    cmd += shlex.split(a.extra)
    f = open(out / "server.out", "w")
    p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(out / "home")), start_new_session=True)
    rec = {"cmd": cmd, "env": {k: v for k, v in os.environ.items() if k.startswith("BASALT_")}, "mode": a.mode, "n": a.n, "rounds": a.rounds,
           "max_tokens": a.max_tokens, "prompt_tokens_target": a.prompt_tokens, "phases": {}, "error": None}
    try:
        t0 = time.monotonic()
        while True:
            if p.poll() is not None:
                raise RuntimeError("server exited")
            try:
                if json.load(urllib.request.urlopen(url + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded":
                    break
            except Exception:
                pass
            if time.monotonic() - t0 > 900:
                raise RuntimeError("not loaded")
            time.sleep(0.5)
        # prompt sizes: lines per prompt from the engine's own token count
        n_lines = max(20, a.prompt_tokens // 30)
        for _ in range(8):
            c = count(build(0, n_lines))
            if abs(c - a.prompt_tokens) < max(60, a.prompt_tokens // 100):
                break
            n_lines = max(20, int(n_lines * a.prompt_tokens / c))
        prompts = [build(i, n_lines) for i in range(a.n)]
        rec["n_lines"] = n_lines
        rec["prompt_tokens"] = [count(x) for x in prompts]
        if max(rec["prompt_tokens"]) + a.max_tokens + 64 > a.max_context:
            raise RuntimeError("a prompt does not fit --max-context")

        def one(i, seeded, sampled, tag):
            body = {"messages": [{"role": "user", "content": prompts[i]}], "max_tokens": a.max_tokens, "stream": False, "reasoning_effort": "none"}
            if sampled:
                body.update(SAMPLING)
                if seeded:
                    body["seed"] = 7000 + i
            else:
                body["temperature"] = 0
            r = post("/v1/chat/completions", body)
            ch = r["choices"][0]
            return {"i": i, "reply": ch["message"].get("content") or "", "finish": ch.get("finish_reason"), "tokens": (r.get("usage") or {}).get("completion_tokens"),
                    "prompt_tokens": (r.get("usage") or {}).get("prompt_tokens"), "sampled": sampled, "seeded": seeded, "tag": tag}

        def burst(plan, tag):
            """plan: list of (i, seeded, sampled); all in flight together"""
            with cf.ThreadPoolExecutor(len(plan)) as ex:
                return list(ex.map(lambda x: one(x[0], x[1], x[2], tag), plan))

        def save():
            (out / "result.json").write_text(json.dumps(rec, indent=1))

        for i in range(a.n):   # prime the prefix cache as the issue did
            post("/v1/chat/completions", {"messages": [{"role": "user", "content": prompts[i]}], "max_tokens": 4, "temperature": 0, "reasoning_effort": "none"})
        rec["phases"]["solo"] = [[one(i, True, True, "solo") for i in range(a.n)] for _ in range(2)]; save()
        rec["phases"]["solo_greedy"] = [one(i, False, False, "solo-g") for i in range(a.n)]; save()
        rec["phases"]["batch"] = [burst([(i, True, True) for i in range(a.n)], "batch") for _ in range(a.rounds)]; save()
        rec["phases"]["mixed"] = [burst([(i, i % 2 == 0, i % 2 == 0) for i in range(a.n)], "mixed") for _ in range(a.rounds)]; save()
        rec["phases"]["solo_unseeded"] = [[one(i, False, True, "solo-u") for i in range(a.n)] for _ in range(a.rounds)]; save()   # control: natural early-stop rate of unseeded sampling
        rec["phases"]["unseeded"] = [burst([(i, False, True) for i in range(a.n)], "unseeded") for _ in range(a.rounds)]; save()
    except Exception as e:
        rec["error"] = f"{type(e).__name__}: {e}"
    finally:
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(p.pid, sig)
            except ProcessLookupError:
                break
            try:
                p.wait(timeout=90)
                break
            except subprocess.TimeoutExpired:
                continue
        f.close()
    lines = [l.rstrip() for l in open(out / "server.out", errors="replace")]
    rec["banner"] = [l for l in lines if l.startswith("[server]") and (" ctx=" in l or " kv " in l or "kv  " in l or "max-running" in l or "spec" in l)][:8]
    rec["server_done"] = server_done(lines)
    (out / "result.json").write_text(json.dumps(rec, indent=1))
    print(json.dumps({"mode": a.mode, "error": rec["error"], "server_done": len(rec["server_done"])}), flush=True)


def fisher_greater(a, n1, b, n2):
    """P(X >= a) for the hypergeometric of a+b early among n1+n2 with n1 in group 1"""
    if n1 == 0 or n2 == 0:
        return 1.0
    k, N = a + b, n1 + n2
    return sum(math.comb(n1, x) * math.comb(n2, k - x) for x in range(a, min(n1, k) + 1)) / math.comb(N, k)


def summarize(rec):
    ph = rec["phases"]; n = rec["n"]; mt = rec["max_tokens"]
    solo = ph.get("solo") or []
    ref = {r["i"]: r for r in solo[0]} if solo else {}
    refg = {r["i"]: r for r in ph.get("solo_greedy", [])}
    out = {"mode": rec["mode"], "prompt_tokens": [min(rec["prompt_tokens"]), max(rec["prompt_tokens"])] if rec.get("prompt_tokens") else None, "error": rec.get("error")}
    out["solo_deterministic"] = bool(solo) and all(a["reply"] == b["reply"] for a, b in zip(solo[0], solo[1]))
    out["solo_len"] = {"length": sum(r["finish"] == "length" for r in solo[0]) if solo else None, "n": n}
    cnt = {}; ex = []
    for phase in ("batch", "mixed", "unseeded"):
        rounds = ph.get(phase, [])
        c = {"requests": 0, "mismatch": 0, "early": 0, "code": 0, "leak": 0, "bad_requests": 0, "short_rounds": 0}
        for rd in rounds:
            if len(rd) != n:
                c["short_rounds"] += 1
            for r in rd:
                i = r["i"]
                if phase == "unseeded":
                    fl = [x for x in judge(i, r, None, n, mt) if x != "early"]   # no text reference; early stops are judged against the solo unseeded control below
                elif r["sampled"]:
                    fl = judge(i, r, ref.get(i), n, mt)
                else:
                    fl = judge(i, r, refg.get(i), n, mt)
                c["requests"] += 1
                c["bad_requests"] += bool(fl)
                for k in ("mismatch", "early", "code", "leak"):
                    c[k] += k in fl
                if fl and len(ex) < 12:
                    rf = (refg if not r["sampled"] else ref).get(i, {})
                    ex.append({"phase": phase, "i": i, "flags": fl, "tokens": r["tokens"], "finish": r["finish"], "ref_tokens": rf.get("tokens"),
                               "first_diff_char": first_diff(r["reply"], rf.get("reply") or "") if phase != "unseeded" else None, "reply_head": r["reply"][:120]})
        cnt[phase] = c
    out["phases"] = cnt; out["examples"] = ex
    # unseeded: no text reference; compare the early-stop rate of the batch with the solo unseeded control (Fisher exact, one sided)
    su = [r for rd in ph.get("solo_unseeded", []) for r in rd]
    su_early = sum(r["finish"] == "stop" and r["tokens"] < 0.9 * mt for r in su)
    ub = [r for rd in ph.get("unseeded", []) for r in rd]
    ub_early = sum(r["finish"] == "stop" and r["tokens"] < 0.9 * mt for r in ub)
    out["unseeded_early"] = {"solo": [su_early, len(su)], "batch": [ub_early, len(ub)], "p_batch_higher": fisher_greater(ub_early, len(ub), su_early, len(su))}
    # the server's own lines: one `done` per request the harness sent, with end= and tg=
    sent = sum(len(rd) for ph_ in ph.values() for rd in (ph_ if ph_ and isinstance(ph_[0], list) else [ph_]))
    done = rec.get("server_done", [])
    ends = {}
    for d in done:
        ends[d["end"]] = ends.get(d["end"], 0) + 1
    api_stop = sum(r["finish"] == "stop" for ph_ in ph.values() for rd in (ph_ if ph_ and isinstance(ph_[0], list) else [ph_]) for r in rd)
    out["server_lines"] = {"sent": sent + n, "primed": n, "done": len(done), "ends": ends, "api_stop": api_stop}
    out["server_agrees"] = len(done) >= sent + n and ends.get("stop", 0) >= api_stop
    return out


def analyze(a):
    res = {"runs": [], "harness_ok": True, "problems": []}
    st = selftest()
    if st:
        res["harness_ok"] = False; res["problems"] += ["selftest: " + x for x in st]
    for d in a.dirs:
        for rp in sorted(pathlib.Path(d).rglob("result.json")):
            rec = json.load(open(rp))
            so = rp.parent / "server.out"
            if so.exists():   # the server's own lines, read again from its output file
                rec["server_done"] = server_done([l.rstrip() for l in open(so, errors="replace")])
            s = summarize(rec); s["dir"] = str(rp.parent)
            cmd = rec["cmd"]
            s["evidence"] = {"cmd_engine": cmd[0], "max_running": cmd[cmd.index("--max-running") + 1] if "--max-running" in cmd else None,
                             "spec": cmd[cmd.index("--spec") + 1] if "--spec" in cmd else None, "drafter": cmd[cmd.index("--drafter") + 1] if "--drafter" in cmd else None,
                             "banner": rec.get("banner", [])[:4]}
            res["runs"].append(s)
            if rec.get("error"):
                res["harness_ok"] = False; res["problems"].append(f"{rp.parent}: {rec['error']}")
            if any(len(rd) != rec["n"] for ph_ in ("batch", "mixed", "unseeded") for rd in rec["phases"].get(ph_, [])) or not rec["phases"].get("unseeded"):
                res["harness_ok"] = False; res["problems"].append(f"{rp.parent}: incomplete phases")
            if not s["solo_deterministic"]:
                res["harness_ok"] = False; res["problems"].append(f"{rp.parent}: the solo seeded reference is not repeatable, so batch equality cannot be judged")
            if not s["server_agrees"]:
                res["harness_ok"] = False; res["problems"].append(f"{rp.parent}: the server's own done lines do not match the replies")
    if not res["runs"]:
        res["harness_ok"] = False; res["problems"].append("no runs")
    # reproduced: any seeded-phase deviation or wrong/leaked code anywhere, or an unseeded batch that stops early more often than the solo control (p < 0.05)
    res["corruption_reproduced"] = any(c["bad_requests"] for s in res["runs"] for k, c in s["phases"].items() if k != "unseeded") or \
        any(s["phases"]["unseeded"]["code"] or s["phases"]["unseeded"]["leak"] or s["unseeded_early"]["p_batch_higher"] < 0.05 for s in res["runs"])
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1))
    print(json.dumps({"harness_ok": res["harness_ok"], "corruption_reproduced": res["corruption_reproduced"], "problems": res["problems"],
                      "runs": [{"mode": s["mode"], "tok": s["prompt_tokens"], **{k: {x: v[x] for x in ("requests", "bad_requests", "mismatch", "early", "code", "leak")} for k, v in s["phases"].items()}, "unseeded_early": s["unseeded_early"]} for s in res["runs"]]}, indent=1))
    return 0 if res["harness_ok"] else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="c", required=True)
    sub.add_parser("selftest")
    r = sub.add_parser("run")
    r.add_argument("--engine", required=True); r.add_argument("--serve-py", required=True); r.add_argument("--pack", required=True); r.add_argument("--prof", default="")
    r.add_argument("--out", required=True); r.add_argument("--mode", default="dflash8"); r.add_argument("--prompt-tokens", type=int, default=4000)
    r.add_argument("--max-context", type=int, default=98304); r.add_argument("--n", type=int, default=8); r.add_argument("--rounds", type=int, default=12)
    r.add_argument("--max-tokens", type=int, default=300); r.add_argument("--port", type=int, default=18441); r.add_argument("--extra", default="")
    z = sub.add_parser("analyze"); z.add_argument("dirs", nargs="+"); z.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.c == "selftest":
        fl = selftest()
        print("selftest", "FAIL " + "; ".join(fl) if fl else "ok"); sys.exit(1 if fl else 0)
    elif a.c == "run":
        run(a)
    else:
        sys.exit(analyze(a))

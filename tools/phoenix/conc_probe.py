#!/usr/bin/env python3
"""LEVIATHAN ASCENDANT Phase V probe: retrieval, isolation, cancellation and warm-prefix behaviour on a many-slot server with every slot occupied.

Boots the engine once with the profile's flags, then runs phases (--phases A,B,C,D):
  A  N concurrent sessions, each with its own needle prompt (lv05 build, seed = seed-base + i) at ~97.5% of the slot context; every reply is graded per
     project name (exact code only) and cross-session contamination is counted: a miss whose code is a code of ANOTHER session's prompt.
  B  N concurrent sessions again with new seeds; --cancel of them are aborted mid-prefill (socket closed), the survivors are graded, then --cancel
     fresh sessions reuse the freed slots and are graded.
  C  warm prefix: --warm prompts of phase A are re-sent alone; graded, and the engine's own `done ... pp=T/Cc` line gives the cached count.
  D  --short sequential retrievals at --short-ctx tokens (a shorter context on the same server).
Evidence is the engine's own server.out lines (banner, `done` lines, errors) and the graded replies; nothing is read from file names.
Output: OUT/result.json. Exit 0 always; the verdict is in result.json['verdict'].
"""
import argparse, json, os, pathlib, re, shlex, signal, subprocess, sys, threading, time, urllib.request, http.client

sys.path.insert(0, "/var/lib/foxfire/leviathan/lv05/tools")
import lv05_ctxprobe as P  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18571)
ap.add_argument("--ctx", type=int, required=True, help="per-slot context (the profile's)"); ap.add_argument("--sessions", type=int, required=True)
ap.add_argument("--server-args", required=True, help="flags after the fixed prefix, shell-quoted")
ap.add_argument("--phases", default="A,B,C"); ap.add_argument("--seed-base", type=int, default=9000)
ap.add_argument("--cancel", type=int, default=2); ap.add_argument("--warm", type=int, default=2)
ap.add_argument("--short", type=int, default=0); ap.add_argument("--short-ctx", type=int, default=524288)
ap.add_argument("--max-tokens", type=int, default=6000); ap.add_argument("--decoys", type=int, default=4)
ap.add_argument("--cancel-after", type=float, default=25.0)
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
URL = f"http://127.0.0.1:{a.port}"
res = {"ctx": a.ctx, "sessions": a.sessions, "server_args": a.server_args, "phases": {}}


def post(path, body, timeout=14400):
    rq = urllib.request.Request(URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(rq, timeout=timeout))


def count(text):
    return post("/v1/messages/count_tokens", {"model": "x", "max_tokens": 1, "messages": [{"role": "user", "content": text}]})["input_tokens"]


def body_for(text):
    return {"messages": [{"role": "user", "content": text}], "temperature": 0, "max_tokens": a.max_tokens, "stream": False, "reasoning_effort": "low"}


def lines_for(ctx_tokens, ctxlabel):
    """haystack lines for a prompt of ~ctx_tokens: counted calibration on the MEAN of three of this run's own seeds (a single seed was 2.8 % short at 256K)"""
    n = max(200, int(ctx_tokens / 33))
    seeds = [a.seed_base, a.seed_base + 1, a.seed_base + 1001]
    c = ctx_tokens
    for _ in range(3):
        cs = [count(P.build(n, sd, ctxlabel, a.decoys)[0]) for sd in seeds]
        c = sum(cs) / len(cs)
        if abs(c - ctx_tokens) < ctx_tokens // 400:
            break
        n = max(50, int(n * ctx_tokens / c))
    return n, int(c)


def prompt_for(seed, n, ctxlabel):
    return P.build(n, seed, ctxlabel, a.decoys)


def codes_of(slots):
    return {s["code"] for s in slots}


def run_one(seed, n, ctxlabel, results, key, abort_after=None):
    text, slots = prompt_for(seed, n, ctxlabel)
    if ctxlabel <= 65536:   # per-seed prompt length varies by a few percent at small contexts: count and rescale until it fits (large contexts vary by under 0.5 %)
        for _ in range(5):
            c = count(text)
            if c + a.max_tokens + 64 <= ctxlabel:
                break
            n = max(50, int(n * (ctxlabel - a.max_tokens - 400) / c))
            text, slots = prompt_for(seed, n, ctxlabel)
    t0 = time.time()
    rec = {"seed": seed, "slots_want": [(s["name"], s["code"]) for s in slots]}
    results[key] = rec
    try:
        if abort_after is None:
            r = post("/v1/chat/completions", body_for(text))
            reply = r["choices"][0]["message"].get("content") or ""
            rec.update({"prompt_tokens": r.get("usage", {}).get("prompt_tokens"), "completion_tokens": r.get("usage", {}).get("completion_tokens"),
                        "reply": reply[:300], "grade": P.grade(reply, slots), "s": round(time.time() - t0, 1), "finish": r["choices"][0].get("finish_reason")})
        else:
            hc = http.client.HTTPConnection("127.0.0.1", a.port, timeout=14400)
            hc.request("POST", "/v1/chat/completions", json.dumps(body_for(text)), {"Content-Type": "application/json"})
            time.sleep(abort_after)
            hc.sock.close()
            rec.update({"aborted_after_s": abort_after})
    except Exception as e:  # noqa: BLE001
        rec["error"] = f"{type(e).__name__}: {e}"[:300]
    rec["codes"] = sorted(codes_of(slots))


def grade_set(recs, tag):
    all_codes = {k: set(v["codes"]) for k, v in recs.items()}
    out = {"slots": 0, "ok": 0, "contaminated": 0, "kinds": {}, "errors": [], "sessions_all_ok": 0}
    for k, v in recs.items():
        if "grade" not in v:
            if "aborted_after_s" not in v:
                out["errors"].append({"key": k, "error": v.get("error")})
            continue
        okall = True
        for g in v["grade"]:
            out["slots"] += 1
            out["ok"] += int(g["ok"])
            out["kinds"][g["kind"]] = out["kinds"].get(g["kind"], 0) + 1
            if not g["ok"]:
                okall = False
                other = set().union(*[c for kk, c in all_codes.items() if recs[kk]["seed"] != v["seed"]]) if len(all_codes) > 1 else set()
                if g.get("got") in other:
                    out["contaminated"] += 1
        out["sessions_all_ok"] += int(okall)
    return out


cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(a.ctx), "--greedy", "--gpu", "0", "--kv", "nvfp4"] + shlex.split(a.server_args)
home = OUT / "home"; home.mkdir(exist_ok=True)
so = open(OUT / "server.out", "w")
p = subprocess.Popen(cmd, stdout=so, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
res["cmd"] = cmd
res["env"] = {k: v for k, v in os.environ.items() if k.startswith("BASALT_")}
try:
    t0 = time.monotonic()
    while True:
        if p.poll() is not None:
            raise SystemExit("server exited")
        try:
            if json.load(urllib.request.urlopen(URL + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded":
                break
        except Exception:
            pass
        if time.monotonic() - t0 > 1500:
            raise SystemExit("not loaded")
        time.sleep(0.5)
    res["banner"] = [l.rstrip() for l in open(OUT / "server.out", errors="replace") if l.startswith("[server]") and (" ctx=" in l or " slots " in l or " kv " in l)][:6]
    target = int(a.ctx * 0.975) - a.max_tokens - 500
    n, c = lines_for(target, a.ctx)
    res["haystack_lines"] = n; res["calibration_tokens"] = c; res["target_tokens"] = target
    ph = a.phases.split(",")
    S = a.sessions
    if "A" in ph:
        recs = {}
        th = [threading.Thread(target=run_one, args=(a.seed_base + i, n, a.ctx, recs, f"A{i}")) for i in range(S)]
        t1 = time.time()
        [t.start() for t in th]; [t.join() for t in th]
        res["phases"]["A"] = dict(grade_set(recs, "A"), wall_s=round(time.time() - t1, 1), items=recs)
        print("A", {k: v for k, v in res["phases"]["A"].items() if k != "items"}, flush=True)
    if "B" in ph:
        recs = {}
        base = a.seed_base + 1000
        th = []
        for i in range(S):
            ab = a.cancel_after if i < a.cancel else None
            th.append(threading.Thread(target=run_one, args=(base + i, n, a.ctx, recs, f"B{i}", ab)))
        t1 = time.time()
        [t.start() for t in th]; [t.join() for t in th]
        res["phases"]["B_survivors"] = dict(grade_set(recs, "B"), wall_s=round(time.time() - t1, 1), aborted=a.cancel, items=recs)
        print("B survivors", {k: v for k, v in res["phases"]["B_survivors"].items() if k != "items"}, flush=True)
        recs2 = {}
        th = [threading.Thread(target=run_one, args=(base + 500 + i, n, a.ctx, recs2, f"R{i}")) for i in range(a.cancel)]
        t1 = time.time()
        [t.start() for t in th]; [t.join() for t in th]
        res["phases"]["B_reuse"] = dict(grade_set(recs2, "R"), wall_s=round(time.time() - t1, 1), items=recs2)
        print("B reuse", {k: v for k, v in res["phases"]["B_reuse"].items() if k != "items"}, flush=True)
    if "C" in ph:
        # cold then warm: a fresh prompt is sent twice back to back; the second must find its prefix in the idle slot (the engine's `pp=T/Cc` cached count)
        recs = {}
        for i in range(a.warm):
            run_one(a.seed_base + 5000 + i, n, a.ctx, recs, f"C{i}cold")
            run_one(a.seed_base + 5000 + i, n, a.ctx, recs, f"C{i}warm")
        res["phases"]["C"] = dict(grade_set(recs, "C"), items=recs)
        print("C", {k: v for k, v in res["phases"]["C"].items() if k != "items"}, flush=True)
    if "D" in ph and a.short:
        ts = int(a.short_ctx * 0.975) - a.max_tokens - 500
        n2, c2 = lines_for(ts, a.short_ctx)
        recs = {}
        for i in range(a.short):
            run_one(a.seed_base + 3000 + i, n2, a.short_ctx, recs, f"D{i}")
        res["phases"]["D"] = dict(grade_set(recs, "D"), target_tokens=ts, calibration_tokens=c2, items=recs)
        print("D", {k: v for k, v in res["phases"]["D"].items() if k != "items"}, flush=True)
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
    so.close()
txt = open(OUT / "server.out", errors="replace").read()
res["server_done_lines"] = len(re.findall(r"\bdone\b", txt))
res["server_cached_lines"] = [l for l in txt.splitlines() if " done " in l and re.search(r"pp=\d+/[1-9]\d*c", l)][:20]
res["server_error_lines"] = [l for l in txt.splitlines() if re.search(r"error|panic|overflow|abort|cancel", l, re.I)][:20]
res["verdict"] = {k: {"slots": v.get("slots"), "ok": v.get("ok"), "contaminated": v.get("contaminated"), "errors": len(v.get("errors", []))} for k, v in res["phases"].items()}
(OUT / "result.json").write_text(json.dumps(res, indent=1))
print("RESULT", json.dumps(res["verdict"]))

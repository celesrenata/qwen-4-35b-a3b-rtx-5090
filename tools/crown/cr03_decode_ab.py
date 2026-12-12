#!/usr/bin/env python3
"""CROWN CR-03 (#2179): decode tok/s A/B at ~128K context. Arms are engines (--arm NAME=ENGINE_STORE_PATH), modes spec0 (native) and dflash8 (DFlash2 depth 8).
One server boot per (round, mode, arm), arms alternating inside a round; each boot answers one warm-up request (graph capture, same prompt) and then one measured
request: a ~128K-token prompt, greedy, max_tokens N, streamed with usage, decode rate = (completion_tokens - 1) / (time of the last chunk - time of the first chunk).
Evidence is the server's own: usage.prompt_tokens must be >= --min-prompt and the engine log must show the process loaded; the arms' greedy outputs are hashed and must be equal.
  cr03_decode_ab.py --arm base=/nix/store/.. --arm n2179=/nix/store/.. --serve-py P --pack K --prof F --out DIR [--rounds 3] [--modes spec0,dflash8]
  cr03_decode_ab.py selftest
Writes DIR/ab.json (rows, per mode/arm tok/s list, mean, spread = max-min, harness_ok, problems); prints pass or fail on the last line."""
import argparse, hashlib, json, os, pathlib, re, shlex, signal, statistics, subprocess, sys, time, urllib.request


def body_text(n):
    return "\n".join(f"Line {i}: the quarterly report for unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(n))


def decode_rate(chunks, completion_tokens):
    """chunks: [(t, n_content_chars)] of the content-bearing chunks; rate over the first-to-last span."""
    c = [t for t, n in chunks if n > 0]
    if len(c) < 2 or completion_tokens < 2 or c[-1] <= c[0]:
        return None
    return (completion_tokens - 1) / (c[-1] - c[0])


def analyze(rows, arms, modes, rounds, min_prompt):
    """rows: dicts {round, mode, arm, loaded, prompt_tokens, completion_tokens, tok_s, sha}; returns the verdict structure."""
    bad = []; out = {}
    for m in modes:
        for a in arms:
            v = [r["tok_s"] for r in rows if r["mode"] == m and r["arm"] == a and r.get("tok_s")]
            if len(v) != rounds: bad.append(f"{m}/{a}: {len(v)} of {rounds} measurements")
            out[f"{m}/{a}"] = {"tok_s": v, "mean": round(statistics.mean(v), 2) if v else None, "spread": round(max(v) - min(v), 2) if v else None}
        for r in (x for x in rows if x["mode"] == m):
            if not r.get("loaded"): bad.append(f"{m}/{r['arm']}/r{r['round']}: not loaded")
            if (r.get("prompt_tokens") or 0) < min_prompt: bad.append(f"{m}/{r['arm']}/r{r['round']}: prompt_tokens {r.get('prompt_tokens')} < {min_prompt}")
        shas = {r["sha"] for r in rows if r["mode"] == m and r.get("sha")}
        out[f"{m}/greedy_outputs_equal"] = len(shas) == 1
        if len(shas) != 1: bad.append(f"{m}: greedy outputs differ across arms/rounds ({len(shas)} distinct)")
    return {"summary": out, "problems": bad, "harness_ok": not bad}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", action="append", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True)
    ap.add_argument("--prof", required=True); ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18433)
    ap.add_argument("--rounds", type=int, default=3); ap.add_argument("--modes", default="spec0,dflash8"); ap.add_argument("--target-tokens", type=int, default=126000)
    ap.add_argument("--min-prompt", type=int, default=100000); ap.add_argument("--max-tokens", type=int, default=600); ap.add_argument("--extra", default="")
    a = ap.parse_args()
    arms = dict(x.split("=", 1) for x in a.arm); modes = a.modes.split(","); OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)

    def boot(mode, tag, engine):
        d = OUT / tag; d.mkdir(exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
        cmd = [engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "135168", "--greedy", "--gpu", "0",
               "--eos-ids", "248046,248044", "--kv", "nvfp4", "--expert-profile", a.prof, "--max-running", "1", "--prefill", "16384"]
        if mode == "spec0": cmd += ["--spec", "0"]
        else:
            m = re.match(r"dflash(\d+)$", mode); cmd += ["--spec", m.group(1), "--drafter", "dflash2"]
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
        return p, out, cmd, ok

    def stop(p, out):
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(p.pid, s)
            except ProcessLookupError: break
            try: p.wait(timeout=60); break
            except subprocess.TimeoutExpired: continue
        out.close()

    def ask(lines, max_tokens):
        body = {"messages": [{"role": "user", "content": "[cr03-2179] Below is a report.\n" + body_text(lines) +
                              "\nWrite a very long, detailed analysis of this report, section by section, with many examples. Do not stop early."}],
                "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": True, "stream_options": {"include_usage": True}}
        r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        chunks = []; text = []; usage = {}
        with urllib.request.urlopen(r, timeout=3600) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:") or line == "data: [DONE]": continue
                j = json.loads(line[5:]); t = time.monotonic()
                if j.get("usage"): usage = j["usage"]
                for c in j.get("choices") or []:
                    s = (c.get("delta") or {}).get("content") or ""
                    if s: chunks.append((t, len(s))); text.append(s)
        return chunks, "".join(text), usage

    rows = []
    lines = None
    for rnd in range(1, a.rounds + 1):
        for mode in modes:
            for name, engine in arms.items():
                tag = f"r{rnd}-{mode}-{name}"; p, out, cmd, ok = boot(mode, tag, engine)
                row = {"round": rnd, "mode": mode, "arm": name, "engine": engine, "loaded": ok, "cmd_has_engine": any(engine in c for c in cmd)}
                try:
                    if ok:
                        if lines is None:   # calibrate lines -> tokens once, on the first booted server
                            _, _, u = ask(400, 1); per = u["prompt_tokens"] / 400.0; lines = int(a.target_tokens / per)
                            print(f"calibration: {per:.2f} tokens/line -> {lines} lines", file=sys.stderr)
                        ask(lines, 64)   # warm-up: graph capture, prefill path
                        chunks, text, u = ask(lines, a.max_tokens)
                        row.update(prompt_tokens=u.get("prompt_tokens"), completion_tokens=u.get("completion_tokens"), tok_s=decode_rate(chunks, u.get("completion_tokens") or 0),
                                   sha=hashlib.sha256(text.encode()).hexdigest(), head=text[:100])
                        if row["tok_s"]: row["tok_s"] = round(row["tok_s"], 2)
                except Exception as ex:
                    row["error"] = f"{type(ex).__name__}: {ex}"
                finally:
                    stop(p, out)
                print(json.dumps({k: v for k, v in row.items() if k != "head"}), file=sys.stderr); rows.append(row)
    res = analyze(rows, list(arms), modes, a.rounds, a.min_prompt)
    res.update(rows=rows, arms=arms, lines=lines)
    (OUT / "ab.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res["summary"], indent=1)); print("pass" if res["harness_ok"] else "fail")


def selftest():
    assert decode_rate([(0.0, 1), (1.0, 1), (2.0, 1)], 11) == 5.0
    assert decode_rate([(0.0, 1)], 11) is None
    rows = [{"round": r, "mode": "spec0", "arm": a, "loaded": True, "prompt_tokens": 120000, "tok_s": 300.0 + r, "sha": "x"} for r in (1, 2, 3) for a in ("base", "n")]
    ok = analyze(rows, ["base", "n"], ["spec0"], 3, 100000)
    assert ok["harness_ok"] and ok["summary"]["spec0/base"]["spread"] == 2.0
    rows[0]["sha"] = "y"; rows[1]["prompt_tokens"] = 5000; rows[2]["tok_s"] = None
    bad = analyze(rows, ["base", "n"], ["spec0"], 3, 100000)
    assert not bad["harness_ok"] and len(bad["problems"]) >= 3, bad
    print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["selftest"] else main()

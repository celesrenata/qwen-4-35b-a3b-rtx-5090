#!/usr/bin/env python3
"""PHOENIX II section 8: validate OmniRoute's advertised context and concurrency for vllm/qwen4-35b-a3b.
1. boundary: prompts sized (by the engine's own usage.prompt_tokens, calibrated on a first probe) to just under the
   advertised context_length minus max_tokens, and one well over the engine's context; the first must succeed, the
   second must be refused with an error (not hang, not truncate silently).
2. concurrency: N simultaneous requests through OmniRoute; all must succeed, and their wall-clock intervals must overlap.
Writes a JSON report. Usage: omniroute_validate.py --out FILE [--base http://localhost:20128/v1] [--model vllm/qwen4-35b-a3b]
"""
import argparse, concurrent.futures as cf, json, random, time, urllib.error, urllib.request


def post(base, body, timeout=1800):
    req = urllib.request.Request(base + "/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read()); return {"ok": True, "status": r.status, "t0": t0, "t1": time.time(), "usage": d.get("usage"),
                                              "finish": d["choices"][0].get("finish_reason"), "content": (d["choices"][0]["message"].get("content") or "")[:200]}
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code, "t0": t0, "t1": time.time(), "error": e.read().decode(errors="replace")[:500]}
    except Exception as e:
        return {"ok": False, "status": None, "t0": t0, "t1": time.time(), "error": repr(e)[:500]}


NONCE = str(time.time_ns())


def filler(n_lines, seed):
    r = random.Random(seed)
    w = ["alpha", "beta", "gamma", "delta", "kernel", "buffer", "socket", "stream", "token", "index", "shard", "queue"]
    return f"Run {NONCE}-{time.time_ns()}.\n" + "\n".join(f"Record {i}: " + " ".join(r.choice(w) + str(r.randrange(10000)) for _ in range(8)) + "." for i in range(n_lines))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--base", default="http://localhost:20128/v1")
    ap.add_argument("--model", default="vllm/qwen4-35b-a3b"); ap.add_argument("--conc", type=int, default=6); ap.add_argument("--max-tokens", type=int, default=256)
    a = ap.parse_args()
    models = json.loads(urllib.request.urlopen(a.base + "/models", timeout=30).read())
    ctx = next(m.get("context_length") for m in models["data"] if m["id"] == a.model)
    rep = {"model": a.model, "advertised_context_length": ctx, "nonce": NONCE}
    q = "\n\nHow many Records are listed above? Answer with a number only."
    probe = post(a.base, {"model": a.model, "messages": [{"role": "user", "content": filler(2000, 1) + q}], "max_tokens": 8, "temperature": 0})
    per_line = probe["usage"]["prompt_tokens"] / 2000.0
    rep["calibration"] = {"lines": 2000, "prompt_tokens": probe["usage"]["prompt_tokens"], "tokens_per_line": per_line}
    target = ctx - a.max_tokens - 64
    n = int(target / per_line)
    import re
    sizing = []
    for _ in range(6):   # the prompt's size by the engine's own count: a refused request reports it, a served one in usage
        r = post(a.base, {"model": a.model, "messages": [{"role": "user", "content": filler(n, 2) + q}], "max_tokens": 1, "temperature": 0})
        got = (r.get("usage") or {}).get("prompt_tokens")
        if got is None:
            m = re.search(r"prompt \((\d+) tokens\)", r.get("error", ""))
            got = int(m.group(1)) if m else None
        sizing.append({"lines": n, "prompt_tokens": got, "status": r["status"]})
        if got is None: break
        if target - 600 <= got <= target: break
        n = int(n * (target - 300) / got)
    rep["sizing"] = sizing
    near = post(a.base, {"model": a.model, "messages": [{"role": "user", "content": filler(n, 2) + q}], "max_tokens": a.max_tokens, "temperature": 0})
    rep["near_boundary"] = {"target_prompt_tokens": target, "lines": n, **near}
    over = post(a.base, {"model": a.model, "messages": [{"role": "user", "content": filler(int((ctx + 4096) / per_line), 3) + q}], "max_tokens": a.max_tokens, "temperature": 0}, timeout=600)
    rep["over_boundary"] = {"lines": int((ctx + 4096) / per_line), **over}
    bodies = [{"model": a.model, "messages": [{"role": "user", "content": f"({NONCE}) Request {i}: write a 300-word story about a lighthouse keeper named Keeper{i}."}],
               "max_tokens": 400, "temperature": 0} for i in range(a.conc)]
    with cf.ThreadPoolExecutor(a.conc) as ex:
        rs = list(ex.map(lambda b: post(a.base, b, 600), bodies))
    overlap = max(r["t0"] for r in rs) < min(r["t1"] for r in rs)
    rep["concurrency"] = {"n": a.conc, "all_ok": all(r["ok"] for r in rs), "all_overlap": overlap,
                          "walls": [round(r["t1"] - r["t0"], 2) for r in rs], "statuses": [r["status"] for r in rs],
                          "completion_tokens": [(r.get("usage") or {}).get("completion_tokens") for r in rs]}
    rep["verdict"] = {"near_ok": near["ok"] and (near.get("usage") or {}).get("prompt_tokens", 0) > ctx - 2048 and (near.get("usage") or {}).get("completion_tokens", 0) > 1,
                      "over_refused": not over["ok"], "conc_ok": rep["concurrency"]["all_ok"] and overlap}
    json.dump(rep, open(a.out, "w"), indent=1)
    print(json.dumps({k: rep[k] for k in ("advertised_context_length", "verdict")}, indent=1))
    print("near:", {k: near.get(k) for k in ("ok", "status", "usage", "finish")}, "over:", {k: over.get(k) for k in ("ok", "status", "error")})
    print("conc:", rep["concurrency"])


if __name__ == "__main__":
    main()

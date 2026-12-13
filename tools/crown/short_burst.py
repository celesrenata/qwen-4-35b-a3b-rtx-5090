#!/usr/bin/env python3
"""Short-prompt burst probe for upstream issue #2429 / PR #2434 (CROWN up3 FEAT-003).
N concurrent, distinct, short (about 48 tokens) greedy prompts, each starting with a nonce so none can reuse another's cache entry.
Client side: TTFT per request (p50/p95/mean), aggregate output tok/s. Engine side: the `prompt N tokens = R reused + X read in T ms ... K checkpoints`
lines of the burst, so the split read at the turn checkpoint (K >= 1) is counted from the engine's own log, not inferred.
Subcommands
  compare control engine vs new engine under the same flags (gain beyond the A/A spread)
  run     boot basalt serve (mtbench runner's Server) with --server-args, run bursts of --sizes, --repeats times, write burst.json
  decide  read several burst.json of the default-cache arm and of the cache-off arm, write decision.json
The decision rule (decide): per burst size, the default arm's mean TTFT (mean of the per-run means) must exceed the cache-off arm's by more than the
A/A spread (the larger of the two arms' max-min of per-run mean TTFT), AND the default arm's engine lines must show reads split at the turn
checkpoint (checkpoints >= 1) that the cache-off arm does not show. The issue's size is 32: `reproduces` is decided at 32, sizes 8 and 16 are reported.
Every request must be complete by identity_guard (finish_reason stop|length, completion_tokens > 0, no error) or the run fails.
Standard library only."""
import argparse
import hashlib
import json
import re
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "mtbench"))
import identity_guard as IG  # noqa: E402
import metrics as M  # noqa: E402
DONE = re.compile(r"prompt (\d+) tokens = (\d+) reused \+ (\d+)(?: of (\d+))? read in ([\d.]+) ms \(([\d.]+) tok/s\)([^\n]*)")
CKPT = re.compile(r"(\d+) checkpoints")
CRASH = re.compile(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access|CUDA error|terminate called")
ERRLINE = re.compile(r"^ERR |basalt serve: error|failed to|cannot back", re.M)
ISSUE_SIZE = 32
TOPICS = ["the water cycle", "binary search", "how vaccines work", "the French revolution", "a sourdough starter", "tide pools", "TCP congestion control",
          "the Doppler effect", "composting at home", "the rules of chess", "plate tectonics", "how a bill becomes law", "photosynthesis", "garbage collection",
          "the Silk Road", "mortgage amortization", "bird migration", "public key encryption", "the moon landing", "how espresso is made"]
FORMS = ["Explain {t} to a curious teenager in two sentences.", "Give a short, practical summary of {t}.",
         "Name the three most common myths about {t}.", "Write a friendly paragraph about {t}."]
def make_prompt(i, nonce):
    """distinct short prompt number i: a short nonce tag first (no shared prefix beyond the tag's own characters), then a varied request;
    with the chat template this is about 48 prompt tokens (the engine's own `prompt N tokens` line says exactly)"""
    t = TOPICS[i % len(TOPICS)]
    f = FORMS[(i // len(TOPICS) + i) % len(FORMS)].format(t=t)
    tag = hashlib.sha1(str(nonce).encode()).hexdigest()[:6]
    return f"[{tag}-{i:03d}] {f} Be brief."
def engine_lines(log):
    """one dict per request-end line of the log; checkpoints = the `K checkpoints` count of the line (0 when absent)"""
    out = []
    for m in DONE.finditer(log):
        c = CKPT.search(m[7])
        out.append(dict(prompt=int(m[1]), reused=int(m[2]), read=int(m[3]), of=int(m[4] or m[3]), prefill_ms=float(m[5]), prefill_tok_s=float(m[6]),
                        checkpoints=int(c[1]) if c else 0, cancelled="(cancelled)" in m[7]))
    return out
def engine_summary(lines):
    n = len(lines)
    return {"lines": n, "prompt_tokens": sum(l["prompt"] for l in lines), "reused_tokens": sum(l["reused"] for l in lines),
            "read_tokens": sum(l["read"] for l in lines), "split_reads": sum(1 for l in lines if l["checkpoints"] >= 1),
            "checkpoints": sum(l["checkpoints"] for l in lines), "reads_with_reuse": sum(1 for l in lines if l["reused"] > 0),
            "prefill_ms": M.percentiles([l["prefill_ms"] for l in lines]), "prompt_tokens_p50": M.percentiles([l["prompt"] for l in lines])["p50"]}
def burst(chat_fn, url, size, nonce, max_tokens=192):
    """size concurrent requests released together; returns (records, burst wall seconds). chat_fn(url, messages, max_tokens) -> runner.chat dict"""
    recs, lock = [None] * size, threading.Lock()
    gate = threading.Barrier(size)
    def one(i):
        gate.wait()
        r = chat_fn(url, [{"role": "user", "content": make_prompt(i, nonce)}], max_tokens)
        rec = {"i": i, "error": bool(r.get("error")), "status": r.get("status"), "finish_reason": r.get("finish_reason"),
               "completion_tokens": r.get("completion_tokens"), "prompt_tokens": r.get("prompt_tokens"), "ttft_s": r.get("ttft_s"), "wall_s": r.get("wall_s")}
        with lock:
            recs[i] = rec
    t0 = time.time()
    ths = [threading.Thread(target=one, args=(i,)) for i in range(size)]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    return recs, time.time() - t0
def burst_stats(recs, wall_s):
    ok = [r for r in recs if not r["error"]]
    ttft = [r["ttft_s"] for r in ok if r["ttft_s"] is not None]
    toks = sum(r["completion_tokens"] or 0 for r in ok)
    bad = [(r["i"], IG.why(r)) for r in recs if IG.why(r)]
    return {"requests": len(recs), "incomplete": bad, "ttft_mean_s": round(sum(ttft) / len(ttft), 4) if ttft else None, "ttft_s": M.percentiles(ttft),
            "wall_s": round(wall_s, 3), "completion_tokens": toks, "agg_tok_s": round(toks / wall_s, 2) if wall_s > 0 else None,
            "prompt_tokens_p50": M.percentiles([r["prompt_tokens"] for r in ok if r["prompt_tokens"] is not None])["p50"]}
def rng(xs):
    xs = [x for x in xs if x is not None]
    return round(max(xs) - min(xs), 4) if xs else None
def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None
def arm_numbers(runs, size):
    """runs: list of burst.json dicts of one arm -> per-size numbers over all repeats of all runs"""
    bs = [b for r in runs for b in r["bursts"] if b["size"] == size]
    ttft = [b["stats"]["ttft_mean_s"] for b in bs]
    p95 = [b["stats"]["ttft_s"]["p95"] for b in bs]
    tok = [b["stats"]["agg_tok_s"] for b in bs]
    lines = [l for b in bs for l in b["engine_lines"]]
    return {"bursts": len(bs), "ttft_mean_s_runs": ttft, "ttft_mean_s": round(mean(ttft), 4) if ttft else None, "ttft_aa_range_s": rng(ttft),
            "ttft_p95_s_mean": round(mean(p95), 4) if p95 else None, "agg_tok_s_mean": round(mean(tok), 2) if tok else None, "agg_tok_s_runs": tok,
            "engine": engine_summary(lines), "incomplete": sum(len(b["stats"]["incomplete"]) for b in bs)}
def decide(default_runs, off_runs, sizes=(8, 16, 32)):
    per = {}
    for size in sizes:
        d, o = arm_numbers(default_runs, size), arm_numbers(off_runs, size)
        if d["ttft_mean_s"] is None or o["ttft_mean_s"] is None:
            per[str(size)] = {"default": d, "off": o, "excess_s": None, "aa_spread_s": None, "ttft_excess_beyond_aa": False, "split_reads_seen": False, "reproduces": False}
            continue
        excess = d["ttft_mean_s"] - o["ttft_mean_s"]
        spread = max(d["ttft_aa_range_s"] or 0.0, o["ttft_aa_range_s"] or 0.0)
        split = d["engine"]["split_reads"] > 0 and o["engine"]["split_reads"] == 0
        per[str(size)] = {"default": d, "off": o, "excess_s": round(excess, 4), "excess_pct": round(100 * excess / o["ttft_mean_s"], 1) if o["ttft_mean_s"] else None,
                          "aa_spread_s": spread, "ttft_excess_beyond_aa": excess > spread and excess > 0, "split_reads_seen": split,
                          "tok_s_default_over_off": round(d["agg_tok_s_mean"] / o["agg_tok_s_mean"], 3) if o["agg_tok_s_mean"] else None,
                          "reproduces": bool(excess > spread and excess > 0 and split)}
    key = per.get(str(ISSUE_SIZE), {})
    complete = all(a["incomplete"] == 0 for p in per.values() for a in (p["default"], p["off"])) and all(
        p["default"]["bursts"] > 0 and p["off"]["bursts"] > 0 for p in per.values())
    return {"rule": __doc__.split("Subcommands")[1].split("Every request")[0].strip(), "issue_size": ISSUE_SIZE, "per_size": per,
            "harness_complete": complete, "reproduces": bool(complete and key.get("reproduces")),
            "reproduces_at_sizes": [s for s, p in per.items() if p["reproduces"]]}
def compare_arms(ctl_runs, new_runs, sizes=(8, 16, 32)):
    """control engine vs new engine under the same flags: per size, TTFT mean improvement (ctl - new) against the A/A spread of both arms"""
    per = {}
    for size in sizes:
        c, n = arm_numbers(ctl_runs, size), arm_numbers(new_runs, size)
        if c["ttft_mean_s"] is None or n["ttft_mean_s"] is None:
            per[str(size)] = {"ctl": c, "new": n, "improved": False, "regressed": False}
            continue
        gain = c["ttft_mean_s"] - n["ttft_mean_s"]
        spread = max(c["ttft_aa_range_s"] or 0.0, n["ttft_aa_range_s"] or 0.0)
        tok = (n["agg_tok_s_mean"] / c["agg_tok_s_mean"]) if c["agg_tok_s_mean"] else None
        tok_spread = max(rng(c["agg_tok_s_runs"]) or 0.0, rng(n["agg_tok_s_runs"]) or 0.0)
        per[str(size)] = {"ctl": c, "new": n, "ttft_gain_s": round(gain, 4), "ttft_gain_pct": round(100 * gain / c["ttft_mean_s"], 1), "aa_spread_s": spread,
                          "improved": gain > spread and gain > 0, "regressed": -gain > spread and gain < 0, "tok_s_new_over_ctl": round(tok, 3) if tok else None,
                          "tok_s_gain": round(n["agg_tok_s_mean"] - c["agg_tok_s_mean"], 2), "tok_s_aa_spread": tok_spread,
                          "tok_s_improved": (n["agg_tok_s_mean"] - c["agg_tok_s_mean"]) > tok_spread}
    complete = all(p["ctl"]["incomplete"] == 0 and p["new"]["incomplete"] == 0 and p["ctl"]["bursts"] > 0 and p["new"]["bursts"] > 0 for p in per.values())
    return {"per_size": per, "harness_complete": complete, "improved_sizes": [k for k, p in per.items() if p["improved"]],
            "regressed_sizes": [k for k, p in per.items() if p["regressed"]]}
def run(a):
    sys.path.insert(0, str(HERE / "mtbench"))
    import runner as RN
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ns = SimpleNamespace(engine=a.engine, pack=a.pack, serve_py=a.serve_py, port=a.port, server_args=a.server_args, server_arg=[], prof=a.prof,
                         env=a.env or [], boot_timeout=a.boot_timeout)
    s = RN.Server(ns, out)
    res = {"label": a.label, "server_args": a.server_args, "cmd": s.cmd, "sizes": a.sizes, "repeats": a.repeats, "max_tokens": a.max_tokens, "bursts": []}
    try:
        if not s.up:
            res.update(verdict="fail", server_up=False, server_rc=s.rc)
            (out / "burst.json").write_text(json.dumps(res, indent=1, sort_keys=True))
            return 1
        url = f"http://127.0.0.1:{a.port}"
        chat = lambda u, m, mt: RN.chat(u, m, mt)  # noqa: E731
        burst(chat, url, 1, f"{a.label}-warm", 8)
        time.sleep(a.settle)
        for rep in range(a.repeats):
            for size in a.sizes:
                off = len(s.log())
                recs, wall = burst(chat, url, size, f"{a.label}-r{rep}-n{size}-{int(time.time()) % 100000}", a.max_tokens)
                time.sleep(a.settle)
                seg = s.log()[off:]
                res["bursts"].append({"size": size, "repeat": rep, "stats": burst_stats(recs, wall), "records": recs, "engine_lines": engine_lines(seg),
                                      "crash": bool(CRASH.search(seg)), "err_lines": [l[:200] for l in seg.splitlines() if ERRLINE.search(l)][:6]})
    finally:
        s.stop()
    res["server_rc"] = s.rc
    n_req = sum(b["size"] for b in res["bursts"])
    n_eng = sum(len(b["engine_lines"]) for b in res["bursts"])
    checks = {"server_up": True, "all_bursts_run": len(res["bursts"]) == a.repeats * len(a.sizes),
              "all_requests_complete": all(not b["stats"]["incomplete"] for b in res["bursts"]),
              "no_crash": not any(b["crash"] for b in res["bursts"]), "no_err_lines": not any(b["err_lines"] for b in res["bursts"]),
              "engine_line_per_request": n_eng >= n_req, "server_exit_clean": s.rc in (0, -2, -15, 130, 143)}
    res.update(checks=checks, requests=n_req, engine_lines=n_eng, verdict="pass" if all(checks.values()) else "fail")
    (out / "burst.json").write_text(json.dumps(res, indent=1, sort_keys=True, default=str))
    for b in res["bursts"]:
        st = b["stats"]
        print(f"{a.label} n={b['size']} rep={b['repeat']} ttft mean {st['ttft_mean_s']} p95 {st['ttft_s']['p95']} agg {st['agg_tok_s']} tok/s "
              f"split_reads {sum(1 for l in b['engine_lines'] if l['checkpoints'] >= 1)}/{len(b['engine_lines'])}")
    print(f"verdict {res['verdict']} {checks}")
    return 0
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--engine", required=True)
    r.add_argument("--pack", required=True)
    r.add_argument("--serve-py", required=True)
    r.add_argument("--prof")
    r.add_argument("--out", required=True)
    r.add_argument("--port", type=int, default=18093)
    r.add_argument("--server-args", default="")
    r.add_argument("--env", action="append")
    r.add_argument("--label", required=True)
    r.add_argument("--sizes", type=lambda s: [int(x) for x in s.split(",")], default=[8, 16, 32])
    r.add_argument("--repeats", type=int, default=3)
    r.add_argument("--max-tokens", type=int, default=192)
    r.add_argument("--settle", type=float, default=2.0)
    r.add_argument("--boot-timeout", type=float, default=2400)
    d = sub.add_parser("decide")
    d.add_argument("--default", nargs="+", required=True, help="burst.json files of the default prompt-cache arm")
    d.add_argument("--off", nargs="+", required=True, help="burst.json files of the --prompt-cache 0 arm")
    d.add_argument("--out", required=True)
    cmp_ = sub.add_parser("compare")
    cmp_.add_argument("--ctl", nargs="+", required=True)
    cmp_.add_argument("--new", nargs="+", required=True)
    cmp_.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "run":
        return run(a)
    if a.cmd == "compare":
        res = compare_arms([json.load(open(p)) for p in a.ctl], [json.load(open(p)) for p in a.new])
        Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True))
        for s, p in res["per_size"].items():
            print(f"n={s}: ctl {p['ctl']['ttft_mean_s']} s, new {p['new']['ttft_mean_s']} s, gain {p.get('ttft_gain_s')} s ({p.get('ttft_gain_pct')}%), A/A {p.get('aa_spread_s')} s, "
                  f"tok/s ctl {p['ctl']['agg_tok_s_mean']} new {p['new']['agg_tok_s_mean']} -> improved {p['improved']} regressed {p['regressed']}")
        print(f"harness_complete {res['harness_complete']} improved {res['improved_sizes']} regressed {res['regressed_sizes']}")
        return 0 if res["harness_complete"] else 1
    dr = [json.load(open(p)) for p in a.default]
    orr = [json.load(open(p)) for p in a.off]
    dec = decide(dr, orr)
    dec["inputs"] = {"default": a.default, "off": a.off}
    Path(a.out).write_text(json.dumps(dec, indent=1, sort_keys=True))
    for s, p in dec["per_size"].items():
        print(f"n={s}: default {p['default']['ttft_mean_s']} s, off {p['off']['ttft_mean_s']} s, excess {p['excess_s']} s, A/A {p['aa_spread_s']} s, "
              f"split reads default {p['default']['engine']['split_reads']}/{p['default']['engine']['lines']} off {p['off']['engine']['split_reads']}/{p['off']['engine']['lines']}"
              f" -> reproduces {p['reproduces']}")
    print(f"harness_complete {dec['harness_complete']} reproduces {dec['reproduces']}")
    return 0 if dec["harness_complete"] else 1
if __name__ == "__main__":
    sys.exit(main())

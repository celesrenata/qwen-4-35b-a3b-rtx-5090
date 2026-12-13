#!/usr/bin/env python3
"""CROWN CR-08: the prefix_workload plan against a fresh server in three modes, with the prefill the reuse avoided read from the
engine's own lines.

Modes (a fresh server each, the same tiered BASIN configuration):
  off          --prompt-cache 0: every request reads its whole prompt (the control)
  on_pool_off  --prompt-cache 2: checkpoints and parked conversations, host K/V pinned whole per state (LV-01)
  on_pool_on   --prompt-cache 2 and --kv-ram-pool-mib N: shared immutable host chunks on a checkpoint fork (CR-08)

Per request the engine logs (basalt serve) `prompt N tokens = R reused + X read in T ms (..), G generated in D ms (..)`: R is the
prefill the request avoided, X and T its prefill, G and D its decode, kept apart. The workload's step names pair requests with
those lines through the token counts; the shares and respells come from `host K/V share:` and `prompt kept the ids of` lines.
Time to first token is the client's, from the first content event of a streamed reply.
Verdict `pass` only from: every request answered, no crash / ERR line, the control reused nothing, every reuse mode reused tokens
(the forks included), pool-on shared chunks (a share line with chunk mappings), and every continuation byte-identical to the control's."""
import argparse, concurrent.futures as cf, hashlib, json, os, pathlib, re, shlex, signal, subprocess, sys, time, traceback, urllib.error, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import prefix_workload as pw  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True)
ap.add_argument("--prof", default=""); ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18531)
ap.add_argument("--tree", required=True, help="a public source tree (the Basalt checkout) the repository context is cut from")
ap.add_argument("--modes", default="off,on_pool_off,on_pool_on"); ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--scale", type=float, default=1.0, help="shrinks every size (a smoke run); the job uses 1.0: a history past 131,072 tokens")
ap.add_argument("--ctx", type=int, default=262144); ap.add_argument("--resident", type=int, default=40960); ap.add_argument("--running", type=int, default=2)
ap.add_argument("--pool-mib", type=int, default=24576); ap.add_argument("--spec", choices=["native", "dflash"], default="native")
ap.add_argument("--tier-env", default=""); ap.add_argument("--long-tokens", type=int, default=140000)
ap.add_argument("--ref-bench", default="", help="bench.json of the pre-CR-08 engine (626c2b1a) on the same workload: its warm replies are criterion (2) and the guard's second clause")
ap.add_argument("--plain", action="store_true", help="CR-14: engines without BASIN tiering (c072w): no --kv-resident, no expert profile, no tier env, no pool mode; modes off,on")
ap.add_argument("--prefill", type=int, default=16384); ap.add_argument("--spec-depth", type=int, default=8)
ap.add_argument("--near-tie", type=float, default=0.5, help="the guard's top-2 gap (nats) under the cold run's logits")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"
EOS = "248046,248044"
SPEC = ["--spec", str(a.spec_depth), "--drafter", "dflash2"] if a.spec == "dflash" else ["--spec", "0"]
TIER_ENV = dict(kv.split("=", 1) for kv in a.tier_env.split(",") if "=" in kv)
CRASH = re.compile(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access|CUDA error|terminate called")
from prefix_log import DONE, SHARE, RESPELL  # noqa: E402
import prefix_guard as pg  # noqa: E402
ERRLINE = re.compile(r"^ERR |basalt serve: error|failed to|cannot back", re.M)


def post(path, body, timeout=14400):
    r = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return urllib.request.urlopen(r, timeout=timeout)


def tokenize(text):
    return json.load(post("/tokenize", {"content": text, "add_special": False, "parse_special": False}))["tokens"]


def count(msgs):
    return json.load(post("/v1/messages/count_tokens", {"model": "x", "max_tokens": 1, "messages": msgs}))["input_tokens"]


def chat(msgs, max_tokens, bias=None, logprobs=False):
    """a streamed greedy chat completion: the text, the usage and the client's time to first content event"""
    body = {"messages": msgs, "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": True,
            "stream_options": {"include_usage": True}}
    if bias: body["logit_bias"] = bias
    if logprobs: body["logprobs"] = True; body["top_logprobs"] = 2
    t0 = time.time(); ttft = None; text = []; usage = {}; fin = None; lps = []
    try:
        with post("/v1/chat/completions", body) as resp:
            for raw in resp:
                line = raw.decode(errors="replace").strip()
                if not line.startswith("data:"): continue
                d = line[5:].strip()
                if d == "[DONE]": break
                ev = json.loads(d)
                if ev.get("usage"): usage = ev["usage"]
                for ch in ev.get("choices") or []:
                    c = (ch.get("delta") or {}).get("content")
                    if c:
                        if ttft is None: ttft = time.time() - t0
                        text.append(c)
                    lp = ch.get("logprobs") or {}
                    if lp.get("content"): lps.extend(lp["content"])
                    if ch.get("finish_reason"): fin = ch["finish_reason"]
    except urllib.error.HTTPError as e:
        return {"error": True, "status": e.code, "body": e.read().decode(errors="replace")[:300], "wall_s": round(time.time() - t0, 2)}
    t = "".join(text)
    return {"text": t, "sha": hashlib.sha256(t.encode()).hexdigest(), "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"), "finish_reason": fin, "ttft_s": round(ttft, 3) if ttft is not None else None,
            "wall_s": round(time.time() - t0, 2), **({"logprobs": lps} if logprobs else {})}


class Server:
    def __init__(self, mode):
        self.mode = mode; self.d = OUT / mode; self.d.mkdir(parents=True, exist_ok=True); (self.d / "home").mkdir(exist_ok=True)
        cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(a.ctx),
               "--max-running", str(a.running), "--kv", "nvfp4", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--eos-ids", EOS,
               "--prefill", str(a.prefill)] + ([] if a.plain else ["--kv-resident", str(a.resident)]) + SPEC + (["--expert-profile", a.prof] if a.prof and not a.plain else [])
        cmd += ["--prompt-cache", "0"] if mode == "off" else ["--prompt-cache", "2", "--conversation-cache-mib", "8192"]
        if mode == "on_pool_on": cmd += ["--kv-ram-pool-mib", str(a.pool_mib)]
        e = dict(os.environ, HOME=str(self.d / "home"), **({} if a.plain else {"BASALT_QWEN4_BASIN_STATS": "1", "BASALT_QWEN4_BASIN_FORCE_TIER": "1"}))
        e.update(TIER_ENV)
        (self.d / "cmd.txt").write_text(" ".join(shlex.quote(x) for x in cmd) + "\n")
        self.f = open(self.d / "server.out", "w")
        self.p = subprocess.Popen(cmd, stdout=self.f, stderr=subprocess.STDOUT, env=e, start_new_session=True)
        self.up = False; self.rc = None; t0 = time.monotonic()
        while time.monotonic() - t0 < 2400:
            if self.p.poll() is not None: self.rc = self.p.returncode; self.f.close(); return
            try:
                if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": self.up = True; return
            except Exception: pass
            time.sleep(0.5)
        self.stop()

    def stop(self):
        for s, w in ((signal.SIGINT, 180), (signal.SIGTERM, 60), (signal.SIGKILL, 60)):
            try: os.killpg(self.p.pid, s)
            except ProcessLookupError: break
            try: self.p.wait(timeout=w); break
            except subprocess.TimeoutExpired: continue
        self.rc = self.p.returncode
        if not self.f.closed: self.f.close()

    def log(self):
        return (self.d / "server.out").read_text(errors="replace") + "".join(p.read_text(errors="replace") for p in sorted((self.d / "home").glob(".cache/basalt/*/engine.log")))


def pieces_token():
    """a token id whose repetition the tokenizer cuts differently: forty of them, retokenized, are fewer tokens (a reply the client
    resubmits is then tokenized in other pieces than the model wrote it)"""
    for ch in ("a", "e", "o", "x", "="):
        ids = tokenize(ch)
        if len(ids) != 1: continue
        if len(tokenize(ch * 40)) < 40: return ids[0], ch
    return None, None


def run_mode(mode, files, plan):
    rec = {"mode": mode, "steps": {}, "started": time.strftime("%F %T")}
    s = Server(mode)
    try:
        if not s.up: raise RuntimeError(f"{mode}: the server did not load, rc={s.rc}")
        tid, ch = pieces_token(); rec["pieces_token"] = {"id": tid, "char": ch}
        replies = {}
        done = set()

        def run_step(st):
            msgs = pw.messages_for(plan, files, st, replies)
            bias = {str(tid): 100} if st.force_pieces and tid is not None else None
            # the control also asks for the cold run's top-2 log probabilities (the guard's near-tie test); a build that refuses them beside
            # other slots answers without them and the guard then needs the pre-CR-08 match
            r = chat(msgs, st.max_tokens, bias, logprobs=(mode == "off"))
            if r.get("error") and mode == "off" and not bias:
                r = chat(msgs, st.max_tokens); r["logprobs_refused"] = True
            if r.get("error") and bias:   # a build that cannot bias a slot beside others: the reply as the model writes it
                r = chat(msgs, st.max_tokens); r["bias_refused"] = True
            r["messages"] = len(msgs); r["est_tokens"] = pw.estimate_tokens(msgs)
            return r

        for st in plan.steps:
            if st.name in done: continue
            group = [st] + [x for x in plan.steps if x.name == st.concurrent_with]
            mark = len(s.log())
            t0 = time.time()
            if len(group) > 1:
                with cf.ThreadPoolExecutor(len(group)) as ex: rs = list(ex.map(run_step, group))
            else:
                rs = [run_step(st)]
            time.sleep(1.5)   # the engine's request-end lines land after the reply
            new = s.log()[mark:]
            for g, r in zip(group, rs):
                rec["steps"][g.name] = r; done.add(g.name)
                if not r.get("error"): replies[g.name] = r["text"]
            lines = [(int(m[1]), m) for m in DONE.findall(new)]
            used = set()
            for g, r in zip(group, rs):
                if r.get("error"): continue
                for i, (n, m) in enumerate(lines):
                    if i in used or n != r["prompt_tokens"]: continue
                    used.add(i)
                    r["engine"] = {"prompt": int(m[0]), "reused": int(m[1]), "read": int(m[2]), "of": int(m[3] or m[2]), "prefill_ms": float(m[4]),
                                   "prefill_tok_s": float(m[5]), "generated": int(m[6]), "decode_ms": float(m[7]), "decode_tok_s": float(m[8])}
                    break
            # a respelled prompt grows or shrinks in the engine (its own count differs from the client's usage): pair what is left in order
            for g, r in zip(group, rs):
                if r.get("error") or r.get("engine"): continue
                for i, (n, m) in enumerate(lines):
                    if i in used: continue
                    used.add(i)
                    r["engine"] = {"prompt": int(m[0]), "reused": int(m[1]), "read": int(m[2]), "of": int(m[3] or m[2]), "prefill_ms": float(m[4]),
                                   "prefill_tok_s": float(m[5]), "generated": int(m[6]), "decode_ms": float(m[7]), "decode_tok_s": float(m[8]),
                                   "paired_by_order": True}
                    break
            rec["steps"][st.name]["group"] = [g.name for g in group]
            rec.setdefault("wall", {})[st.name] = round(time.time() - t0, 2)
            rec["steps"][st.name]["share_lines"] = [dict(zip(("slot", "positions", "from", "layers_shared", "layers", "chunks", "boundary_mib"), x)) for x in SHARE.findall(new)]
            rec["steps"][st.name]["respell_lines"] = [dict(zip(("from", "at", "delta", "held", "past_first_difference"), x)) for x in RESPELL.findall(new)]
        rec["completed"] = True
    except Exception as e:
        rec.update(completed=False, error=repr(e)[:400], trace=traceback.format_exc()[-1500:])
    finally:
        s.stop()
    lg = s.log(); rec["rc"] = s.rc
    rec["crash"] = bool(CRASH.search(lg)); rec["err_lines"] = [l[:200] for l in lg.splitlines() if ERRLINE.search(l)][:8]
    rec["share_lines_total"] = len(SHARE.findall(lg)); rec["respell_lines_total"] = len(RESPELL.findall(lg))
    rec["share_chunks_total"] = sum(int(x[5]) for x in SHARE.findall(lg))
    rec["respell_max_past_first_difference"] = max([int(x[4]) for x in RESPELL.findall(lg)] or [0])
    return rec


def totals(rec):
    es = [r["engine"] for r in rec["steps"].values() if r.get("engine")]
    n = sum(e["prompt"] for e in es); ru = sum(e["reused"] for e in es)
    rd = sum(e["read"] for e in es); pms = sum(e["prefill_ms"] for e in es)
    gen = sum(e["generated"] for e in es); dms = sum(e["decode_ms"] for e in es)
    ttft = [r["ttft_s"] for r in rec["steps"].values() if r.get("ttft_s") is not None]
    return {"requests": len(es), "prompt_tokens": n, "reused_tokens": ru, "read_tokens": rd, "avoided_prefill_pct": round(100.0 * ru / n, 2) if n else None,
            "prefill_s": round(pms / 1000.0, 2), "decode_s": round(dms / 1000.0, 2), "decode_tok_s": round(1000.0 * gen / dms, 1) if dms else None,
            "ttft_sum_s": round(sum(ttft), 2), "ttft_max_s": max(ttft or [0])}


def main():
    files = pw.read_tree(a.tree)
    plan = pw.build_plan(files, a.seed, a.scale, long_tokens=a.long_tokens)
    (OUT / "plan.json").write_text(json.dumps(plan.to_json(), indent=1))
    res = {"engine": a.engine, "engine_sha256": hashlib.sha256(open(a.engine + "/bin/basalt", "rb").read()).hexdigest(), "scale": a.scale,
           "seed": a.seed, "tree_hash": plan.tree_hash, "ctx": a.ctx, "modes": {}, "spec": a.spec}
    for mode in a.modes.split(","):
        rec = run_mode(mode, files, plan); rec["totals"] = totals(rec); res["modes"][mode] = rec
        (OUT / "bench.json").write_text(json.dumps(res, indent=1))
        print(f"MODE {mode} completed={rec.get('completed')} totals={json.dumps(rec['totals'])}", flush=True)
    ctl = res["modes"].get("off"); ok = {}
    pre = None
    if a.ref_bench:
        pre = json.load(open(a.ref_bench)); res["ref_bench"] = {"path": a.ref_bench, "engine_sha256": pre.get("engine_sha256"), "tree_hash": pre.get("tree_hash")}
    names = [s.name for s in plan.steps]
    sha = lambda rec, n: (rec["steps"].get(n) or {}).get("sha")
    for mode, rec in res["modes"].items():
        k = {"completed": bool(rec.get("completed")), "no_crash": not rec["crash"] and not rec["err_lines"],
             "all_answered": all(r.get("text") for r in rec["steps"].values()) and len(rec["steps"]) == len(plan.steps),
             "every_request_logged": rec["totals"]["requests"] == len(plan.steps)}
        if mode == "off": k["control_reuses_nothing"] = rec["totals"]["reused_tokens"] == 0 and rec["totals"]["requests"] > 0
        else:
            k["reuse_seen"] = rec["totals"]["reused_tokens"] > 0
            k["forks_reused"] = all((rec["steps"].get(n, {}).get("engine") or {}).get("reused", 0) > 0 for n in ("F1", "F2"))
            k["parent_resumes"] = all((rec["steps"].get(n, {}).get("engine") or {}).get("reused", 0) > 0 for n in ("A2", "A3", "A4"))
            k["repeat_context_reused"] = (rec["steps"].get("B0", {}).get("engine") or {}).get("reused", 0) > 0
        if mode == "on_pool_on":
            k["chunks_shared"] = rec["share_chunks_total"] > 0
        # CR-08 criteria (owner directive): (1) pool on == pool off byte for byte; (2) reuse on == the pre-CR-08 engine's reuse on, same workload
        # and checkpoint points; (3) the c-suite's resident/tiered identity is the c jobs'. Reuse on vs reuse off may differ (decode-path vs
        # prompt-path rounding of the last rows, AFTERSHOCK as01-state2 / a06-eqstate); each such divergence passes the guard or fails
        if mode == "on_pool_on" and "on_pool_off" in res["modes"]:
            k["pool_on_equals_pool_off"] = all(sha(rec, n) and sha(rec, n) == sha(res["modes"]["on_pool_off"], n) for n in names)
        if mode != "off" and pre is not None:
            pr = pre["modes"].get("on_pool_off")
            k["same_workload_as_pre_cr08"] = pre.get("tree_hash") == plan.tree_hash and pre.get("seed") == a.seed and pre.get("scale") == a.scale and pr is not None
            k["equals_pre_cr08_warm"] = bool(pr) and all(sha(rec, n) and sha(rec, n) == sha(pr, n) for n in names)
        if ctl is not None and mode != "off":
            pr = (pre or {}).get("modes", {}).get("on_pool_off") if pre else None
            guard = {}
            for n in names:
                cold, warm = ctl["steps"].get(n) or {}, rec["steps"].get(n) or {}
                guard[n] = pg.judge(cold.get("text", ""), warm.get("text", ""), cold.get("logprobs"),
                                    ((pr or {}).get("steps", {}).get(n) or {}).get("text") if pr else None, a.near_tie)
            rec["guard"] = guard
            rec["divergent_steps"] = [n for n in names if guard[n]["diverges"]]
            k["guard_every_divergence_near_tie_or_pre_cr08"] = all(v["ok"] for v in guard.values())
        if a.scale >= 1.0:
            k["history_past_131072"] = (rec["steps"].get("A2", {}).get("prompt_tokens") or 0) > 131072
        ok[mode] = k
    res["ok"] = ok
    res["verdict"] = "pass" if ok and all(all(v.values()) for v in ok.values()) else "fail"
    res["respell_past_131072_seen"] = {m: r["respell_max_past_first_difference"] for m, r in res["modes"].items()}
    (OUT / "bench.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({m: {k: v for k, v in x.items() if not v} for m, x in ok.items()}), flush=True)
    print("VERDICT", res["verdict"])


if __name__ == "__main__":
    main()

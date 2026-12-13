#!/usr/bin/env python3
"""CR-15 priority 0: where does the cold-versus-warm greedy divergence on identical prompts come from?

Steps A0, A1 and B0 of the CR-14 prefix workload (prefix_workload.py, same seed, tree and scale as the CR-14/CR-15 prefix bench):
they are the steps whose cold and warm prompts are identical in that bench (A1 and B0 diverge; later steps carry each mode's
own earlier replies, so their prompts differ and they say nothing about reuse). A fresh server per arm, speculation off unless
--spec dflash, greedy, top-20 log probabilities on every request, BASALT_QSA_DUMP on (the engine's own per-chunk record of each
prompt read: QSA layer, first position p0, rows T, then the selected cells of every row).

Arms (QSA dump only on the B0 arms: a dump of A1's 134K-row read would be several GB)
  coldB  --prompt-cache 0: B0 read whole (the bench's control)                       [dump]
  warmB  --prompt-cache 2 --conversation-cache-mib 8192: A0 then B0 (B0 resumes the system-prompt checkpoint)   [dump]
  splitB --prompt-cache 2, fresh server, B0 alone (a cold read with checkpointing on: the partition the engine picks itself)   [dump]
  coldA  --prompt-cache 0: A0 then A1
  warmA  --prompt-cache 2: A0 then A1 (A1 resumes A0's turn-end checkpoint, A0's generated rows included)
  splitA --prompt-cache 2, fresh server, A1 alone (A0's reply as history, from coldA)
Evidence per arm and step: reply text and sha, per-token top-20 log probabilities, the engine's `prompt N tokens = R reused + X read`
line, and from the QSA dump the read's chunks (p0, T) and a hash of every row's selected cells by (layer, position).
Comparisons (written to result.json): replies and per-token log probabilities warm vs cold, warm vs split, split vs cold, over the
tokens where the replies still agree; QSA selections of the same absolute positions in two arms; the chunk partitions.
A warm reply equal to the split arm's (same partition, no restore) and different from the whole read's would put the divergence in
prompt partition arithmetic, not in the restore. Verdict `pass` = every arm's server came up, every request answered and logged,
a QSA dump was written by every arm and no crash line; the diagnosis itself is in result.json, not in the verdict."""
import argparse, hashlib, json, os, pathlib, re, shlex, signal, struct, subprocess, sys, time, urllib.error, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import prefix_workload as pw  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18537); ap.add_argument("--tree", required=True)
ap.add_argument("--seed", type=int, default=1); ap.add_argument("--scale", type=float, default=1.0); ap.add_argument("--long-tokens", type=int, default=135000)
ap.add_argument("--ctx", type=int, default=149504); ap.add_argument("--prefill", type=int, default=16384)
ap.add_argument("--spec", choices=["native", "dflash"], default="native"); ap.add_argument("--arms", default="coldB,warmB,splitB,coldA,warmA,splitA")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"
EOS = "248046,248044"
DONE = re.compile(r"prompt (\d+) tokens = (\d+) reused \+ (\d+)(?: of (\d+))? read")
CRASH = re.compile(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access|CUDA error|terminate called")


def post(path, body, timeout=7200):
    r = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return urllib.request.urlopen(r, timeout=timeout)


def chat(msgs, max_tokens):
    body = {"messages": msgs, "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "logprobs": True, "top_logprobs": 20}
    t0 = time.time()
    try:
        r = json.load(post("/v1/chat/completions", body))
    except urllib.error.HTTPError as e:
        return {"error": True, "status": e.code, "body": e.read().decode(errors="replace")[:300]}
    ch = r["choices"][0]; t = ch["message"].get("content") or ""
    lps = [{"token": x["token"], "logprob": x["logprob"], "top": {y["token"]: y["logprob"] for y in x.get("top_logprobs", [])}}
           for x in ((ch.get("logprobs") or {}).get("content") or [])]
    return {"text": t, "sha": hashlib.sha256(t.encode()).hexdigest(), "prompt_tokens": (r.get("usage") or {}).get("prompt_tokens"),
            "completion_tokens": (r.get("usage") or {}).get("completion_tokens"), "logprobs": lps, "wall_s": round(time.time() - t0, 2)}


class Server:
    def __init__(self, arm):
        self.d = OUT / arm; self.d.mkdir(parents=True, exist_ok=True); (self.d / "home").mkdir(exist_ok=True)
        self.dump = self.d / "qsa.bin"
        if self.dump.exists(): self.dump.unlink()
        spec = ["--spec", "8", "--drafter", "dflash2"] if a.spec == "dflash" else ["--spec", "0"]
        cache = ["--prompt-cache", "0"] if arm.startswith("cold") else ["--prompt-cache", "2", "--conversation-cache-mib", "8192"]
        cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(a.ctx),
               "--max-running", "2", "--kv", "nvfp4", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--eos-ids", EOS,
               "--prefill", str(a.prefill)] + spec + cache
        (self.d / "cmd.txt").write_text(" ".join(shlex.quote(x) for x in cmd) + "\n")
        e = dict(os.environ, HOME=str(self.d / "home"))
        if arm.endswith("B"): e["BASALT_QSA_DUMP"] = str(self.dump)
        self.f = open(self.d / "server.out", "w")
        self.p = subprocess.Popen(cmd, stdout=self.f, stderr=subprocess.STDOUT, env=e, start_new_session=True)
        self.up = False; t0 = time.monotonic()
        while time.monotonic() - t0 < 1800:
            if self.p.poll() is not None: return
            try:
                if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": self.up = True; return
            except Exception: pass
            time.sleep(0.5)

    def stop(self):
        for s, w in ((signal.SIGINT, 120), (signal.SIGTERM, 60), (signal.SIGKILL, 60)):
            try: os.killpg(self.p.pid, s)
            except ProcessLookupError: break
            try: self.p.wait(timeout=w); break
            except subprocess.TimeoutExpired: continue
        if not self.f.closed: self.f.close()

    def log(self):
        return (self.d / "server.out").read_text(errors="replace") + "".join(p.read_text(errors="replace") for p in sorted((self.d / "home").glob(".cache/basalt/*/engine.log")))


def read_dump(path):
    """[(layer, p0, T, cap, {position: sha of that row's selected cells})] in file order"""
    out = []
    if not path.exists(): return out
    b = path.read_bytes(); i = 0
    while i + 32 <= len(b):
        layer, p0, T, cap = struct.unpack_from("<4q", b, i); i += 32
        n = T * cap * 4
        rows = {}
        for t in range(T):
            rows[p0 + t] = hashlib.sha1(b[i + t * cap * 4: i + (t + 1) * cap * 4]).hexdigest()[:16]
        i += n
        out.append((layer, p0, T, cap, rows))
    return out


def run_arm(arm, plan, files, replies0):
    steps = {"coldB": ["B0"], "warmB": ["A0", "B0"], "splitB": ["B0"], "coldA": ["A0", "A1"], "warmA": ["A0", "A1"], "splitA": ["A1"]}[arm]
    rec = {"arm": arm, "steps": {}}
    s = Server(arm)
    try:
        if not s.up: rec["error"] = "server did not come up"; return rec
        replies = dict(replies0)
        for name in steps:
            st = next(x for x in plan.steps if x.name == name)
            msgs = pw.messages_for(plan, files, st, replies)
            mark = len(s.log())
            r = chat(msgs, st.max_tokens); time.sleep(1.0)
            new = s.log()[mark:]
            m = DONE.findall(new)
            if m: r["engine"] = {"prompt": int(m[-1][0]), "reused": int(m[-1][1]), "read": int(m[-1][2])}
            r["dump_records_after"] = len(read_dump(s.dump))
            rec["steps"][name] = r
            if not r.get("error"): replies[name] = r["text"]
    finally:
        s.stop()
    lg = s.log(); rec["crash"] = bool(CRASH.search(lg))
    d = read_dump(s.dump)
    rec["chunks"] = [(l, p0, T) for (l, p0, T, cap, _) in d]
    rec["_dump"] = d
    return rec


def lp_compare(x, y):
    """over the common prefix of agreeing tokens: max |delta logprob| of the chosen token and of shared top-20 entries"""
    a_, b_ = x.get("logprobs") or [], y.get("logprobs") or []
    n = 0; mchosen = 0.0; mtop = 0.0; first_tok_diff = None
    for i, (p, q) in enumerate(zip(a_, b_)):
        if p["token"] != q["token"]: first_tok_diff = i; break
        n += 1; mchosen = max(mchosen, abs(p["logprob"] - q["logprob"]))
        for k in set(p["top"]) & set(q["top"]): mtop = max(mtop, abs(p["top"][k] - q["top"][k]))
    return {"agreeing_tokens": n, "first_token_diff_index": first_tok_diff, "max_abs_dlogprob_chosen": round(mchosen, 6), "max_abs_dlogprob_top20": round(mtop, 6),
            "bitwise_equal_logprobs_over_agreeing": mchosen == 0.0 and mtop == 0.0, "same_reply": x.get("sha") == y.get("sha")}


def sel_compare(d1, d2, lo, hi):
    """QSA selections at absolute positions [lo, hi) present in both dumps (last record per (layer, position)), per layer"""
    def table(d):
        t = {}
        for (l, p0, T, cap, rows) in d:
            for pos, h in rows.items():
                if lo <= pos < hi: t[(l, pos)] = h
        return t
    t1, t2 = table(d1), table(d2)
    common = set(t1) & set(t2)
    diff = sorted(k for k in common if t1[k] != t2[k])
    return {"positions": [lo, hi], "compared_rows": len(common), "differing_rows": len(diff), "first_differing": diff[:5]}


def main():
    files = pw.read_tree(a.tree)
    plan = pw.build_plan(files, a.seed, a.scale, long_tokens=a.long_tokens)
    res = {"engine": a.engine, "engine_sha256": hashlib.sha256(open(a.engine + "/bin/basalt", "rb").read()).hexdigest(), "pack": a.pack,
           "seed": a.seed, "scale": a.scale, "tree_hash": plan.tree_hash, "spec": a.spec, "prefill": a.prefill, "arms": {}}
    arms = a.arms.split(",")
    recs = {}
    for arm in arms:
        # split arms need A0's reply as history for A1 (it is identical in cold and warm, CR-14/CR-15 bench); take the cold arm's
        replies0 = {"A0": recs["coldA"]["steps"]["A0"]["text"]} if arm == "splitA" and "coldA" in recs else {}
        recs[arm] = run_arm(arm, plan, files, replies0)
        print(f"ARM {arm} up={not recs[arm].get('error')} steps={ {k: (v.get('engine'), v.get('sha', '')[:12]) for k, v in recs[arm]['steps'].items()} }", flush=True)
    cmp = {}
    def pair(x, y, step):
        if step in recs.get(x, {}).get("steps", {}) and step in recs.get(y, {}).get("steps", {}):
            cmp[f"{step}:{x}|{y}"] = lp_compare(recs[x]["steps"][step], recs[y]["steps"][step])
    pair("coldA", "warmA", "A0"); pair("coldA", "warmA", "A1"); pair("warmA", "splitA", "A1"); pair("coldA", "splitA", "A1")
    pair("coldB", "warmB", "B0"); pair("warmB", "splitB", "B0"); pair("coldB", "splitB", "B0")
    # QSA rows of B0's and A1's own read positions (the tokens after the reused prefix in warm)
    sel = {}
    def selpair(x, y, lo, hi, tag):
        if x in recs and y in recs: sel[f"{tag}:{x}|{y}"] = sel_compare(recs[x]["_dump"], recs[y]["_dump"], lo, hi)
    try:
        wb = recs["warmB"]["steps"]["B0"]["engine"]
        # B0 is each B arm's last read, so the last record per (layer, position) is B0's own
        for x, y in (("coldB", "warmB"), ("warmB", "splitB"), ("coldB", "splitB")):
            selpair(x, y, wb["reused"], wb["prompt"], "B0_read_rows")
            selpair(x, y, 0, wb["reused"], "B0_prefix_rows")
    except Exception as e:
        sel["error"] = repr(e)
    res["compare_logprobs"] = cmp; res["compare_qsa"] = sel
    for arm, r in recs.items():
        r = dict(r); r.pop("_dump", None)
        # chunk partitions: collapse to the (p0, T) of QSA layer 0 per record
        l0 = sorted({l for (l, _, _) in r["chunks"]})[:1]
        r["partition_layer0"] = [(p0, T) for (l, p0, T) in r["chunks"] if l0 and l == l0[0]]
        r.pop("chunks", None)
        res["arms"][arm] = r
    ok = all(not r.get("error") and not r.get("crash") and all(not s.get("error") and s.get("engine") for s in r["steps"].values())
             and (not arm.endswith("B") or (OUT / arm / "qsa.bin").exists()) for arm, r in recs.items())
    res["verdict"] = "pass" if ok else "fail"
    (OUT / "result.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({"compare_logprobs": cmp, "compare_qsa": sel, "partitions": {k: v["partition_layer0"] for k, v in res["arms"].items()}}, indent=1)[:6000])
    print("VERDICT", res["verdict"])


if __name__ == "__main__":
    main()

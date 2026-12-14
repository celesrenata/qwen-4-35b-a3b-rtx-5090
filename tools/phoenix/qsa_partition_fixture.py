#!/usr/bin/env python3
"""PHOENIX C1: frozen QSA partition fixture. One tokenized prompt (CR-14 prefix workload step B0, seed 1, scale 1.0, the CR-15 case),
read cold (--prompt-cache 0) with a controlled prefill chunk size per arm, greedy, top-20 log probabilities for the first 48 tokens,
BASALT_QSA_DUMP on (each chunk's QSA selections: layer, first position, rows, cells).

  freeze: qsa_partition_fixture.py freeze --engine E --serve-py P --pack K --tree T --out FIXTURE.json
          (CPU only: renders B0's messages from the public Basalt tree and records their sha256; the token count is the first arm's)
  run:    qsa_partition_fixture.py run --fixture FIXTURE.json --engine E --serve-py P --pack K --out DIR --chunks 16384,8192,8193,4096,4097,2048,2050,9753
          (one fresh server per chunk size; every arm must report the fixture's token count, else the arm fails)

Comparison (result.json): every arm against the reference arm (the first chunk size, one chunk for this 9,778-token prompt):
reply equality, bitwise equality of top-20 logprobs over agreeing tokens, max |dlogprob|, and QSA selection rows equal / differing,
with the first differing (layer, position) and that position's offset from the nearest chunk boundary and its residue mod 4
(the indexer's pooling block). Hypothesis H-align: arms whose boundaries are all multiples of 4 equal the reference bitwise;
arms with a boundary inside a 4-cell block do not. The fixture is frozen before any correction; nothing here grades a fix."""
import argparse, hashlib, json, os, pathlib, re, shlex, signal, struct, subprocess, sys, time, urllib.error, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
EOS = "248046,248044"
DONE = re.compile(r"prompt (\d+) tokens = (\d+) reused \+ (\d+)(?: of (\d+))? read")
CRASH = re.compile(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access|CUDA error|terminate called")


def post(port, path, body, timeout=3600):
    r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))


class Server:
    def __init__(self, a, d, chunk, cache=False, dump=True, spec="native"):
        self.port = a.port; self.d = pathlib.Path(d); self.d.mkdir(parents=True, exist_ok=True); (self.d / "home").mkdir(exist_ok=True)
        self.dump = self.d / "qsa.bin"
        if self.dump.exists(): self.dump.unlink()
        cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", "149504",
               "--max-running", "1", "--kv", a.kv, "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--eos-ids", EOS, "--prefill", str(chunk),
               "--prompt-cache", "2" if cache else "0"] + (["--spec", "8", "--drafter", "dflash2"] if spec == "dflash" else ["--spec", "0"]) + (a.extra.split() if a.extra else [])
        (self.d / "cmd.txt").write_text(" ".join(shlex.quote(x) for x in cmd) + "\n")
        e = dict(os.environ, HOME=str(self.d / "home"))
        if dump and not a.no_dump: e["BASALT_QSA_DUMP"] = str(self.dump)
        if a.digest: e["BASALT_QSA_SCORE_DIGEST"] = str(self.d / "digest.txt")
        self.f = open(self.d / "server.out", "w")
        self.p = subprocess.Popen(cmd, stdout=self.f, stderr=subprocess.STDOUT, env=e, start_new_session=True)
        self.up = False; t0 = time.monotonic()
        while time.monotonic() - t0 < 900:
            if self.p.poll() is not None: return
            try:
                if json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": self.up = True; return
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


def chat(port, msgs, n=48):
    r = post(port, "/v1/chat/completions", {"messages": msgs, "temperature": 0, "max_tokens": n, "reasoning_effort": "none", "logprobs": True, "top_logprobs": 20})
    ch = r["choices"][0]; t = ch["message"].get("content") or ""
    lps = [{"token": x["token"], "logprob": x["logprob"], "top": {y["token"]: y["logprob"] for y in x.get("top_logprobs", [])}} for x in ((ch.get("logprobs") or {}).get("content") or [])]
    return {"text": t, "sha": hashlib.sha256(t.encode()).hexdigest(), "prompt_tokens": (r.get("usage") or {}).get("prompt_tokens"), "logprobs": lps}


def read_dump(path):
    out = []
    if not path.exists(): return out
    b = path.read_bytes(); i = 0
    while i + 32 <= len(b):
        layer, p0, T, cap = struct.unpack_from("<4q", b, i); i += 32
        rows = {p0 + t: hashlib.sha1(b[i + t * cap * 4: i + (t + 1) * cap * 4]).hexdigest()[:16] for t in range(T)}
        i += T * cap * 4
        out.append((layer, p0, T, cap, rows))
    return out


def lp_compare(x, y):
    a_, b_ = x["logprobs"], y["logprobs"]; n = 0; mc = 0.0; mt = 0.0; ftd = None
    for i, (p, q) in enumerate(zip(a_, b_)):
        if p["token"] != q["token"]: ftd = i; break
        n += 1; mc = max(mc, abs(p["logprob"] - q["logprob"]))
        for k in set(p["top"]) & set(q["top"]): mt = max(mt, abs(p["top"][k] - q["top"][k]))
    return {"same_reply": x["sha"] == y["sha"], "agreeing_tokens": n, "first_token_diff": ftd, "max_dlp_chosen": round(mc, 6), "max_dlp_top20": round(mt, 6),
            "bitwise_logprobs": mc == 0.0 and mt == 0.0}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["freeze", "run"])
    ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--tree"); ap.add_argument("--fixture"); ap.add_argument("--port", type=int, default=18541)
    ap.add_argument("--kv", default="nvfp4"); ap.add_argument("--chunks", default="16384,8192,8193,4096,4097,2048,2050,9753")
    ap.add_argument("--spec", choices=["native", "dflash"], default="native")
    ap.add_argument("--extra", default="", help="extra server flags for every arm")
    ap.add_argument("--no-dump", action="store_true", help="no BASALT_QSA_DUMP (its files are large)")
    ap.add_argument("--digest", action="store_true", help="set BASALT_QSA_SCORE_DIGEST per arm (engine basalt-phx-qsadbg)")
    a = ap.parse_args()
    if a.cmd == "freeze":
        import prefix_workload as pw
        files = pw.read_tree(a.tree); plan = pw.build_plan(files, 1, 1.0, long_tokens=135000)
        st = next(x for x in plan.steps if x.name == "B0"); msgs = pw.messages_for(plan, files, st, {})
        fx = {"step": "B0", "seed": 1, "scale": 1.0, "long_tokens": 135000, "tree_hash": plan.tree_hash, "messages": msgs, "prompt_tokens": None,
              "messages_sha256": hashlib.sha256(json.dumps(msgs, sort_keys=True).encode()).hexdigest()}
        pathlib.Path(a.out).write_text(json.dumps(fx, indent=1)); print("FROZEN", a.out, fx["prompt_tokens"], fx["messages_sha256"]); return
    fx = json.load(open(a.fixture)); O = pathlib.Path(a.out); O.mkdir(parents=True, exist_ok=True)
    chunks = [int(c) for c in a.chunks.split(",")]
    res = {"fixture": a.fixture, "fixture_messages_sha256": fx["messages_sha256"], "prompt_tokens": fx["prompt_tokens"], "engine": a.engine,
           "engine_sha256": hashlib.sha256(open(a.engine + "/bin/basalt", "rb").read()).hexdigest(), "kv": a.kv, "spec": a.spec, "arms": {}}
    dumps = {}; ok = True
    for c in chunks:
        s = Server(a, O / f"chunk-{c}", c, spec=a.spec)
        arm = {"chunk": c}
        try:
            if not s.up: arm["error"] = "server did not come up"; ok = False; continue
            r = chat(a.port, fx["messages"]); time.sleep(1.0)
            m = DONE.findall(s.log()); arm.update(r); arm["engine_line"] = m[-1] if m else None
            if fx["prompt_tokens"] is None: fx["prompt_tokens"] = r["prompt_tokens"]; res["prompt_tokens"] = r["prompt_tokens"]
            if r["prompt_tokens"] != fx["prompt_tokens"]: arm["error"] = f"prompt tokens {r['prompt_tokens']} != fixture {fx['prompt_tokens']}"; ok = False
        finally:
            s.stop()
        arm["crash"] = bool(CRASH.search(s.log())); ok = ok and not arm["crash"]
        d = read_dump(s.dump); dumps[c] = d
        l0 = min((l for (l, *_ ) in d), default=None)
        arm["partition_layer0"] = [(p0, T) for (l, p0, T, cap, _) in d if l == l0]
        arm.pop("logprobs_full", None); res["arms"][str(c)] = arm
        print(f"ARM chunk={c} up={s.up} sha={arm.get('sha','')[:12]} partition={arm['partition_layer0'][:6]}", flush=True)
    ref = str(chunks[0]); cmp = {}
    def table(d):
        t = {}
        for (l, p0, T, cap, rows) in d:
            for pos, h in rows.items(): t[(l, pos)] = h
        return t
    tr = table(dumps.get(chunks[0], []))
    for c in chunks[1:]:
        if "error" in res["arms"][str(c)] or "error" in res["arms"][ref]: continue
        x = lp_compare(res["arms"][ref], res["arms"][str(c)])
        tc = table(dumps.get(c, [])); common = sorted(set(tr) & set(tc)); diff = [k for k in common if tr[k] != tc[k]]
        bounds = [p0 for (p0, T) in res["arms"][str(c)]["partition_layer0"] if p0 > 0]
        first = min(diff, key=lambda k: (k[1], k[0])) if diff else None
        near = min((first[1] - b for b in bounds if b <= first[1]), default=None) if first else None
        x.update({"qsa_rows_compared": len(common), "qsa_rows_differing": len(diff), "first_differing": first,
                  "first_diff_offset_from_boundary": near, "boundaries": bounds, "boundaries_mod4": [b % 4 for b in bounds],
                  "all_boundaries_aligned4": all(b % 4 == 0 for b in bounds)})
        cmp[str(c)] = x
        print(f"CMP {c} vs {ref}: {json.dumps(x)}", flush=True)
    res["compare_vs_ref"] = cmp
    al = [v for v in cmp.values() if v["all_boundaries_aligned4"]]; un = [v for v in cmp.values() if not v["all_boundaries_aligned4"]]
    res["H_align"] = {"aligned_arms": len(al), "aligned_all_bitwise": all(v["bitwise_logprobs"] and v["qsa_rows_differing"] == 0 for v in al),
                      "unaligned_arms": len(un), "unaligned_all_differ": all(not v["bitwise_logprobs"] or v["qsa_rows_differing"] > 0 for v in un)}
    res["verdict"] = "pass" if ok else "fail"
    (O / "result.json").write_text(json.dumps(res, indent=1)); print("H_align", json.dumps(res["H_align"])); print("VERDICT", res["verdict"])


if __name__ == "__main__":
    main()

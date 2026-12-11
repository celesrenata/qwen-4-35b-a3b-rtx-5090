#!/usr/bin/env python3
"""LV-05 long-context probe built from the FP32 vs FP8 indexer failure mode of the L6 corpus: exact recall of a value among near-duplicate
decoys (a project named like `onyx` next to `onix`, `onyxx`, `oynx`, each with a similar-looking code and the same phrasing; the L6 needle
and tool-call tasks lost needle-32-001 VQ69089 -> TQ68196 and prod -> dev that way).  The AS-01 passkey probe (one unique passkey, 10/10 on every
engine) cannot tell the two indexers apart; this one is built to.
Every prompt holds THREE target projects, each with DECOYS near-name decoys with similar codes, scattered through a filler haystack sized to the
context target with the engine's own token count.  The reply is graded per slot by exact string: the slot passes only if the reply line for
that project carries exactly the project's code.  A wrong code that equals a decoy's is recorded as a decoy confusion.
Arms run on identical prompts (same seeds), one server per arm, the same engine binary:   --arm fp32=   --arm fp8=--indexer-fp8
  run:      lv05_ctxprobe.py run --engine E --serve-py P --pack K --out DIR --ctx 32768 --seeds 24 --arm fp32= --arm fp8=--indexer-fp8
  analyze:  lv05_ctxprobe.py analyze DIR [--out FILE]      paired per-slot table, exact McNemar, Wilson intervals, banner evidence
  selftest: lv05_ctxprobe.py selftest                      the grader must accept the exact reply and reject every wrong reply
Evidence in the result: the server's own banner line of each arm (`indexer-fp8` present or absent; FP8 shrinks the KV line), never file names."""
import argparse, json, math, os, pathlib, random, re, shlex, signal, subprocess, sys, time, urllib.request

NAMES = ["onyx", "juniper", "pumice", "cobalt", "harbor", "indigo", "marble", "willow", "falcon", "quartz", "ember", "glacier", "velvet", "spruce",
         "birch", "raven", "lagoon", "iris", "xenon", "delta", "zephyr", "sable", "topaz", "garnet", "tundra", "cypress", "nimbus", "obsidian"]
LETTERS = "abcdefghijklmnopqrstuvwxyz"
FORMS = [
    lambda n, c: f"Project {n} access code: {c}",
    lambda n, c: f'{n.upper()}_ACCESS_CODE = "{c}"',
    lambda n, c: f"project.{n}.access_code = {c}",
    lambda n, c: f"NOTE: the access code for project {n} is {c}.",
    lambda n, c: f"- name: {n}\n  access_code: {c}",
]


def near_names(rng, n, k):
    """k distinct names one edit away from n (substitution, swap, doubled letter, dropped letter), never n itself"""
    out = []
    tries = 0
    while len(out) < k and tries < 200:
        tries += 1
        i = rng.randrange(len(n))
        op = rng.choice(["sub", "swap", "dup", "drop"])
        if op == "sub":
            m = n[:i] + rng.choice(LETTERS) + n[i + 1:]
        elif op == "swap" and len(n) > 1:
            i = min(i, len(n) - 2); m = n[:i] + n[i + 1] + n[i] + n[i + 2:]
        elif op == "dup":
            m = n[:i] + n[i] + n[i:]
        elif len(n) > 3:
            m = n[:i] + n[i + 1:]
        else:
            continue
        if m != n and m not in out:
            out.append(m)
    return out


def code(rng):
    return rng.choice(LETTERS).upper() + rng.choice(LETTERS).upper() + str(rng.randrange(10000, 99999))


def near_code(rng, c):
    """a code that looks like c: same letters or one letter changed, and two digits changed, never c"""
    while True:
        l, d = list(c[:2]), list(c[2:])
        if rng.random() < 0.5:
            l[rng.randrange(2)] = rng.choice(LETTERS).upper()
        for _ in range(2):
            d[rng.randrange(5)] = str(rng.randrange(10))
        m = "".join(l) + "".join(d)
        if m != c:
            return m


WORDS = ("cache index shard replica queue buffer kernel stream token block page table lease epoch commit rollback vector scalar manifest pipeline "
         "scheduler resolver gateway balancer session payload header trailer checksum snapshot journal segment cursor offset window quota").split()


def filler_line(rng, i, tag):
    a, b, c = (rng.choice(WORDS) for _ in range(3))
    k = rng.randrange(4)
    if k == 0:
        return f"[{tag}] def {a}_{b}_{i}(x, y): return {c}_{b}(x) + {rng.randrange(1000)}  # {a} {b} path {rng.randrange(10 ** 6)}"
    if k == 1:
        return f"[{tag}] The {a} {b} for unit {rng.randrange(10 ** 4)} reported {rng.randrange(10 ** 5)} {c} events at step {i}."
    if k == 2:
        return f"[{tag}] {a.upper()}_{b.upper()}_LIMIT_{i} = {rng.randrange(10 ** 6)}  # {c}"
    return f"[{tag}] log {i}: {a}/{b}/{c} took {rng.randrange(10 ** 4)} ms (retry {rng.randrange(5)})."


def build(n_lines, seed, ctx, decoys):
    """prompt text and the slot records; deterministic in (n_lines, seed, ctx, decoys)"""
    rng = random.Random(f"lv05-{ctx}-{seed}")
    tag = f"h{ctx // 1024}k{seed:03d}"
    lines = [filler_line(rng, i, tag) for i in range(n_lines)]
    names = rng.sample(NAMES, 3)
    slots = []
    inserts = []   # (position fraction, text)
    for n in names:
        c = code(rng)
        form = rng.randrange(len(FORMS))
        pos = rng.uniform(0.03, 0.97)
        inserts.append((pos, FORMS[form](n, c)))
        dec = []
        for j, dn in enumerate([x for x in near_names(rng, n, decoys + 3) if x not in names][:decoys]):
            dc = near_code(rng, c)
            dform = form if j == 0 else rng.randrange(len(FORMS))   # the nearest decoy is phrased like the target
            dpos = min(0.995, max(0.005, pos + rng.choice([-1, 1]) * rng.uniform(0.0005, 0.25)))
            inserts.append((dpos, FORMS[dform](dn, dc)))
            dec.append({"name": dn, "code": dc})
        slots.append({"name": n, "code": c, "decoys": dec, "pos": round(pos, 4)})
    for pos, text in sorted(inserts, key=lambda x: -x[0]):
        lines.insert(int(len(lines) * pos), text)
    q = ("\nAbove are notes and log lines. Report the access code of each of these projects, exactly as written for that project: "
         + ", ".join(names) + ". Projects with similar names have different codes, so match the project name exactly. "
         "Answer with one line per project in the form `name: CODE` and nothing else.")
    return "\n".join(lines) + q, slots


def grade(reply, slots):
    """per slot: ok only if the line for that project name holds exactly the project's code; kind says what a miss was"""
    out = []
    for s in slots:
        got = None
        for m in re.finditer(r"(?im)^\W*" + re.escape(s["name"]) + r"\W*[:=\-]+\s*`?\"?([A-Za-z0-9_\-]+)", reply or ""):
            got = m.group(1)
            break
        if got == s["code"]:
            kind = "ok"
        elif got is None:
            kind = "missing"
        elif any(got == d["code"] for d in s["decoys"]) or any(got == t["code"] for t in slots if t is not s):
            kind = "decoy"
        else:
            kind = "other"
        out.append({"name": s["name"], "want": s["code"], "got": got, "ok": kind == "ok", "kind": kind})
    return out


def selftest():
    rng = random.Random(1)
    text, slots = build(200, 1, 1024, 3)
    assert all(s["code"] in text and all(d["code"] in text for d in s["decoys"]) for s in slots), "inserted facts not in the prompt"
    good = "\n".join(f"{s['name']}: {s['code']}" for s in slots)
    assert all(g["ok"] for g in grade(good, slots)), "exact reply rejected"
    bad_decoy = "\n".join(f"{s['name']}: {s['decoys'][0]['code']}" for s in slots)
    assert not any(g["ok"] for g in grade(bad_decoy, slots)) and all(g["kind"] == "decoy" for g in grade(bad_decoy, slots)), "decoy reply accepted"
    one_off = "\n".join(f"{s['name']}: {s['code'][:-1]}{(int(s['code'][-1]) + 1) % 10}" for s in slots)
    assert not any(g["ok"] for g in grade(one_off, slots)), "one-digit-off reply accepted"
    assert not any(g["ok"] for g in grade("", slots)) and not any(g["ok"] for g in grade("I cannot find them", slots)), "empty reply accepted"
    hedge = "\n".join(f"{s['name']}: {s['code']}" for s in slots[:2]) + f"\n{slots[2]['name']}: {slots[2]['decoys'][0]['code']}"
    assert [g["ok"] for g in grade(hedge, slots)] == [True, True, False], "slot independence broken"
    names = [s["name"] for s in slots]
    for s in slots:
        for d in s["decoys"]:
            assert d["name"] not in names and d["name"] != s["name"] and d["code"] != s["code"]
    assert build(200, 1, 1024, 3) == (text, slots), "not deterministic"
    print("selftest ok: exact accepted; decoy, one-digit-off, empty, missing rejected; slots graded independently; prompt deterministic")


def wilson(k, n, z=1.96):
    if n == 0:
        return [0.0, 1.0]
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - h) / d, 4), round((c + h) / d, 4)]


def mcnemar(b, c):
    """exact two-sided p for discordant counts b (arm A only ok) and c (arm B only ok)"""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def run(a):
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    url = f"http://127.0.0.1:{a.port}"

    def post(path, body, timeout=3600):
        return json.load(urllib.request.urlopen(urllib.request.Request(url + path, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=timeout))

    def count(text):
        return post("/v1/messages/count_tokens", {"model": "x", "max_tokens": 1, "messages": [{"role": "user", "content": text}]})["input_tokens"]

    target = a.target or int(a.ctx * 0.985) - 400
    summary = {"ctx": a.ctx, "target_prompt_tokens": target, "decoys": a.decoys, "seeds": a.seeds, "seed_start": a.seed_start, "reasoning": a.reasoning, "arms": {}}
    prompts = None
    for arm in a.arm:
        name, _, extra = arm.partition("=")
        d = out / name; d.mkdir(exist_ok=True); (d / "home").mkdir(exist_ok=True)
        cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", str(a.ctx),
               "--max-running", "1", "--spec", "0", "--kv", "nvfp4", "--greedy", "--gpu", "0"] + shlex.split(extra)
        f = open(d / "server.out", "w")
        p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(d / "home")), start_new_session=True)
        rec = {"cmd": cmd, "env": {k: v for k, v in os.environ.items() if k.startswith("BASALT_")}, "items": []}
        try:
            t0 = time.monotonic()
            while True:
                if p.poll() is not None:
                    raise SystemExit("server exited")
                try:
                    if json.load(urllib.request.urlopen(url + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded":
                        break
                except Exception:
                    pass
                if time.monotonic() - t0 > 900:
                    raise SystemExit("not loaded")
                time.sleep(0.5)
            if prompts is None:   # sized once, by the first arm's engine count; later arms reuse the same text (tokenizer is the same)
                n = max(200, int(target / 30))
                for _ in range(10):
                    text, _s = build(n, 0, a.ctx, a.decoys)
                    c = count(text)
                    if abs(c - target) < max(150, target // 200):
                        break
                    n = max(50, int(n * target / c))
                prompts = []
                for sd in range(a.seed_start, a.seed_start + a.seeds):   # each seed's own count: prompts differ in length by a percent or two
                    ns = n
                    for _ in range(6):
                        text, slots = build(ns, sd, a.ctx, a.decoys)
                        c = count(text)
                        if c + a.max_tokens + 64 <= a.ctx and abs(c - target) < max(300, target // 100):
                            break
                        ns = max(50, int(ns * (target - 100) / c))
                    if c + a.max_tokens + 64 > a.ctx:
                        raise SystemExit(f"seed {sd}: prompt {c} tokens does not fit {a.ctx} with {a.max_tokens} output tokens")
                    prompts.append((sd, text, slots))
                summary["haystack_lines"] = n
            for s, text, slots in prompts:
                t1 = time.time()
                body = {"messages": [{"role": "user", "content": text}], "temperature": 0, "max_tokens": a.max_tokens, "stream": False}
                if a.reasoning:
                    body["reasoning_effort"] = a.reasoning
                else:
                    body["reasoning_effort"] = "none"
                r = post("/v1/chat/completions", body)
                reply = r["choices"][0]["message"].get("content") or ""
                g = grade(reply, slots)
                rec["items"].append({"seed": s, "prompt_tokens": r.get("usage", {}).get("prompt_tokens"), "reply": reply[:300], "slots": g, "s": round(time.time() - t1, 1)})
                (d / "result.json").write_text(json.dumps(rec, indent=1))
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
        rec["banner"] = [l.rstrip() for l in open(d / "server.out", errors="replace") if l.startswith("[server]") and (" ctx=" in l or " kv " in l or "kv  " in l)][:6]
        (d / "result.json").write_text(json.dumps(rec, indent=1))
        summary["arms"][name] = {"ok": sum(g["ok"] for it in rec["items"] for g in it["slots"]), "slots": sum(len(it["slots"]) for it in rec["items"])}
        print(json.dumps({name: summary["arms"][name]}), flush=True)
    (out / "run.json").write_text(json.dumps(summary, indent=1))


def analyze(a):
    res = {"contexts": {}, "evidence": {}}
    pool = {}
    by_ctx = {}   # context name -> {arm -> merged result}; several run directories of the same contexts pool their (disjoint) seeds
    for root in (pathlib.Path(x) for x in a.dir):
        for cdir in sorted(p for p in root.iterdir() if p.is_dir()):
            for ad in sorted(p for p in cdir.iterdir() if p.is_dir() and (p / "result.json").exists()):
                r = json.load(open(ad / "result.json"))
                m = by_ctx.setdefault(cdir.name, {}).get(ad.name)
                if m is None:
                    by_ctx[cdir.name][ad.name] = r
                else:
                    seen = {it["seed"] for it in m["items"]}
                    m["items"] += [it for it in r["items"] if it["seed"] not in seen]
    for cname in sorted(by_ctx):
        arms = by_ctx[cname]
        cdir = pathlib.Path(cname)
        if len(arms) < 2:
            continue
        a32, a8 = arms.get("fp32"), arms.get("fp8")
        if not (a32 and a8):
            continue
        ev = {}
        for nm, r in arms.items():
            banner = " ".join(r.get("banner", []))
            ev[nm] = {"banner_has_indexer_fp8": "indexer-fp8" in banner, "banner": r.get("banner", [])[:3], "cmd_has_flag": "--indexer-fp8" in r["cmd"]}
        res["evidence"][cdir.name] = ev
        seeds = sorted({it["seed"] for it in a32["items"]} & {it["seed"] for it in a8["items"]})
        m32 = {it["seed"]: it for it in a32["items"]}; m8 = {it["seed"]: it for it in a8["items"]}
        both = f32only = f8only = neither = 0
        kinds32, kinds8 = {}, {}
        prompts_all = {"fp32": 0, "fp8": 0}
        p32only = p8only = 0
        paired = []
        for s in seeds:
            for k in range(3):
                x, y = m32[s]["slots"][k], m8[s]["slots"][k]
                paired.append({"seed": s, "slot": k, "fp32": x["kind"], "fp8": y["kind"]})
                if x["ok"] and y["ok"]: both += 1
                elif x["ok"]: f32only += 1
                elif y["ok"]: f8only += 1
                else: neither += 1
                kinds32[x["kind"]] = kinds32.get(x["kind"], 0) + 1; kinds8[y["kind"]] = kinds8.get(y["kind"], 0) + 1
            o32, o8 = all(g["ok"] for g in m32[s]["slots"]), all(g["ok"] for g in m8[s]["slots"])
            prompts_all["fp32"] += o32; prompts_all["fp8"] += o8
            p32only += o32 and not o8; p8only += o8 and not o32
        n = len(seeds) * 3
        k32, k8 = both + f32only, both + f8only
        res["contexts"][cdir.name] = {
            "prompts": len(seeds), "slots": n, "prompt_tokens": sorted({m32[s]["prompt_tokens"] for s in seeds})[:1] + sorted({m32[s]["prompt_tokens"] for s in seeds})[-1:],
            "fp32_ok": k32, "fp8_ok": k8, "fp32_ci95": wilson(k32, n), "fp8_ci95": wilson(k8, n),
            "both_ok": both, "fp32_only_ok": f32only, "fp8_only_ok": f8only, "neither_ok": neither, "mcnemar_exact_p": round(mcnemar(f32only, f8only), 4),
            "all_three_ok_prompts": prompts_all,
            "prompt_level": {"fp32_only_all_ok": p32only, "fp8_only_all_ok": p8only, "mcnemar_exact_p": round(mcnemar(p32only, p8only), 4)}, "miss_kinds_fp32": kinds32, "miss_kinds_fp8": kinds8, "paired_head": paired[:6]}
        for key, v in (("fp32", k32), ("fp8", k8)):
            pool.setdefault(key, [0, 0]); pool[key][0] += v; pool[key][1] += n
        pool.setdefault("disc", [0, 0]); pool["disc"][0] += f32only; pool["disc"][1] += f8only
        pool.setdefault("pdisc", [0, 0]); pool["pdisc"][0] += p32only; pool["pdisc"][1] += p8only
        pool.setdefault("prompts", 0); pool["prompts"] += len(seeds)
    if pool:
        res["pooled"] = {"fp32_ok": pool["fp32"][0], "fp8_ok": pool["fp8"][0], "slots": pool["fp32"][1], "fp32_only_ok": pool["disc"][0], "fp8_only_ok": pool["disc"][1],
                         "mcnemar_exact_p": round(mcnemar(*pool["disc"]), 4),
                         "prompts": pool["prompts"], "prompt_fp32_only_all_ok": pool["pdisc"][0], "prompt_fp8_only_all_ok": pool["pdisc"][1], "prompt_mcnemar_exact_p": round(mcnemar(*pool["pdisc"]), 4)}
    # the harness is only a measurement when both arms' banners show what they claim
    res["harness_ok"] = bool(res["contexts"]) and all(ev["fp8"]["banner_has_indexer_fp8"] and not ev["fp32"]["banner_has_indexer_fp8"] and ev["fp8"]["cmd_has_flag"] and not ev["fp32"]["cmd_has_flag"]
                                                      for ev in res["evidence"].values()) and all(c["slots"] > 0 for c in res["contexts"].values())
    txt = json.dumps(res, indent=1)
    if a.out:
        pathlib.Path(a.out).write_text(txt)
    print(txt)
    return 0 if res["harness_ok"] else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="c", required=True)
    r = sub.add_parser("run")
    r.add_argument("--engine", required=True); r.add_argument("--serve-py", required=True); r.add_argument("--pack", required=True); r.add_argument("--out", required=True)
    r.add_argument("--ctx", type=int, required=True); r.add_argument("--target", type=int, default=0); r.add_argument("--seeds", type=int, default=24)
    r.add_argument("--decoys", type=int, default=4); r.add_argument("--arm", action="append", required=True); r.add_argument("--port", type=int, default=18513)
    r.add_argument("--seed-start", type=int, default=0); r.add_argument("--max-tokens", type=int, default=96); r.add_argument("--reasoning", default="")
    sub.add_parser("selftest")
    z = sub.add_parser("analyze"); z.add_argument("dir", nargs="+"); z.add_argument("--out")
    a = ap.parse_args()
    if a.c == "selftest":
        selftest()
    elif a.c == "run":
        run(a)
    else:
        sys.exit(analyze(a))

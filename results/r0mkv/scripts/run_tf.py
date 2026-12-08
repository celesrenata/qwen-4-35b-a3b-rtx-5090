#!/usr/bin/env python3
"""Teacher-forced scoring through the engine's stdin serve protocol (FEAT-002 sessions a1/a2). Derived from AFTERBURNER run_eval.py.
  run_tf.py --tag TAG --pack PACK --engine ENGINE_BIN_DIR --out OUTROOT --data r0mkv-prompts.json --set tf|32K|128K [--cont CONT.json] [--gen-cont]
            [--kv int8] [--max-context N] [--fv-per-cat 200 --fv-k 248320]
--gen-cont (reference run only): greedy 512-token continuation per corpus prompt, written once to CONT.json and reused by every pack.
Scoring requests: GEN 1 temperature=0 score=<first scored pos> score_top=256 <prompt+continuation ids>. tf streams score from 1.
Full-vocabulary subset (fv_*.tsv): short requests scoring 8 consecutive continuation positions at seeded offsets, score_top=--fv-k (0 = the whole row, the engine accepts 0 or 1..256).
--probe-fv only boots and checks that score_top=--fv-k is accepted on one tiny request."""
import argparse, json, pathlib, random, subprocess, sys, time
UP = "/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2"
PROF = UP + "/data/profiles/qwen4exp-40x256.prof"
ap = argparse.ArgumentParser()
ap.add_argument("--tag", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--engine", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--data", required=True); ap.add_argument("--set", required=True, help="comma list of tf, 32K, 128K")
ap.add_argument("--cont"); ap.add_argument("--gen-cont", action="store_true"); ap.add_argument("--kv", default="int8")
ap.add_argument("--max-context", default="262144"); ap.add_argument("--fv-per-cat", type=int, default=200); ap.add_argument("--fv-k", type=int, default=0)
ap.add_argument("--fv-pos", type=int, default=8); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--probe-fv", action="store_true")
ap.add_argument("--subset", default="", help="e.g. toolcall:15,codeedit:10,needle:5 (seeded, same for every pack)"); ap.add_argument("--no-fv", action="store_true")
a = ap.parse_args()
D = json.load(open(a.data)); O = pathlib.Path(a.out) / a.tag; O.mkdir(parents=True, exist_ok=True)
ppl = O / "ppl.tsv"
args = [a.engine + "/bin/basalt", "--serve", "--model", a.pack, "--kv", a.kv, "--max-context", a.max_context, "--max-running", "1", "--gpu", "0",
        "--ple-io", "ram", "--expert-profile", PROF, "--prefill", "16384", "--ppl-out", str(ppl)]
err = open(O / "engine.err", "a")
pr = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True, bufsize=1)
for l in pr.stdout:
    if l.startswith("READY"): break
else: sys.exit("no READY")
def req(line):
    pr.stdin.write(line + "\n"); pr.stdin.flush(); toks = []; done = ""
    for l in pr.stdout:
        l = l.rstrip("\n")
        if l.startswith("T "): toks.append(int(l.split()[1]))
        elif l.startswith("DONE") or l.startswith("ERR"): done = l; break
    return toks, done
def score(name, ids, first, top, prefix="tf_"):
    off = ppl.stat().st_size if ppl.exists() else 0
    t, d = req(f"GEN 1 temperature=0 score={first} score_top={top} {','.join(map(str, ids))}")
    last = -1
    for _ in range(60):   # wait until the row file stops growing
        time.sleep(0.5); sz = ppl.stat().st_size if ppl.exists() else 0
        if sz == last and sz > off: break
        last = sz
    b = ppl.read_bytes()[off:] if ppl.exists() else b""
    (O / f"{prefix}{name}.tsv").write_bytes(b)
    return d, len(b)
res = {}
try:
    if a.probe_fv:
        ids = D["tf"]["prose0"][:64]; d, n = score("probe", ids, 56, a.fv_k, "fv_")
        res["probe"] = {"done": d, "bytes": n}; print(res); raise SystemExit(0 if n and not d.startswith("ERR") else 5)
    for SET in a.set.split(","):
        if SET == "tf":
            for n, ids in D["tf"].items(): res["tf_" + n] = score(n, ids, 1, 256)
            for n, ids in ([] if a.no_fv else D["tf"].items()):       # full-vocab subset: last fv_pos of the first 2046 positions at 3 offsets
                rng = random.Random(f"{D['seed']}-{n}")
                for p in sorted(rng.sample(range(100, 2000), -(-a.fv_per_cat // (a.fv_pos * 3)))):
                    res[f"fv_{n}@{p}"] = score(f"{n}@{p}", ids[:p + a.fv_pos], p, a.fv_k, "fv_")
        else:
            items = [(k, v) for k, v in D["corpus"].items() if v["group"] == SET]
            if a.limit: items = items[:a.limit]
            if a.subset:
                want = {c.split(":")[0]: int(c.split(":")[1]) for c in a.subset.split(",")}; keep = []
                for c, n in want.items():
                    pool = sorted(k for k, v in items if v["category"] == c); random.Random(f"{D['seed']}-subset-{c}").shuffle(pool); keep += pool[:n]
                items = [(k, v) for k, v in items if k in set(keep)]
            cont = json.load(open(a.cont)) if a.cont and pathlib.Path(a.cont).exists() else {}
            if a.gen_cont:
                for k, v in items:
                    if k in cont: continue
                    t, d = req(f"GEN 512 temperature=0 {','.join(map(str, v['ids']))}"); cont[k] = t; res["gen_" + k] = d
                    json.dump(cont, open(a.cont, "w"))
            for k, v in items:
                c = cont[k]; res["tf_" + k] = score(k, v["ids"] + c, len(v["ids"]), 256)
            # full-vocabulary subset: seeded prompts per category, fv_pos consecutive positions each
            per = max(1, a.fv_per_cat // a.fv_pos)
            for cat in (() if a.no_fv else ("toolcall", "codeedit", "needle")):
                pool = [(k, v) for k, v in items if v["category"] == cat]
                rng = random.Random(f"{D['seed']}-{cat}-{SET}"); rng.shuffle(pool)
                for k, v in pool[:per]:
                    c = cont[k]; s = rng.randrange(0, max(1, len(c) - a.fv_pos)); first = len(v["ids"]) + s
                    res[f"fv_{k}"] = score(k, v["ids"] + c[:s + a.fv_pos], first, a.fv_k, "fv_")
finally:
    json.dump(res, open(O / f"results_{a.set.replace(',', '+')}.json", "w"))
    try: pr.stdin.write("QUIT\n"); pr.stdin.flush(); pr.wait(timeout=120)
    except Exception: pr.kill()
print("ok", a.tag, a.set)

#!/usr/bin/env python3
"""B5: regenerate the Inkling `full3` / seed 2000 / qualification-split prompt hashes on the CPU (read-only on the
sibling repo) with the Inkling-2-Mini tokenizer, and compare them with the hashes recorded by the 2026-12-01 run.

Usage: b5_regen.py <tokenizer.json> <out.json> [workers]
Nothing is written under the sibling repo (PYTHONDONTWRITEBYTECODE is forced). One worker process per
(test, context) cell; toolcall-32K is split into index slices.
"""
import json, os, sys, time, hashlib, argparse
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True
INK = "/Users/celes/sources/celesrenata/inkling-2-mini-rtx-5090"
IQ = INK + "/tools/inkling2-quality"
NIX_TOOLS = "/nix/store/4qqr30v3ljmydaczhf1yz324l77727qm-source/tools"  # basalt tools/tokenizer.py with `inkling2` split
REC = INK + "/results/prod-bench-20261201/qual/results.json"
N_VOCAB = 200058
SEED = 2000

def build_counter(tok_json):
    sys.path.insert(0, NIX_TOOLS)
    import tokenizer as ST
    from iq.tokens import TokenCounter
    tj = json.load(open(tok_json, encoding="utf-8"))
    model = tj["model"]
    rev = {int(i): t for t, i in model["vocab"].items()}
    added = {int(a["id"]): a for a in tj.get("added_tokens", [])}
    for i, a in added.items():
        rev[i] = a["content"]
    tokens, types = [], []
    for i in range(N_VOCAB):
        if i not in rev:
            tokens.append(f"[PAD{i}]"); types.append(5); continue
        t = rev[i]; tokens.append(t)
        if i in added:
            sp = added[i].get("special") or (t.startswith("<|") and t.endswith("|>"))
            types.append(3 if sp else 4)
        else:
            types.append(1)
    merges = [m if isinstance(m, str) else " ".join(m) for m in model["merges"]]
    tk = ST.Tokenizer(tokens, merges, types, pre="inkling2")
    if os.environ.get("B5_PARSE_SPECIAL", "1") == "1":  # the engine's /tokenize may parse control literals
        class _PS:
            def encode(self, text):
                return tk.encode(text, parse_special=True)
        return TokenCounter(_PS(), "b5 local inkling2 tokenizer (parse_special)")
    return TokenCounter(tk, "b5 local inkling2 tokenizer")

def cell(job):
    tok_json, test, ctx, n = job
    sys.path.insert(0, IQ)
    from iq import runner, profiles
    counter = build_counter(tok_json)
    from iq import splits
    opts = profiles.BUILD_OPTS["full3"].get(test)
    if test == "codeedit":  # as runner._chat_cases: qualification split narrows the code-edit task ids
        opts = dict(opts or {}, task_ids=splits.task_ids("qualification", (opts or {}).get("variant", "v2")))
    t0 = time.time()
    cases = runner.build_cases(test, ctx, SEED, n, counter, opts)
    return test, ctx, {c.case_id: c.prompt_hash for c in cases}, time.time() - t0

def main():
    tok_json, out = sys.argv[1], sys.argv[2]
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    rec = json.load(open(REC))["run"]["prompt_hashes"]
    sys.path.insert(0, IQ)
    from iq import profiles
    plan = profiles.plan_items("full3", ["toolcall", "codeedit", "needle"], [32768, 131072])
    jobs = [(tok_json, t, c, n) for t, row in plan.items() for c, n in sorted(row.items())]
    from multiprocessing import Pool
    t0 = time.time()
    with Pool(min(workers, len(jobs))) as p:
        res = p.map(cell, jobs, chunksize=1)
    got = {}
    for t, c, h, s in res:
        got.setdefault(t, {}).update(h)
        print(f"cell {t} {c}: {len(h)} prompts, {s:.0f}s", flush=True)
    cmp = {}
    for t, h in got.items():
        r = rec.get(t, {})
        m = sum(1 for k, v in h.items() if r.get(k) == v)
        cmp[t] = {"regenerated": len(h), "recorded": len(r), "match": m, "ids_equal": set(h) == set(r)}
    doc = {"seed": SEED, "profile": "full3", "tokenizer_json_sha256": hashlib.sha256(open(tok_json, "rb").read()).hexdigest(),
           "compare": cmp, "wall_s": time.time() - t0, "prompt_hashes": got}
    json.dump(doc, open(out, "w"), indent=1, sort_keys=True)
    print(json.dumps(cmp, indent=1))

if __name__ == "__main__":
    main()

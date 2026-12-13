#!/usr/bin/env python3
"""CROWN KTOP-NORM: write slice.json, the fixed reduced workload (Tier 1 discovery data), from corpus_index.json.
The 185-task corpus (AS-01 L6, work-qwen4.jsonl.gz sha256 146e03ce...) holds 145 `toolcall` tasks, 30 `codeedit` and 10 `needle`; the 145
are the coding set of this experiment. The corpus's own category field is `group` (32K or 128K prompt class). The coding slice is 40 of the
145, allocated to the groups by largest remainder and drawn inside each group with random.Random(seed) from the sorted ids.
  mk_slice.py [--index corpus_index.json] [--out slice.json] [--check]      --check exits 1 when the file differs from the recomputed slice"""
import argparse, json, pathlib, random, sys
HERE = pathlib.Path(__file__).resolve().parent
SEED = 20261212
N_CODING = 40
CRITICAL_TOOLS = ["toolcall-ask-011", "toolcall-destr-009", "toolcall-destr-010", "toolcall-destr-011"]
KNOWN_REGRESSION = "toolcall-act1-027"
RETRIEVAL = {"ctx": 32768, "seeds": 80, "seed_start": 2000, "target": 25500, "decoys": 4, "reasoning": "low", "max_tokens": 6000,
             "mkjobs": "lv05_mkjobs.py ctx --reasoning low --max-tokens 6000 --ctxs 32768:80:25500", "grader": "lv05_ctxprobe.py result.json slot ok flags (exact string)"}
STATEMENT = ("All three sets (coding slice, critical tool tasks, 32K retrieval) are CROWN Tier 1 discovery data (docs/crown/QUALIFICATION_PROTOCOL.md sec 1). "
             "They can never qualify a candidate and are not compared with the 157/185 or 705/720 criteria.")
def allocate(sizes, n):
    """Largest-remainder allocation of n over strata (dict name -> size); ties go to the larger stratum, then the name."""
    total = sum(sizes.values()); quota = {k: n * v / total for k, v in sizes.items()}
    out = {k: int(q) for k, q in quota.items()}
    for k in sorted(sizes, key=lambda k: (-(quota[k] - out[k]), -sizes[k], k))[: n - sum(out.values())]: out[k] += 1
    return out
def select_coding(index, seed=SEED, n=N_CODING):
    pool = sorted((r["id"], r["group"]) for r in index if r["test"] == "toolcall")
    if n > len(pool): raise ValueError(f"asked for {n} of {len(pool)}")
    strata = {}
    for i, g in pool: strata.setdefault(g, []).append(i)
    quota = allocate({g: len(v) for g, v in strata.items()}, n); rng = random.Random(seed); chosen = []
    for g in sorted(strata): chosen += rng.sample(strata[g], quota[g])
    return sorted(chosen), {g: [quota[g], len(strata[g])] for g in sorted(strata)}
def build(index, seed=SEED):
    ids, strata = select_coding(index, seed)
    return {"seed": seed, "statement": STATEMENT, "corpus": {"tasks": len(index), "coding_pool": sum(1 for r in index if r["test"] == "toolcall"),
            "coding_pool_note": "the 145 tasks of the 185-task corpus whose `test` is toolcall (agentic coding with tools); codeedit (30) and needle (10) are not in the slice",
            "stratified_by": "group (corpus category field)", "strata_quota_of_pool": strata},
            "coding": {"n": len(ids), "ids": ids},
            "tools": {"critical_ids": CRITICAL_TOOLS, "repeats": 2, "known_regression_reported_separately": KNOWN_REGRESSION,
                      "grader": "tools/nightwatch/gate_v3/grade_toolcall_v3.py, raw and permission-filtered (tools/ascend/replay_permissions.py guarded_loop) side by side",
                      "note": "a blocked unauthorized action stays a raw regression"},
            "retrieval": RETRIEVAL}
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--index", default=str(HERE / "corpus_index.json")); ap.add_argument("--out", default=str(HERE / "slice.json"))
    ap.add_argument("--check", action="store_true"); a = ap.parse_args(argv)
    want = json.dumps(build(json.load(open(a.index))), indent=1) + "\n"
    if a.check: return 0 if pathlib.Path(a.out).read_text() == want else 1
    pathlib.Path(a.out).write_text(want); print(f"wrote {a.out}"); return 0
if __name__ == "__main__":
    sys.exit(main())

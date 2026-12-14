#!/usr/bin/env python3
"""CROWN Tier 2: per-task validation of 185-task corpus passes, and the paired comparison of arms.
analyze.py (ASCEND-01) counts validated tasks per arm but does not keep which tasks validated. This grades each arm's
responses.jsonl with the same grader (analyze.grade_one: a task validates only when every item scores 1.0), prints each arm's count by
test, the tasks that differ from the first arm, and the exact McNemar test (analyze.mcnemar_exact) of each arm against the first.
  t2_taskdiff.py RAW_DIR RUN ARM [ARM ...] [--json OUT] [--list ID,ID,...]
RAW_DIR holds a01/RUN/ARM/L6-full/responses.jsonl (a01_collect.sh output) and work/cases-qwen4.pkl. Run from the repository root.
The first ARM is the comparison arm. --list prints each arm's grade for the named task ids as well."""
import argparse
import importlib.util
import json
import multiprocessing
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
AN = ROOT / ".worktrees/phoenix/tools/integrated/inkcmp/analyze.py"


def load_analyze():
    for p in (ROOT / "tools/wildfire", AN.parent):
        sys.path.insert(0, str(p))
    spec = importlib.util.spec_from_file_location("analyze", AN)
    m = importlib.util.module_from_spec(spec)
    sys.modules["analyze"] = m
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("raw")
    ap.add_argument("run")
    ap.add_argument("arms", nargs="+")
    ap.add_argument("--json")
    ap.add_argument("--list", default="")
    a = ap.parse_args()
    an = load_analyze()
    raw = pathlib.Path(a.raw)
    pkl = str(raw / "work/cases-qwen4.pkl")
    grades = {}
    with multiprocessing.Pool(8) as pool:
        for arm in a.arms:
            recs = [json.loads(l) for l in (raw / "a01" / a.run / arm / "L6-full/responses.jsonl").read_text().splitlines() if l.strip()]
            g = pool.map(an.grade_one, [(pkl, r["id"], r) for r in recs])
            grades[arm] = {r["id"]: (1 if x and x["score"] == 1.0 else 0, r["test"]) for r, x in zip(recs, g)}
    base = a.arms[0]
    out = {"comparison_arm": base, "arms": {}}
    for arm in a.arms:
        d = grades[arm]
        by = {}
        for _, (ok, t) in d.items():
            by.setdefault(t, [0, 0])
            by[t][0] += ok
            by[t][1] += 1
        ids = set(d) & set(grades[base])
        only_arm = sorted(i for i in ids if d[i][0] and not grades[base][i][0])
        only_base = sorted(i for i in ids if grades[base][i][0] and not d[i][0])
        p = an.mcnemar_exact(len(only_arm), len(only_base)) if arm != base else None
        out["arms"][arm] = {"validated": sum(v[0] for v in d.values()), "n": len(d), "by_test": {t: f"{v[0]}/{v[1]}" for t, v in sorted(by.items())},
                            "validated_only_here": only_arm, "validated_only_in_comparison": only_base, "mcnemar_p": p,
                            "validated_ids": sorted(i for i, (ok, _) in d.items() if ok)}
        print(f"{arm}: {out['arms'][arm]['validated']}/{len(d)} {out['arms'][arm]['by_test']}")
        if arm != base:
            print(f"  only {arm}: {len(only_arm)} {only_arm}\n  only {base}: {len(only_base)} {only_base}\n  McNemar exact p = {p}")
    for tid in [x for x in a.list.split(",") if x]:
        print(tid, {arm: grades[arm].get(tid, ("-", ""))[0] for arm in a.arms})
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

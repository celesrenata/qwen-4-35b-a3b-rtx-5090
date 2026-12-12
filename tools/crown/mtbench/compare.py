#!/usr/bin/env python3
"""Determinism report for two result.json files of the same workload: workload hash, per-task validated vectors, reply sha agreement,
token totals, the first diverging request. Exit 0 when the workload hashes and the validated vectors are equal.
The workload is a pure function of (seed, generator version), but a later prompt depends on the earlier replies, so two runs of one engine
agree only while the engine is deterministic; two different engines are expected to diverge.
"""
import json
import sys
def compare(a, b):
    ta = {t["name"]: t["validated"] for t in a["tasks"]}
    tb = {t["name"]: t["validated"] for t in b["tasks"]}
    ra, rb = a.get("reply_sha", {}), b.get("reply_sha", {})
    keys = [k for k in ra if k in rb]
    same = [k for k in keys if ra[k] == rb[k]]
    first = next((k for k in keys if ra[k] != rb[k]), None)
    ma, mb = a["metrics"], b["metrics"]
    tok = {k: (ma[k], mb[k]) for k in ("prompt_tokens", "reused_tokens", "read_tokens")}
    rep = {"workload_equal": a["workload_sha256"] == b["workload_sha256"],
           "validated_vector_equal": ta == tb,
           "validated": (ma["validated_tasks"], mb["validated_tasks"]),
           "tasks_that_differ": sorted(k for k in set(ta) | set(tb) if ta.get(k) != tb.get(k)),
           "reply_sha_agreement": round(len(same) / len(keys), 4) if keys else None,
           "requests_compared": len(keys), "requests_only_in_one": len(set(ra) ^ set(rb)),
           "token_totals": tok, "token_totals_equal": all(x == y for x, y in tok.values()),
           "first_divergence": first}
    rep["ok"] = rep["workload_equal"] and rep["validated_vector_equal"]
    return rep
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2 or argv[0] in ("-h", "--help"):
        print(__doc__)
        print("usage: compare.py RESULT_A.json RESULT_B.json")
        return 0 if argv and argv[0] in ("-h", "--help") else 2
    rep = compare(*[json.load(open(p)) for p in argv])
    print(json.dumps(rep, indent=1))
    return 0 if rep["ok"] else 1
if __name__ == "__main__":
    sys.exit(main())

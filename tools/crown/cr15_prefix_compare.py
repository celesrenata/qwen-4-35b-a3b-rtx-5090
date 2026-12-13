#!/usr/bin/env python3
"""CR-15 check P1 and the priority-0 diagnosis: compare CR-14 prefix bench runs (bench.json) step by step.

Inputs: label=path/to/bench.json pairs (labels like F-spec, R-spec, F-nat, R-nat).
For each run: per step, cold (mode off) vs warm (mode on_pool_off) reply sha, the first differing character, and, when the
cold step carries top_logprobs, the cold top-2 gap at the cold token that holds the first differing character.
Across runs: for each mode and step, whether two runs' replies are byte-identical (R vs F at the same spec decides P1;
spec vs nat on the same engine shows what speculation changes).
Output: a JSON summary on stdout (or --json FILE) and a short table on stderr. Nothing is graded from file names: only the
replies and engine fields recorded by the bench."""
import argparse, json, sys


def first_diff(a, b):
    n = min(len(a), len(b))
    for i in range(n):
        if a[i] != b[i]:
            return i
    return None if len(a) == len(b) else n


def gap_at(step, pos):
    """cold top-2 gap (nats) at the cold token that holds character pos, from the step's own logprobs; None if absent"""
    lp = step.get("logprobs")
    if not lp or pos is None:
        return None
    off = 0
    for t in lp:
        s = bytes(t.get("bytes") or t["token"].encode()).decode("utf-8", "replace")
        if off + len(s) > pos:
            tops = sorted((x["logprob"] for x in t.get("top_logprobs", [])), reverse=True)
            return round(tops[0] - tops[1], 4) if len(tops) >= 2 else None
        off += len(s)
    return None


def steps(bench, mode):
    return bench["modes"][mode]["steps"]


def run_summary(bench):
    off, on = steps(bench, "off"), steps(bench, "on_pool_off")
    rows = []
    for k in off:
        if k not in on:
            continue
        a, b = off[k], on[k]
        same = a.get("sha") == b.get("sha")
        d = None if same else first_diff(a.get("text", ""), b.get("text", ""))
        e_on = b.get("engine", {})
        rows.append({"step": k, "identical": same, "first_diff_char": d, "cold_gap_nats": None if same else gap_at(a, d),
                     "prompt_tokens_cold": a.get("prompt_tokens"), "prompt_tokens_warm": b.get("prompt_tokens"),
                     "warm_reused": e_on.get("reused"), "warm_read": e_on.get("read")})
    return rows


def cross(b1, b2, mode):
    s1, s2 = steps(b1, mode), steps(b2, mode)
    return {k: s1[k].get("sha") == s2[k].get("sha") for k in s1 if k in s2}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", help="label=bench.json")
    ap.add_argument("--json")
    a = ap.parse_args()
    B = {}
    for r in a.runs:
        lab, path = r.split("=", 1)
        B[lab] = json.load(open(path))
    out = {"runs": {}, "cross": {}}
    for lab, b in B.items():
        rows = run_summary(b)
        out["runs"][lab] = {"engine_sha256": b.get("engine_sha256"), "spec": b.get("spec"), "steps": rows,
                            "differing_steps": sum(1 for x in rows if not x["identical"]), "n_steps": len(rows)}
        print(f"{lab:10s} spec={b.get('spec')} engine={str(b.get('engine_sha256'))[:8]} cold!=warm {out['runs'][lab]['differing_steps']}/{len(rows)}", file=sys.stderr)
        for x in rows:
            if not x["identical"]:
                print(f"   {x['step']:4s} first diff char {x['first_diff_char']} cold gap {x['cold_gap_nats']} reused {x['warm_reused']} read {x['warm_read']}", file=sys.stderr)
    labs = list(B)
    for i in range(len(labs)):
        for j in range(i + 1, len(labs)):
            for mode in ("off", "on_pool_off"):
                c = cross(B[labs[i]], B[labs[j]], mode)
                key = f"{labs[i]}|{labs[j]}|{mode}"
                out["cross"][key] = {"identical_steps": sum(c.values()), "n": len(c), "differing": [k for k, v in c.items() if not v]}
                print(f"{key:34s} identical {sum(c.values())}/{len(c)} differ {out['cross'][key]['differing']}", file=sys.stderr)
    s = json.dumps(out, indent=1)
    if a.json:
        open(a.json, "w").write(s)
    else:
        print(s)


if __name__ == "__main__":
    main()

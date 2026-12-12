#!/usr/bin/env python3
"""CR-06 E4 root cause: why 15 of the 720 slots did not pair (13 unpaired, 2 prompt-token mismatches).
  cr06_e4_pairing.py CAND_DIR[,..] --ref REF_DIR[,..] --ref-arm fp32 --cand-arm cand [--out FILE.json]
Per seed: the reference's and the candidate's prompt_tokens and project names, the names the CURRENT probe (tools/leviathan/lv05_ctxprobe.py build) gives for the
haystack size recorded in the run's run.json (the size before per-seed sizing), and the seed's deviation from the target. A seed whose reference prompt deviates
from the target by more than the probe's per-seed tolerance max(300, target//100) was resized by the probe after commit c2e19763; a reference taken before that
commit kept the unsized prompt. Reads rows only; no rule is changed."""
import argparse
import json
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "leviathan"))
import cr02_e4 as E
def seed_table(rows):
    t = {}
    for (ctx, seed, name), v in rows.items():
        s = t.setdefault((ctx, seed), {"prompt_tokens": v["prompt_tokens"], "names": []})
        s["names"].append(name)
    return t
def run_meta(dirs):
    meta = {}
    for root in dirs:
        for c in pathlib.Path(root).iterdir():
            f = c / "run.json"
            if f.exists():
                r = json.load(open(f))
                for s in range(r["seed_start"], r["seed_start"] + r["seeds"]):
                    meta[(c.name, s)] = r
    return meta
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cand")
    ap.add_argument("--ref", required=True)
    ap.add_argument("--ref-arm", default="fp32")
    ap.add_argument("--cand-arm", default="cand")
    ap.add_argument("--out")
    a = ap.parse_args()
    import lv05_ctxprobe as P
    ref_dirs, cand_dirs = a.ref.split(","), a.cand.split(",")
    ref, _ = E.load(ref_dirs, a.ref_arm)
    cand, _ = E.load(cand_dirs, a.cand_arm)
    rt, ct = seed_table(ref), seed_table(cand)
    meta = run_meta(ref_dirs)
    seeds = {}
    for key in sorted(set(rt) | set(ct)):
        ctx, seed = key
        m = meta.get(key)
        target = m["target_prompt_tokens"] if m else None
        n = m.get("haystack_lines") if m else None
        cur = [s["name"] for s in P.build(n, seed, int(ctx), m["decoys"])[1]] if m else None
        tol = max(300, target // 100) if target else None
        r, c = rt.get(key), ct.get(key)
        seeds[f"{ctx}/{seed}"] = {
            "reference_prompt_tokens": r and r["prompt_tokens"], "candidate_prompt_tokens": c and c["prompt_tokens"],
            "reference_names": r and sorted(r["names"]), "candidate_names": c and sorted(c["names"]),
            "unsized_build_names": cur and sorted(cur), "reference_is_unsized_build": bool(r and cur and sorted(cur) == sorted(r["names"])),
            "reference_deviation_from_target": r and target and r["prompt_tokens"] - target, "per_seed_tolerance": tol,
            "needs_resize": bool(r and target and abs(r["prompt_tokens"] - target) >= tol),
            "same_names": bool(r and c and sorted(r["names"]) == sorted(c["names"])), "same_prompt_tokens": bool(r and c and r["prompt_tokens"] == c["prompt_tokens"])}
    affected = sorted((k for k, v in seeds.items() if not v["same_names"] or not v["same_prompt_tokens"]), key=lambda k: (int(k.split("/")[0]), int(k.split("/")[1])))
    unpaired = sorted(set(cand) ^ set(ref))
    mism = sorted(k for k in set(cand) & set(ref) if cand[k]["prompt_tokens"] != ref[k]["prompt_tokens"])
    res = {"seeds_differing": affected, "unpaired_slots": len(unpaired), "unpaired_in_candidate_only": len(set(cand) - set(ref)),
           "unpaired_in_reference_only": len(set(ref) - set(cand)), "prompt_token_mismatch_slots": [list(k) for k in mism],
           "slots_in_differing_seeds": sum(len(ref_or) for ref_or in [[k for k in ref if f"{k[0]}/{k[1]}" in affected]]),
           "all_differing_seeds_need_resize": all(seeds[k]["needs_resize"] for k in affected),
           "all_differing_seeds_reference_is_unsized_build": all(seeds[k]["reference_is_unsized_build"] for k in affected),
           "unaffected_seeds_identical": all(v["same_names"] and v["same_prompt_tokens"] for k, v in seeds.items() if k not in affected),
           "unaffected_seeds_need_resize": [k for k, v in seeds.items() if k not in affected and v["needs_resize"]], "seeds": seeds}
    print(json.dumps({k: v for k, v in res.items() if k != "seeds"}, indent=1))
    for k in affected:
        s = seeds[k]
        print(k, "ref", s["reference_prompt_tokens"], s["reference_names"], "cand", s["candidate_prompt_tokens"], s["candidate_names"])
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(res, indent=1) + "\n")
    return 0
if __name__ == "__main__":
    sys.exit(main())

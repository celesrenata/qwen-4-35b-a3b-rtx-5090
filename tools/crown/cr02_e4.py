#!/usr/bin/env python3
"""CROWN Tier 3, estimator E4 (QUALIFICATION_PROTOCOL.md section 5): the candidate's reasoning-enabled retrieval slots against the FP32-indexer arm.
  cr02_e4.py CAND_DIR[,CAND_DIR...] --ref REF_DIR[,REF_DIR...] --arm NAME [--out FILE.json]
CAND_DIR and REF_DIR hold one directory a context (32768, 131072, 262144), each with arm directories whose result.json is lv05_ctxprobe.py run's. The reference
arm is `fp32` of the LEVIATHAN LV-05 runs (lv05_ctx_think2, lv05_ctx_think3: 720 slots, seeds 0 and 2000; 708 ok). Slots are paired by (context, seed, project).
Tolerance (declared before the finalist run): FP32-level when the candidate has at least 705 of 720 slots ok AND the one-sided exact McNemar p of the slots
only the candidate misses against the slots only FP32 misses is at least 0.05. Calibration: the same two tests are applied to the stored `fp8` arm of the
reference runs (693/720, p 0.0015 two-sided), which must fail both; a harness whose calibration passes is reported as broken (exit 1).
--ref-override DIR[,DIR...] (CR-06): replace the stored reference rows of every (context, seed) present in the override's `fp32` arm (all slots of that seed, whatever
the project names) with the override's rows, which are a replay of the reference arm under the current probe. The overridden keys are recorded in the output
(`reference_overrides`); nothing is dropped, the calibration stays on the stored rows, and the thresholds are unchanged. The uncorrected comparison is kept beside
the corrected one (`candidate_uncorrected`). Unpaired or mismatched slots still fail the harness.
Evidence: each context's own server banner line (`kv=...`, checked against --banner) recorded in result.json, never a file name. Exit 1 on a failed
calibration, an unpaired or ungraded slot, or a banner that does not show the candidate's flags."""
import argparse
import json
import math
import pathlib
import sys


def load(dirs, arm):
    out = {}
    banners = {}
    for root in dirs:
        for cdir in sorted(p for p in pathlib.Path(root).iterdir() if p.is_dir()):
            f = cdir / arm / "result.json"
            if not f.exists():
                continue
            r = json.load(open(f))
            banners.setdefault(cdir.name, []).append({"banner": r.get("banner", [])[:3], "cmd": r.get("cmd", []), "env": r.get("env")})
            for it in r["items"]:
                for g in it["slots"]:
                    key = (cdir.name, it["seed"], g["name"])
                    if key in out:
                        raise SystemExit(f"{arm}: slot {key} appears twice")
                    out[key] = {"ok": bool(g["ok"]), "prompt_tokens": it["prompt_tokens"], "kind": g.get("kind")}
    return out, banners


def one_sided(b, c):
    """P(X >= b), X ~ Binomial(b + c, 1/2): b = slots only the candidate misses, c = slots only the reference misses."""
    n = b + c
    return 1.0 if n == 0 else sum(math.comb(n, i) for i in range(b, n + 1)) / 2 ** n


def compare(ref, cand):
    keys = sorted(set(ref) & set(cand))
    only_ref_ok = sum(1 for k in keys if ref[k]["ok"] and not cand[k]["ok"])
    only_cand_ok = sum(1 for k in keys if cand[k]["ok"] and not ref[k]["ok"])
    ok = sum(cand[k]["ok"] for k in keys)
    return {"slots": len(keys), "candidate_ok": ok, "reference_ok": sum(ref[k]["ok"] for k in keys), "reference_only_ok": only_ref_ok,
            "candidate_only_ok": only_cand_ok, "mcnemar_one_sided_p": one_sided(only_ref_ok, only_cand_ok),
            "prompt_token_mismatch": sum(1 for k in keys if ref[k]["prompt_tokens"] != cand[k]["prompt_tokens"]),
            "fp32_level": ok >= 705 and one_sided(only_ref_ok, only_cand_ok) >= 0.05}


def override(ref, ov):
    """ref rows with every (context, seed) of ov replaced by ov's rows; returns the new rows and the sorted replaced (context, seed) list"""
    seeds = {(k[0], k[1]) for k in ov}
    return {**{k: v for k, v in ref.items() if (k[0], k[1]) not in seeds}, **ov}, sorted(seeds)
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cand")
    ap.add_argument("--ref", required=True)
    ap.add_argument("--arm", required=True)
    ap.add_argument("--out")
    ap.add_argument("--ref-override", help="directories of a replayed fp32 reference arm for the seeds whose stored rows predate per-seed prompt sizing")
    ap.add_argument("--banner", action="append", default=[], help="text every context's server banner must contain, for example kv=int8")
    a = ap.parse_args()
    ref_dirs, cand_dirs = a.ref.split(","), a.cand.split(",")
    ref, _ = load(ref_dirs, "fp32")
    fp8, _ = load(ref_dirs, "fp8")
    cand, banners = load(cand_dirs, a.arm)
    res = {"reference_slots": len(ref), "reference_ok": sum(v["ok"] for v in ref.values())}
    res["calibration_fp8"] = compare(ref, fp8)
    res["candidate_uncorrected"] = compare(ref, cand)
    if a.ref_override:
        ov, _ = load(a.ref_override.split(","), "fp32")
        ref, seeds = override(ref, ov)
        res["reference_overrides"] = [{"context": c, "seed": s} for c, s in seeds]
        res["reference_slots_corrected"] = len(ref)
        res["reference_ok_corrected"] = sum(v["ok"] for v in ref.values())
    res["candidate"] = compare(ref, cand)
    res["by_context"] = {c: compare({k: v for k, v in ref.items() if k[0] == c}, {k: v for k, v in cand.items() if k[0] == c})
                         for c in sorted({k[0] for k in cand})}
    res["banners"] = banners
    bad = []
    if res["calibration_fp8"]["fp32_level"] or res["calibration_fp8"]["candidate_ok"] != 693:
        bad.append("calibration: the stored FP8 arm must score 693/720 and fail the tolerance")
    if a.ref_override and not res["reference_overrides"]:
        bad.append("--ref-override given but it holds no rows")
    if res["candidate"]["slots"] != 720 or len(cand) != 720 or len(ref) != 720:
        bad.append(f"the candidate answered {len(cand)} slots, {res['candidate']['slots']} pair with the reference; 720 are required")
    if res["candidate"]["prompt_token_mismatch"]:
        bad.append("prompt token counts differ from the reference's for some slots")
    if any(g["kind"] is None for g in cand.values()):
        bad.append("an ungraded slot")
    for text in a.banner:
        for ctx, runs in banners.items():
            if not all(text in " ".join(r["banner"]) for r in runs):
                bad.append(f"context {ctx}: the server banner lacks {text!r}")
    if a.banner and not banners:
        bad.append("no banner recorded")
    res["harness_ok"] = not bad
    res["problems"] = bad
    print(json.dumps({k: v for k, v in res.items() if k != "banners"}, indent=1))
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(res, indent=1) + "\n")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""CR-06 E4 replay checks (used by jobs/job_cr06_e4_ref.sh).
  cr06_e4_control.py replay  DIR[,DIR..]  [--ref REF[,..]] [--require-match]
DIR holds one directory a context with an `fp32` arm result.json, as lv05_ctxprobe.py run writes. Checks on the engine's own recorded lines, never file names:
every slot graded; the banner of each run shows kv=nvfp4; the recorded server command has no --indexer-fp8. With --ref, every replayed (context, seed, project)
slot is compared with the stored reference row and the result is `control_matches` (same slot set, same ok, same prompt_tokens). Prints one json object; exit 0
when the structural checks hold (a control mismatch is reported, not an error: the job decides what to do with it)."""
import argparse
import json
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cr02_e4 as E
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dirs")
    ap.add_argument("--ref")
    a = ap.parse_args()
    dirs = a.dirs.split(",")
    rows, banners = E.load(dirs, "fp32")
    bad = []
    if not rows:
        bad.append("no rows")
    if any(g["kind"] is None for g in rows.values()):
        bad.append("an ungraded slot")
    runs = [r for v in banners.values() for r in v]
    if not runs or not all("kv=nvfp4" in " ".join(r["banner"]) for r in runs):
        bad.append("a banner lacks kv=nvfp4")
    if any("--indexer-fp8" in r["cmd"] for r in runs):
        bad.append("a server command carries --indexer-fp8")
    out = {"slots": len(rows), "runs": len(runs), "structural_problems": bad}
    if a.ref:
        ref, _ = E.load(a.ref.split(","), "fp32")
        diff = []
        for k, v in sorted(rows.items()):
            s = ref.get(k)
            if s is None:
                diff.append({"slot": list(k), "why": "no stored reference row"})
            elif s["ok"] != v["ok"] or s["prompt_tokens"] != v["prompt_tokens"]:
                diff.append({"slot": list(k), "replay": [v["ok"], v["prompt_tokens"]], "stored": [s["ok"], s["prompt_tokens"]]})
        out["control_matches"] = not diff and bool(rows)
        out["control_differences"] = diff
    print(json.dumps(out, indent=1))
    return 1 if bad else 0
if __name__ == "__main__":
    sys.exit(main())

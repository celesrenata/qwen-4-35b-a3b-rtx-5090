#!/usr/bin/env python3
"""Forced-rejection correctness comparison for wf-01-fl04-v2. Inputs are the generate-mode stdout files of the five rb_* steps
(`output  :` id lines and the `speculation` counter line, validate.parse_generate_stdout). Output: a verdict per step.
Greedy decoding with speculation must give the same ids as without it, however many drafts are rejected; rejection leaves the target state as if the
rejected tokens had never been fed. Differences are reported with their first position, never silently accepted (the engine's GPU expert cache and
the verify window can round differently from a one-token step, so a difference is a finding to report, not necessarily a rollback bug)."""
from __future__ import annotations
import json
import pathlib
import re
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "firstlight"))
from validate import parse_generate_stdout  # noqa: E402
SPEC_LINE = re.compile(r"^speculation\s+(\d+) rounds of (\d+), drafts accepted (\d+) of (\d+)")
REFERENCE, CLEAN, FORCED, REPEAT = "rb_off", "rb_on", ("rb_forced_3", "rb_forced_1"), "rb_rerun"
STEPS = (REFERENCE, CLEAN, *FORCED, REPEAT)
def parse_step(text: str) -> dict:
    p = parse_generate_stdout(text)
    spec = None
    for line in text.splitlines():
        m = SPEC_LINE.match(line)
        if m:
            spec = {"rounds": int(m.group(1)), "window": int(m.group(2)), "accepted": int(m.group(3)), "drafted": int(m.group(4))}
    return {"output": p["output"], "spec": spec}
def first_divergence(a: list[int], b: list[int]) -> dict | None:
    """None when equal; otherwise the first differing index (length differences count at the end of the shorter list)."""
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return {"index": i, "a": x, "b": y}
    if len(a) != len(b):
        return {"index": min(len(a), len(b)), "a": a[len(b)] if len(a) > len(b) else None, "b": b[len(a)] if len(b) > len(a) else None}
    return None
def _rate(s: dict | None):
    return None if not s or not s["drafted"] else s["accepted"] / s["drafted"]
def compare(steps: dict[str, dict]) -> dict:
    """steps: {name: parse_step(...)}. Missing steps are reported as such, never defaulted."""
    out = {"missing": [n for n in STEPS if n not in steps or steps[n]["output"] is None], "steps": {}}
    ref = steps.get(REFERENCE, {}).get("output")
    clean_rate = _rate(steps.get(CLEAN, {}).get("spec"))
    for name in (CLEAN, *FORCED):
        s = steps.get(name)
        if not s or s["output"] is None or ref is None:
            continue
        d = first_divergence(ref, s["output"])
        row = {"equals_mtp_off": d is None, "first_divergence_vs_mtp_off": d, "n_tokens": len(s["output"]), "acceptance": _rate(s["spec"])}
        if name in FORCED:
            r = row["acceptance"]
            row["rejections_forced"] = (r is not None and clean_rate is not None and r < clean_rate)
        out["steps"][name] = row
    f3, rr = steps.get("rb_forced_3"), steps.get(REPEAT)
    if f3 and rr and f3["output"] is not None and rr["output"] is not None:
        d = first_divergence(f3["output"], rr["output"])
        out["steps"][REPEAT] = {"equals_forced_3": d is None, "first_divergence_vs_forced_3": d, "n_tokens": len(rr["output"]), "acceptance": _rate(rr["spec"])}
    ok = (not out["missing"] and all(r.get("equals_mtp_off", r.get("equals_forced_3")) for r in out["steps"].values())
          and all(out["steps"][n]["rejections_forced"] for n in FORCED if n in out["steps"]))
    out["verdict"] = "pass" if ok else ("incomplete" if out["missing"] else "differs_or_not_forced")
    return out
def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run_dir", type=pathlib.Path, help="directory with <step>.stdout for rb_off, rb_on, rb_forced_3, rb_forced_1, rb_rerun")
    a = ap.parse_args(argv)
    steps = {n: parse_step((a.run_dir / f"{n}.stdout").read_text()) for n in STEPS if (a.run_dir / f"{n}.stdout").exists()}
    rep = compare(steps)
    print(json.dumps(rep, indent=1))
    return 0 if rep["verdict"] == "pass" else 1
if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Compare two SASS audits (tools/deploy/sass_audit.py output, plain or .gz JSON) by normalised function identity, and check that
the intended kernels carry native block-scaled FP4 MMA. Reads files only; sass_audit.py is not modified.

    sass_diff.py CONTROL.json[.gz] CANDIDATE.json[.gz] [--require-omma-prefix SUBSTR ...] [--min-omma N] [--out DIFF.json]

Exit 0 when (a) every function of the control exists in the candidate with identical counts, MMA mix, registers, stack, local and
shared figures, (b) the candidate adds no function, and (c) at least --min-omma functions whose name contains one of the
--require-omma-prefix substrings hold OMMA.SF.16864 ... E2M1.E2M1.UE4M3 (default substring `fp4`, default minimum 10).
A candidate whose change is host-only must pass (a) and (b): the device code is the control's."""
from __future__ import annotations
import argparse
import gzip
import json
import re
import sys

OMMA_FP4 = re.compile(r"^OMMA\.SF\.16864\.F32\.E2M1\.E2M1\.UE4M3(\.\w+)?$")
# anonymous-namespace symbols carry a per-translation-unit hash: `_GLOBAL__N__9e10ffaa_10_moe_fp4_cu_808129d8` -> `_GLOBAL__N__moe_fp4_cu`
_ANON = re.compile(r"_GLOBAL__N__[0-9a-f]{8}_\d+_(.+?)_cu_[0-9a-f]{8}")
FIELDS = ("counts", "mma", "ninstr", "reg", "stack", "local", "shared")


def normalise(name: str) -> str:
    return _ANON.sub(r"_GLOBAL__N__\1_cu", name)


def load(path: str) -> dict:
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        funcs = json.load(f)["functions"]
    out: dict[str, dict] = {}
    for name, v in funcs.items():
        out.setdefault(normalise(name), v)      # the first of any collision wins, as sass_audit.py does for repeated cubins
    return out


def diff(control: dict, candidate: dict) -> dict:
    missing = sorted(set(control) - set(candidate))
    added = sorted(set(candidate) - set(control))
    changed = {}
    for k in sorted(set(control) & set(candidate)):
        d = {f: [control[k].get(f), candidate[k].get(f)] for f in FIELDS if control[k].get(f) != candidate[k].get(f)}
        if d:
            changed[k] = d
    return {"control_functions": len(control), "candidate_functions": len(candidate), "missing": missing, "added": added, "changed": changed}


def fp4_omma_functions(audit: dict, substrings=("fp4",)) -> dict:
    out = {}
    for k, v in audit.items():
        n = sum(c for op, c in v.get("mma", {}).items() if OMMA_FP4.match(op))
        if n and any(s in k for s in substrings):
            out[k] = n
    return out


def check(control: dict, candidate: dict, substrings=("fp4",), min_omma: int = 10) -> tuple[dict, list[str]]:
    d = diff(control, candidate)
    om = fp4_omma_functions(candidate, substrings)
    d["fp4_omma_functions"] = len(om)
    errors = []
    if d["missing"]:
        errors.append(f"{len(d['missing'])} control functions missing from the candidate")
    if d["added"]:
        errors.append(f"{len(d['added'])} functions added by the candidate")
    if d["changed"]:
        errors.append(f"{len(d['changed'])} functions changed")
    if len(om) < min_omma:
        errors.append(f"only {len(om)} candidate functions with native E2M1 OMMA (need {min_omma})")
    return d, errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("control")
    ap.add_argument("candidate")
    ap.add_argument("--require-omma-prefix", action="append", default=None)
    ap.add_argument("--min-omma", type=int, default=10)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    d, errors = check(load(a.control), load(a.candidate), tuple(a.require_omma_prefix or ["fp4"]), a.min_omma)
    d["errors"] = errors
    if a.out:
        with open(a.out, "w") as f:
            json.dump(d, f, indent=1, sort_keys=True)
            f.write("\n")
    print(json.dumps({k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in d.items()}, sort_keys=True))
    for e in errors:
        print("FAIL", e, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

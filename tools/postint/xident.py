#!/usr/bin/env python3
"""Bitwise identity of teacher-forced score rows between two run_tf.py outputs (CPU only).
  xident.py REF_DIR NEW_DIR [--json OUT]      each DIR holds tf_*.tsv (and fv_*.tsv); exit 0 when every file of REF is byte-identical in NEW and NEW has no extra file
Used with a determinism control: REF = INTEGRATED, a second INTEGRATED run, then the candidate. If INTEGRATED differs from itself, bitwise identity is not a valid test for this engine
and the candidate is judged by KLD against INTEGRATED within the INTEGRATED-vs-INTEGRATED spread instead (tools/integrated/compare_r0mkv.py)."""
import argparse, hashlib, json, pathlib, sys


def digest(d: pathlib.Path) -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.glob("*.tsv"))}


def compare(ref: pathlib.Path, new: pathlib.Path) -> dict:
    a, b = digest(ref), digest(new)
    differ = sorted(k for k in a if k in b and a[k] != b[k])
    return {"files_ref": len(a), "files_new": len(b), "missing_in_new": sorted(set(a) - set(b)), "extra_in_new": sorted(set(b) - set(a)), "differ": differ,
            "identical": bool(a) and a.keys() == b.keys() and not differ}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ref"); ap.add_argument("new"); ap.add_argument("--json")
    x = ap.parse_args()
    r = compare(pathlib.Path(x.ref), pathlib.Path(x.new))
    t = json.dumps(r, indent=1)
    if x.json:
        pathlib.Path(x.json).write_text(t + "\n")
    print(t)
    sys.exit(0 if r["identical"] else 1)

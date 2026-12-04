#!/usr/bin/env python3
"""Static SM120 audit of a compiled engine: per-function instruction classes from `cuobjdump -sass` and register/stack/local
usage from `cuobjdump -res-usage`. Reads files only. It reports what is *compiled*; it says nothing about what the runtime
dispatches (see docs/SM120_BASELINE.md).

    sass_audit.py SASS_TXT RES_TXT OUT_JSON

Output: {"functions": {mangled: {"counts": {...}, "mma": {"OMMA.<mods>": n, ...}, "reg": int, "stack": int, "local": int,
         "shared": int, "ninstr": int}}}. Functions defined in several cubins are merged by taking the maximum resource figures
and summing nothing twice (the first cubin occurrence wins for instruction counts).
"""
from __future__ import annotations
import json
import re
import sys
from collections import Counter

INSTR = re.compile(r"^\s+/\*([0-9a-f]{4,})\*/\s+(?:@!?U?P\w+\s+)?([A-Z][A-Z0-9_]*(?:\.[A-Za-z0-9_]+)*)")
FUNC = re.compile(r"^\s+Function : (\S+)")
RES = re.compile(r"^\s*Function (\S+):")
RESV = re.compile(r"REG:(\d+) STACK:(\d+) SHARED:(\d+) LOCAL:(\d+)")
TRACKED = ("HMMA", "IMMA", "QMMA", "OMMA", "DMMA", "BMMA", "LDL", "STL", "LDS", "STS", "LDSM", "LDGSTS", "LDG", "STG", "LDGDEPBAR",
           "UTMALDG", "UTMASTG", "UTMAREDG", "ATOM", "ATOMS", "ATOMG", "RED", "BAR", "WARPSYNC", "SHFL", "F2FP", "F2F", "I2F", "F2I",
           "PRMT", "LOP3", "FFMA", "FMUL", "FADD", "HFMA2", "MUFU", "IMAD", "IADD3", "LEA", "SHF", "BRA", "CALL", "LDC", "REDUX",
           "IDP", "HADD2", "HMUL2", "VIADD", "VOTE", "MATCH", "CREDUX", "FRND", "R2UR", "UMOV", "USHF", "ULOP3", "LDGSTS", "DEPBAR", "ELECT", "FENCE", "ERRBAR", "CCTL")


def parse_sass(path: str) -> dict:
    funcs: dict[str, dict] = {}
    cur = None
    for line in open(path, errors="replace"):
        m = FUNC.match(line)
        if m:
            name = m.group(1)
            cur = None if name in funcs else funcs.setdefault(name, {"counts": Counter(), "mma": Counter(), "ninstr": 0})
            continue
        if cur is None:
            continue
        m = INSTR.match(line)
        if not m:
            continue
        op = m.group(2)
        base = op.split(".")[0]
        cur["ninstr"] += 1
        if base in TRACKED:
            cur["counts"][base] += 1
        if base in ("HMMA", "IMMA", "QMMA", "OMMA", "DMMA", "BMMA", "LDSM", "UTMALDG", "ATOMG", "LDGSTS"):
            cur["mma"][op] += 1
    return funcs


def parse_res(path: str) -> dict:
    out, cur = {}, None
    for line in open(path, errors="replace"):
        m = RES.match(line)
        if m:
            cur = m.group(1)
            continue
        if cur:
            v = RESV.search(line)
            if v:
                reg, stack, shared, local = map(int, v.groups())
                o = out.setdefault(cur, {"reg": 0, "stack": 0, "shared": 0, "local": 0})
                for k, x in zip(("reg", "stack", "shared", "local"), (reg, stack, shared, local)):
                    o[k] = max(o[k], x)
                cur = None
    return out


def main(argv: list[str]) -> int:
    sass, res, out = argv
    f, r = parse_sass(sass), parse_res(res)
    doc = {"functions": {}}
    for name, d in f.items():
        doc["functions"][name] = {"counts": dict(d["counts"]), "mma": dict(d["mma"]), "ninstr": d["ninstr"], **r.get(name, {"reg": -1, "stack": -1, "shared": -1, "local": -1})}
    json.dump(doc, open(out, "w"))
    print(f"{len(f)} functions with SASS, {len(r)} with resource usage")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

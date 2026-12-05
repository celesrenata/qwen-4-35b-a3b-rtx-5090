#!/usr/bin/env python3
"""Compare two BASALTMF (v2) packs section by section (CPU only; reads the 64 KiB header and, with --verify, streams sections).
  pack_equiv.py table PACK                     print the section table (name, offset, bytes, stored sha256 prefix)
  pack_equiv.py compare A B [--sections ...] [--verify]
Default sections are the ones that carry the expert tensor bytes and their scales/layout: experts, experts.layout, mtp/experts.
Equality is by stored table hash and size; --verify also recomputes sha256 of the bytes in both files (a table that lies is caught).
Exit 0 only if every compared section is present in both and equal."""
import argparse
import hashlib
import struct
import sys

HEADER = struct.Struct("<8sIIQ40s")
ENTRY = struct.Struct("<64sQQ32s16s")
HEADER_BYTES = 64 << 10
MAGIC = b"BASALTMF"
EXPERT_SECTIONS = ("experts", "experts.layout", "mtp/experts")
CHUNK = 64 << 20


def read_table(path):
    with open(path, "rb") as f:
        raw = f.read(HEADER_BYTES)
    if len(raw) < HEADER.size:
        raise ValueError(f"{path}: shorter than the header")
    magic, version, n, _total, _ = HEADER.unpack_from(raw)
    if magic != MAGIC:
        raise ValueError(f"{path}: bad magic {magic!r}")
    if version != 2:
        raise ValueError(f"{path}: version {version}, expected 2")
    if HEADER.size + n * ENTRY.size > len(raw):
        raise ValueError(f"{path}: section table of {n} entries does not fit the header")
    table = {}
    for i in range(n):
        name, off, size, sha, _ = ENTRY.unpack_from(raw, HEADER.size + i * ENTRY.size)
        table[name.rstrip(b"\0").decode()] = {"offset": off, "bytes": size, "sha256": sha.hex()}
    return table


def section_sha256(path, entry):
    h = hashlib.sha256()
    left = entry["bytes"]
    with open(path, "rb") as f:
        f.seek(entry["offset"])
        while left:
            b = f.read(min(CHUNK, left))
            if not b:
                raise ValueError(f"{path}: section ends early")
            h.update(b)
            left -= len(b)
    return h.hexdigest()


def compare(path_a, path_b, sections=EXPERT_SECTIONS, verify=False):
    """Returns (ok, rows); a row is (section, verdict), verdict one of equal, differs-size, differs-hash,
    missing-in-A, missing-in-B, stored-hash-mismatch."""
    ta, tb = read_table(path_a), read_table(path_b)
    rows = []
    for s in sections:
        if s not in ta or s not in tb:
            rows.append((s, "missing-in-A" if s not in ta else "missing-in-B"))
            continue
        a, b = ta[s], tb[s]
        if a["bytes"] != b["bytes"]:
            rows.append((s, "differs-size"))
        elif a["sha256"] != b["sha256"]:
            rows.append((s, "differs-hash"))
        elif verify and (section_sha256(path_a, a) != a["sha256"] or section_sha256(path_b, b) != b["sha256"]):
            rows.append((s, "stored-hash-mismatch"))
        else:
            rows.append((s, "equal"))
    return all(v == "equal" for _, v in rows), rows


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("table")
    t.add_argument("pack")
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    c.add_argument("--sections", nargs="+", default=list(EXPERT_SECTIONS))
    c.add_argument("--verify", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "table":
        for k, e in read_table(a.pack).items():
            print(f"{k}\t{e['offset']}\t{e['bytes']}\t{e['sha256'][:12]}")
        return 0
    ok, rows = compare(a.a, a.b, a.sections, a.verify)
    for s, v in rows:
        print(f"{s}\t{v}")
    print("pack_equiv:", "EQUAL" if ok else "NOT EQUAL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""Compare two BASALTMF (v2) packs section by section (CPU only; reads the 64 KiB header and, with --verify, streams sections).
  pack_equiv.py table PACK                     print the section table (name, offset, bytes, stored sha256 prefix)
  pack_equiv.py compare A B [--sections ...] [--verify]
  pack_equiv.py target-equiv A B [--verify] [--json OUT]   B is A plus the `dflash2` section (FEAT-003)
Default sections are the ones that carry the expert tensor bytes and their scales/layout: experts, experts.layout, mtp/experts.
Equality is by stored table hash and size; --verify also recomputes sha256 of the bytes in both files (a table that lies is caught).
Exit 0 only if every compared section is present in both and equal.
target-equiv: every section of either pack other than `dflash2` and `meta` is present in both with equal size and table hash
(--verify recomputes the bytes of both), `dflash2` is absent in A and present in B, and the `meta` JSON differs only by the
added `dflash2` key (the converter also appends one `sources` record, allowed as a list extension and reported). Section
offsets and the file-size field of the header are reported as info only (an in-place append moves no section, but equality
is by content). Exit 0 only then."""
import argparse
import hashlib
import json
import os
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


DFLASH2 = "dflash2"
META = "meta"
def read_section(path, entry):
    with open(path, "rb") as f:
        f.seek(entry["offset"])
        return f.read(entry["bytes"])
def meta_diff(a, b, allow_added=(DFLASH2,), allow_extend=("sources",)):
    """Differences between two meta dicts as (key, verdict). verdict: added-allowed, extended-allowed, added, removed, changed.
    Only top-level keys are compared; a key in allow_added may exist only in B; a key in allow_extend may be A's list with
    items appended in B."""
    rows = []
    for k in sorted(set(a) | set(b)):
        if k in a and k in b:
            if a[k] == b[k]:
                continue
            if k in allow_extend and isinstance(a[k], list) and isinstance(b[k], list) and b[k][:len(a[k])] == a[k]:
                rows.append((k, "extended-allowed"))
            else:
                rows.append((k, "changed"))
        elif k in b:
            rows.append((k, "added-allowed" if k in allow_added else "added"))
        else:
            rows.append((k, "removed"))
    return rows
def target_equiv(path_a, path_b, verify=False):
    """Returns (ok, report). report: sections {name: verdict}, meta {key: verdict}, info {moved sections, file bytes}."""
    ta, tb = read_table(path_a), read_table(path_b)
    sections, moved = {}, []
    for s in sorted((set(ta) | set(tb)) - {DFLASH2, META}):
        if s not in ta or s not in tb:
            sections[s] = "missing-in-A" if s not in ta else "missing-in-B"
            continue
        a, b = ta[s], tb[s]
        if a["bytes"] != b["bytes"]:
            sections[s] = "differs-size"
        elif a["sha256"] != b["sha256"]:
            sections[s] = "differs-hash"
        elif verify and (section_sha256(path_a, a) != a["sha256"] or section_sha256(path_b, b) != b["sha256"]):
            sections[s] = "stored-hash-mismatch"
        else:
            sections[s] = "equal"
            if a["offset"] != b["offset"]:
                moved.append(s)
    if DFLASH2 in ta:
        sections[DFLASH2] = "present-in-A"
    elif DFLASH2 not in tb:
        sections[DFLASH2] = "missing-in-B"
    elif verify and section_sha256(path_b, tb[DFLASH2]) != tb[DFLASH2]["sha256"]:
        sections[DFLASH2] = "stored-hash-mismatch"
    else:
        sections[DFLASH2] = "added"
    meta = {}
    if META not in ta or META not in tb:
        meta["<section>"] = "missing-in-A" if META not in ta else "missing-in-B"
    else:
        raw = []
        for p, t in ((path_a, ta), (path_b, tb)):
            data = read_section(p, t[META])
            if verify and hashlib.sha256(data).hexdigest() != t[META]["sha256"]:
                meta["<section>"] = "stored-hash-mismatch"
            raw.append(json.loads(data))
        for k, v in meta_diff(*raw):
            meta[k] = v
        if DFLASH2 not in raw[1] and "<section>" not in meta:
            meta["<section>"] = "meta.dflash2-absent-in-B"
    ok = (all(v == "equal" for k, v in sections.items() if k != DFLASH2) and sections[DFLASH2] == "added"
          and all(v in ("added-allowed", "extended-allowed") for v in meta.values()) and DFLASH2 in meta)
    info = {"moved_sections": moved, "file_bytes": [os.path.getsize(path_a), os.path.getsize(path_b)]}
    return ok, {"sections": sections, "meta": meta, "info": info}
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
    te = sub.add_parser("target-equiv")
    te.add_argument("a")
    te.add_argument("b")
    te.add_argument("--verify", action="store_true")
    te.add_argument("--json", metavar="OUT")
    a = ap.parse_args(argv)
    if a.cmd == "target-equiv":
        ok, rep = target_equiv(a.a, a.b, a.verify)
        for s, v in rep["sections"].items():
            print(f"{s}\t{v}")
        for k, v in rep["meta"].items():
            print(f"meta.{k}\t{v}")
        print("pack_equiv target-equiv:", "EQUAL" if ok else "NOT EQUAL")
        if a.json:
            open(a.json, "w").write(json.dumps(dict(rep, ok=ok), indent=1, sort_keys=True) + "\n")
        return 0 if ok else 1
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

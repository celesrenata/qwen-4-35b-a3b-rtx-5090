#!/usr/bin/env python3
"""MTP1207 target-side verification (CPU only, read-only, stdlib only): is the candidate pack a drafter-only change of R0?
Reads the two .basalt headers (64 KiB each: magic BASALTMF, version 2, 128-byte section entries with the section's SHA-256) and compares them section by section. Every section except
mtp/dense, mtp/experts, hc8 and meta must carry the same digest AND size (mtp/dense.index is expected equal). hc8 is the regenerated section: its entry table (BASALTH8: one entry per matrix, name, shape, offset, bytes) is compared with R0's and its bytes are compared BYTE FOR BYTE; every differing byte is
attributed to the entry it falls in. The claim "only the drafter changed" holds only when the entry tables are identical, every differing byte lies in an entry whose name is an MTP (drafter)
matrix, and none lies outside every entry; any differing target entry is listed by name.
  hc8_verify.py --base R0.basalt --new CANDIDATE.basalt [--out FILE.json]       exit 0 only when the claim holds, 1 when it does not, 2 on unreadable input
Section bytes are read with a bounded buffer; nothing is written except --out."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import re
import struct
import sys
MAGIC, HEADER_BYTES = b"BASALTMF", 64 << 10
HEADER, ENTRY = struct.Struct("<8sIIQ40s"), struct.Struct("<64sQQ32s16s")
CHANGED = ("mtp/dense", "mtp/experts", "hc8", "meta")
CHUNK = 16 << 20
def header(path: str) -> dict[str, tuple[int, int, bytes]]:
    with open(path, "rb") as f:
        head = f.read(HEADER_BYTES)
    magic, version, n, file_bytes, _ = HEADER.unpack_from(head, 0)
    if magic != MAGIC or version != 2:
        raise ValueError(f"{path}: not a version-2 .basalt model file")
    return {name.rstrip(b"\0").decode(): (off, size, digest) for name, off, size, digest, _ in (ENTRY.unpack_from(head, HEADER.size + i * ENTRY.size) for i in range(n))}
def section_sha(path: str, off: int, size: int) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        f.seek(off)
        left = size
        while left > 0:
            b = f.read(min(CHUNK, left))
            if not b:
                raise OSError(f"{path}: short read")
            h.update(b)
            left -= len(b)
    return h.hexdigest()
MTP_NAME = re.compile(r"mtp", re.I)
HC8_HEADER, HC8_ENTRY = struct.Struct("<8sII"), struct.Struct("<128sIIIIQQ")
def hc8_table(path: str, off: int, size: int) -> list[dict]:
    """The entry table of an `hc8` section (include/basalt/core/model_file.hpp Hc8Header/Hc8Entry as tools/convert/hc8.py writes it): name, rows, cols, absolute offset inside the section, bytes."""
    with open(path, "rb") as f:
        f.seek(off)
        head = f.read(HC8_HEADER.size)
        magic, version, n = HC8_HEADER.unpack(head)
        if magic != b"BASALTH8":
            raise ValueError(f"{path}: hc8 section without the BASALTH8 magic")
        raw = f.read(n * HC8_ENTRY.size)
    out = []
    for i in range(n):
        name, rows, cols, srow, _, eoff, nbytes = HC8_ENTRY.unpack_from(raw, i * HC8_ENTRY.size)
        out.append({"name": name.rstrip(b"\0").decode(), "rows": rows, "cols": cols, "offset": eoff, "bytes": nbytes})
    return out
def diff_ranges(pa: str, oa: int, pb: str, ob: int, size: int) -> tuple[int, list[list[int]]]:
    """(count of differing bytes, merged [first, last] byte ranges of the section) comparing the two sections 16 MiB at a time."""
    ranges: list[list[int]] = []
    total = 0
    with open(pa, "rb") as fa, open(pb, "rb") as fb:
        fa.seek(oa)
        fb.seek(ob)
        pos = 0
        while pos < size:
            n = min(CHUNK, size - pos)
            a, b = fa.read(n), fb.read(n)
            if len(a) != n or len(b) != n:
                raise OSError("short read")
            if a != b:
                i = 0
                while i < n:
                    if a[i] != b[i]:
                        j = i
                        while j < n and a[j] != b[j]:
                            j += 1
                        total += j - i
                        if ranges and pos + i - ranges[-1][1] <= 1:
                            ranges[-1][1] = pos + j - 1
                        else:
                            ranges.append([pos + i, pos + j - 1])
                        i = j
                    else:
                        i += 1
            pos += n
    return total, ranges
def verify(base: str, new: str) -> dict:
    A, B = header(base), header(new)
    rep: dict = {"base": base, "new": new, "section_order_equal": list(A) == list(B), "sections": {}, "claim_drafter_only": False}
    ok = rep["section_order_equal"] and set(A) == set(B)
    for n in A:
        if n not in B:
            continue
        same = A[n][1] == B[n][1] and A[n][2] == B[n][2]
        rep["sections"][n] = {"identical_by_header_digest": same, "expected_identical": n not in CHANGED, "bytes": [A[n][1], B[n][1]]}
        ok = ok and same == (n not in CHANGED)
    h = {}
    if "hc8" in A and "hc8" in B:
        (oa, sa, _), (ob, sb, _) = A["hc8"], B["hc8"]
        h["bytes"] = [sa, sb]
        ta, tb = hc8_table(base, oa, sa), hc8_table(new, ob, sb)
        h["entries"] = [len(ta), len(tb)]
        same_table = [(e["name"], e["rows"], e["cols"], e["offset"], e["bytes"]) for e in ta] == [(e["name"], e["rows"], e["cols"], e["offset"], e["bytes"]) for e in tb]
        h["entry_tables_identical"] = same_table
        if sa == sb and same_table:
            n_diff, ranges = diff_ranges(base, oa, new, ob, sa)
            per: dict[str, int] = {}
            outside = 0
            for lo, hi in ranges:
                for e in ta:
                    a0, a1 = e["offset"], e["offset"] + e["bytes"]
                    ov = max(0, min(hi + 1, a1) - max(lo, a0))
                    if ov:
                        per[e["name"]] = per.get(e["name"], 0) + ov
                outside += (hi - lo + 1)
            outside -= sum(per.values())
            target_diff = {k: v for k, v in per.items() if not MTP_NAME.search(k)}
            h.update(differing_bytes=n_diff, n_ranges=len(ranges), first_differing_offset=ranges[0][0] if ranges else None, last_differing_offset=ranges[-1][1] if ranges else None,
                     differing_entries=len(per), differing_entries_mtp=sorted(k for k in per if MTP_NAME.search(k))[:12], target_entries_that_differ=sorted(target_diff)[:12],
                     differing_bytes_outside_any_entry=outside)
            ok_h = not target_diff and outside == 0
            h["reading"] = ("hc8 differs only inside entries of the MTP drafter: every target-layer entry and the entry table are byte-identical to R0's" if ok_h and per else
                            "hc8 is byte-identical to R0's" if not per and outside == 0 else
                            "hc8 differs in target-layer entries or outside every entry: the candidate is NOT a drafter-only change")
            ok = ok and ok_h
        else:
            h["reading"] = "hc8 sizes or entry tables differ: not comparable entry by entry, no drafter-only claim"
            ok = False
    else:
        ok = False
    rep["hc8"] = h
    rep["claim_drafter_only"] = bool(ok)
    return rep
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    try:
        rep = verify(a.base, a.new)
    except (OSError, ValueError, struct.error) as e:
        print(f"hc8_verify: {e}", file=sys.stderr)
        return 2
    text = json.dumps(rep, indent=1, sort_keys=True) + "\n"
    if a.out:
        pathlib.Path(a.out).write_text(text)
    print(text, end="")
    return 0 if rep["claim_drafter_only"] else 1
if __name__ == "__main__":
    sys.exit(main())

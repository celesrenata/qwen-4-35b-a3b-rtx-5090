#!/usr/bin/env python3
"""Read-only BASALTMF v2 section table dump (header only, 64 KiB per pack) for several packs; stdlib only.
usage: pack_sections.py NAME=PATH [NAME=PATH ...] > sections.json"""
import json, struct, sys
HEADER, ENTRY = struct.Struct("<8sIIQ40s"), struct.Struct("<64sQQ32s16s")
def table(path):
    with open(path, "rb") as f:
        head = f.read(64 << 10)
    magic, version, n, fbytes, _ = HEADER.unpack_from(head, 0)
    assert magic == b"BASALTMF" and version == 2, path
    secs = {}
    for i in range(n):
        name, off, size, digest, _ = ENTRY.unpack_from(head, HEADER.size + i * ENTRY.size)
        secs[name.rstrip(b"\0").decode()] = {"offset": off, "bytes": size, "sha256": digest.hex()}
    return {"file_bytes": fbytes, "sections": secs}
print(json.dumps({a.split("=", 1)[0]: table(a.split("=", 1)[1]) for a in sys.argv[1:]}, indent=1, sort_keys=True))

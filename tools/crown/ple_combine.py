#!/usr/bin/env python3
"""CROWN: one safetensors file holding a BF16 checkpoint's n-gram table shards, for the engine's `--exp ple_file=FILE`.
The engine reads one file whose `ngram_embedding.shard_K.weight` tensors are BF16, numbered 0..N-1 and contiguous from data
offset 0; the checkpoint spreads those shards over several files. This copies the bytes of every shard, in shard order, from the
checkpoint's files (found through model.safetensors.index.json) into FILE, with names, dtypes and shapes unchanged.
  ple_combine.py CHECKPOINT_DIR FILE [--layer N]
The result is checked by tools/convert/ple_external.py FILE --pack PACK --checkpoint CHECKPOINT_DIR (layout, then rows against the
checkpoint's own bytes). Nothing in CHECKPOINT_DIR is modified; FILE is written under a partial name and renamed."""
import argparse
import json
import os
import re
import struct
import sys
from pathlib import Path
SHARD = re.compile(r"ngram_embedding\.shard_(\d+)\.weight$")
def header(path):
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        return 8 + n, json.loads(f.read(n))
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("checkpoint")
    ap.add_argument("out")
    a = ap.parse_args()
    ck = Path(a.checkpoint)
    wm = json.load(open(ck / "model.safetensors.index.json"))["weight_map"]
    names = {int(SHARD.search(k).group(1)): k for k in wm if SHARD.search(k)}
    if not names or sorted(names) != list(range(len(names))):
        print(f"ple_combine: shard numbers in the index are not 0..N-1 ({sorted(names)[:5]}...)", file=sys.stderr)
        return 1
    heads, entries, at = {}, [], 0
    for k in range(len(names)):
        f = wm[names[k]]
        if f not in heads:
            heads[f] = header(ck / f)
        e = heads[f][1][names[k]]
        if e["dtype"] != "BF16" or len(e["shape"]) != 2:
            print(f"ple_combine: {names[k]} is {e['dtype']} {e['shape']}, not a BF16 matrix", file=sys.stderr)
            return 1
        n = e["data_offsets"][1] - e["data_offsets"][0]
        if n != e["shape"][0] * e["shape"][1] * 2:
            print(f"ple_combine: {names[k]}: {n} bytes do not match shape {e['shape']}", file=sys.stderr)
            return 1
        entries.append((names[k], f, e, at))
        at += n
    if len({tuple(e["shape"][1:]) for _, _, e, _ in entries}) != 1:
        print("ple_combine: shards differ in width", file=sys.stderr)
        return 1
    head = {n: {"dtype": "BF16", "shape": e["shape"], "data_offsets": [o, o + e["data_offsets"][1] - e["data_offsets"][0]]}
            for n, _, e, o in entries}
    raw = json.dumps(head, separators=(",", ":")).encode()
    raw += b" " * (-len(raw) % 8)
    out = Path(a.out)
    tmp = out.with_name("." + out.name + ".partial")
    with open(tmp, "wb") as w:
        w.write(struct.pack("<Q", len(raw)) + raw)
        for n, f, e, o in entries:
            start = heads[f][0] + e["data_offsets"][0]
            left = e["data_offsets"][1] - e["data_offsets"][0]
            with open(ck / f, "rb") as r:
                r.seek(start)
                while left:
                    b = r.read(min(left, 64 << 20))
                    if not b:
                        print(f"ple_combine: {f} ended inside {n}", file=sys.stderr)
                        return 1
                    w.write(b)
                    left -= len(b)
        w.flush()
        os.fsync(w.fileno())
    os.rename(tmp, out)
    print(f"{len(entries)} shards, {at / (1 << 30):.3f} GiB -> {out}")
    return 0
if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Write the uniform placeholder expert profile FL-01 needs (CPU only, deterministic).

Why it exists: the pinned engine only builds its device residency table (`thits.d_res`, src/models/qwen4exp/load/decode.cpp:62
and decode/verify/lifecycle.cpp:143) when the VRAM expert tier is profile-filled, and it ships a profile only for
`qwen4exp-48x512` (cli/options.cpp `shipped_profiles`). This pack is 40 layers x 256 experts, so `--spec` without an
`--expert-profile` stops with exit 2 (upstream issue #1256, docs/UPSTREAM_STATUS.md item 2).

Format (src/core/expert_cache.cpp `write_expert_profile`, little-endian): five uint32 {version=1, n_layers, n_experts, slots,
n_ranked}, then n_ranked (uint16 layer, uint16 expert) pairs, then an int32 table of n_layers*n_experts rank-or-minus-one.
`read_expert_profile` reads only the header and the pairs; the table is written for byte-compatibility with the engine's writer.

Ranking: round-robin over layers (rank r is layer r % L, expert r // L), so any prefix of the ranking covers all layers evenly and
no layer or expert is favoured. It is a placeholder, not a measured routing profile; it changes which experts sit in the VRAM tier
and therefore speed, never which experts the router selects.

    make_expert_profile.py --layers 40 --experts 256 --out results/firstlight/expert-profile-qwen4exp-40x256.prof
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import struct
import sys


def build(n_layers: int, n_experts: int) -> bytes:
    if not (0 < n_layers <= 65535 and 0 < n_experts <= 65535):
        raise ValueError("layout does not fit the profile format")
    n = n_layers * n_experts
    pairs = [(r % n_layers, r // n_layers) for r in range(n)]
    table = [-1] * n
    for rank, (layer, expert) in enumerate(pairs):
        table[layer * n_experts + expert] = rank
    out = struct.pack("<5I", 1, n_layers, n_experts, n, n)
    out += b"".join(struct.pack("<2H", layer, expert) for layer, expert in pairs)
    out += struct.pack(f"<{n}i", *table)
    return out


def parse(blob: bytes, n_layers: int, n_experts: int) -> list[tuple[int, int]]:
    """The engine reader's checks, in Python: used by the tests and by the preflight."""
    if len(blob) < 20:
        raise ValueError("too short to hold a header")
    _version, nl, ne, slots, n_ranked = struct.unpack_from("<5I", blob, 0)
    if (nl, ne) != (n_layers, n_experts):
        raise ValueError(f"profile is {nl}x{ne}, model is {n_layers}x{n_experts}")
    if n_ranked > slots:
        raise ValueError("header claims more ranked pairs than slots")
    if len(blob) - 20 < n_ranked * 4:
        raise ValueError("ranked list is truncated")
    pairs = [struct.unpack_from("<2H", blob, 20 + 4 * i) for i in range(n_ranked)]
    for layer, expert in pairs:
        if layer >= n_layers or expert >= n_experts:
            raise ValueError(f"pair ({layer}, {expert}) is out of range")
    return pairs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--layers", type=int, default=40)
    ap.add_argument("--experts", type=int, default=256)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = pathlib.Path(a.out)
    blob = build(a.layers, a.experts)
    if out.exists():
        if out.read_bytes() != blob:
            print(f"{out} exists with different content; refusing to overwrite", file=sys.stderr)
            return 1
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(blob)
    print(f"{out} {len(blob)} bytes sha256={hashlib.sha256(blob).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

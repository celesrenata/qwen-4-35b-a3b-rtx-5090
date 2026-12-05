#!/usr/bin/env python3
"""Closure manifests of staged engines (the format of results/wildfire/closure/*-closure-manifest.txt, one line per store path of the closure:
`<narHash> <narSize> <store path>`, sorted by narHash then path). CPU only; reads JSON, runs nothing.
  closure_manifest.py write  < nix-path-info-json > MANIFEST    `nix path-info -r --json OUT` on the builder (gremlin-1 is a compile host: read-only query)
  closure_manifest.py check MANIFEST < nix-path-info-json         exit 0 when the manifest equals the JSON (the same paths, NAR hashes and sizes), 1 otherwise
Staging use: run `write` against the builder, commit the manifest, copy the closure to esnixi's store (`nix copy`), run `nix path-info -r --json OUT` there and
`check` it against the committed manifest: equal NAR hashes on both stores are the identity proof the owner request names."""
from __future__ import annotations
import json
import sys


def lines_from_json(doc) -> list[str]:
    """Manifest lines from `nix path-info --json` output (nix 2.18+ object keyed by store path, or the older list of objects with a `path` field)."""
    items = doc.items() if isinstance(doc, dict) else [(e["path"], e) for e in doc]
    rows = []
    for path, info in items:
        if not info or "narHash" not in info or "narSize" not in info:
            raise ValueError(f"{path}: no narHash/narSize (is the path valid in this store?)")
        rows.append((info["narHash"], int(info["narSize"]), path))
    if not rows:
        raise ValueError("empty closure")
    return [f"{h} {n} {p}" for h, n, p in sorted(rows, key=lambda r: (r[0], r[2]))]


def parse_manifest(text: str) -> dict[str, tuple[str, int]]:
    out = {}
    for ln in text.splitlines():
        if not ln.strip():
            continue
        h, n, p = ln.split(" ", 2)
        out[p] = (h, int(n))
    return out


def diff(manifest_text: str, doc) -> list[str]:
    want, got = parse_manifest(manifest_text), parse_manifest("\n".join(lines_from_json(doc)))
    errs = [f"missing from the store: {p}" for p in sorted(set(want) - set(got))]
    errs += [f"not in the manifest: {p}" for p in sorted(set(got) - set(want))]
    errs += [f"{p}: manifest {want[p]} store {got[p]}" for p in sorted(set(want) & set(got)) if want[p] != got[p]]
    return errs


def main(argv: list[str]) -> int:
    if argv[:1] == ["write"]:
        sys.stdout.write("\n".join(lines_from_json(json.load(sys.stdin))) + "\n")
        return 0
    if argv[:1] == ["check"] and len(argv) == 2:
        errs = diff(open(argv[1]).read(), json.load(sys.stdin))
        for e in errs:
            print(e)
        print("closure manifest equal" if not errs else f"closure manifest DIFFERS ({len(errs)})")
        return 1 if errs else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""FOXFIRE CUDA 13.5: the certified CLI table (cli_conformance.derive_table) of the CUDA 13.5 UP07-R0D engine (C5), derived on the builder that holds its store path (read-only:
`strings`/`cat` over ssh; nothing is executed). Arity comes from the pinned upstream a8c99e07 source exactly as derive_u7_cli_table.py does for U7.
  derive_cuda135_cli_table.py --host gremlin-1 --upstream-repo DIR"""
from __future__ import annotations
import argparse
import io
import json
import pathlib
import subprocess
import sys
import tarfile
import tempfile
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import cli_conformance as cc  # noqa: E402
UPSTREAM = "a8c99e072946458da9744423202cb2d3795cefa9"
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="gremlin-1")
    ap.add_argument("--upstream-repo", required=True)
    a = ap.parse_args(argv)
    e = json.loads((ROOT / "results/phoenix/cuda135/engines.json").read_text())["C5"]
    tar = subprocess.run(["git", "-C", a.upstream_repo, "archive", UPSTREAM, "src", "include"], capture_output=True, check=True).stdout
    with tempfile.TemporaryDirectory() as d:
        tarfile.open(fileobj=io.BytesIO(tar)).extractall(d, filter="data")
        arity = cc.source_arity(pathlib.Path(d))
    t = cc.derive_table("C5", {"store_path": e["store_path"], "bin_sha256": e["bin_sha256"]}, a.host, arity, arity)
    if t is None:
        print("C5: store path not on host", file=sys.stderr)
        return 1
    t["derived_from"]["arity"] = f"C++ source of the pinned upstream {UPSTREAM[:8]} (git archive src include)"
    cc.table_path("C5").write_text(json.dumps(t, indent=1, sort_keys=True) + "\n")
    print(f"C5: {len(t['engine_flags'])} engine flags, {len(t['server_flags'] or {})} server flags, binary-only {t['binary_only_unverified']}")
    return 0
if __name__ == "__main__":
    sys.exit(main())

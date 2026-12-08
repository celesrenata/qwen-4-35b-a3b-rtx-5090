#!/usr/bin/env python3
"""CONVERGENCE: the certified CLI table (cli_conformance.derive_table) of the MW, XH, BAC and GT builds, derived on the builder that holds their store paths (read-only: `strings`/`cat` over
ssh; nothing is executed). Arity comes from the pinned upstream a8c99e07 source, exactly as derive_u7_cli_table.py does for U7; a flag the candidate adds (--indexer-fp8) is listed binary-only.
  derive_breakout_cli_tables.py --host gremlin-1 --upstream-repo DIR"""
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
    ap.add_argument("--keys", default="MW,XH,BAC,GT")
    a = ap.parse_args(argv)
    engines = json.loads((ROOT / "results/phoenix/convergence/engines.json").read_text())
    tar = subprocess.run(["git", "-C", a.upstream_repo, "archive", UPSTREAM, "src", "include"], capture_output=True, check=True).stdout
    with tempfile.TemporaryDirectory() as d:
        tarfile.open(fileobj=io.BytesIO(tar)).extractall(d, filter="data")
        arity = cc.source_arity(pathlib.Path(d))
    for key in a.keys.split(","):
        e = engines[key]
        ar = dict(arity)      # none of 0008, 0051, 0052 adds an engine flag
        t = cc.derive_table(key, {"store_path": e["store_path"], "bin_sha256": e["bin_sha256"]}, a.host, ar, ar)
        if t is None:
            print(f"{key}: store path not on {a.host}", file=sys.stderr)
            return 1
        t["derived_from"]["arity"] = f"C++ source of the pinned upstream {UPSTREAM[:8]} (git archive src include); the patches of this build add no engine flag"
        cc.table_path(key).write_text(json.dumps(t, indent=1, sort_keys=True) + "\n")
        print(f"{key}: {len(t['engine_flags'])} engine flags, {len(t['server_flags'] or {})} server flags, binary-only {t['binary_only_unverified']}")
    return 0
if __name__ == "__main__":
    sys.exit(main())

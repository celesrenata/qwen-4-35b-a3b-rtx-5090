#!/usr/bin/env python3
"""PHOENIX REFORGE: derive results/wildfire/cli-options/engine-U7.json with the certified derivation (cli_conformance.derive_table), for the accepted UP07-R0D engine.
Read-only: `git archive` of the pinned upstream a8c99e07 (arity), `strings` and `cat` of the store path over ssh (nothing is executed on the host). Writes one NEW file.
  derive_u7_cli_table.py --host esnixi --upstream-repo DIR [--out FILE]"""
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
ENGINE = {"store_path": "/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0", "bin_sha256": "8ca943963fa98714222b98fc0c8e514b99b30cb58d94ea4b788dc21846991297"}
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="esnixi")
    ap.add_argument("--upstream-repo", required=True)
    ap.add_argument("--out", default=str(cc.table_path("U7")))
    a = ap.parse_args(argv)
    tar = subprocess.run(["git", "-C", a.upstream_repo, "archive", UPSTREAM, "src", "include"], capture_output=True, check=True).stdout
    with tempfile.TemporaryDirectory() as d:
        tarfile.open(fileobj=io.BytesIO(tar)).extractall(d, filter="data")
        arity = cc.source_arity(pathlib.Path(d))
    t = cc.derive_table("U7", ENGINE, a.host, arity, arity)
    if t is None:
        print("store path not on host", file=sys.stderr)
        return 1
    t["derived_from"]["arity"] = f"C++ source of the pinned upstream {UPSTREAM[:8]} (git archive src include)"
    pathlib.Path(a.out).write_text(json.dumps(t, indent=1, sort_keys=True) + "\n")
    print(f"U7: {len(t['engine_flags'])} engine flags, {len(t['server_flags'] or {})} server flags, binary-only {t['binary_only_unverified']}")
    return 0
if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""BREAKOUT: the certified CLI table (cli_conformance.derive_table) of the BATCH-A and HAWKEYE engines, derived on the builder that holds their store paths (read-only: `strings`/`cat` over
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
    ap.add_argument("--hawkeye-patch", default=str(ROOT.parent / "ascension-b" / "patches" / "basalt" / "0040-qwen4exp-indexer-fp8-up07.patch"),
                    help="the patch the HW candidate adds on U7: its added lines give the arity of the flag it introduces (--indexer-fp8)")
    a = ap.parse_args(argv)
    engines = json.loads((ROOT / "results/phoenix/breakout/engines.json").read_text())
    tar = subprocess.run(["git", "-C", a.upstream_repo, "archive", UPSTREAM, "src", "include"], capture_output=True, check=True).stdout
    with tempfile.TemporaryDirectory() as d:
        tarfile.open(fileobj=io.BytesIO(tar)).extractall(d, filter="data")
        arity = cc.source_arity(pathlib.Path(d))
    with tempfile.TemporaryDirectory() as d2:               # the candidate's own flags: arity read from the + lines of its patch with the same reader
        added = "\n".join(ln[1:] for ln in pathlib.Path(a.hawkeye_patch).read_text().splitlines() if ln.startswith("+") and not ln.startswith("+++"))
        (pathlib.Path(d2) / "src").mkdir()
        (pathlib.Path(d2) / "src" / "added.cpp").write_text(added)
        patch_arity = {k: v for k, v in cc.source_arity(pathlib.Path(d2)).items() if k not in arity}
    for key in ("BA", "HW"):
        e = engines[key]
        ar = dict(arity, **(patch_arity if key == "HW" else {}))
        t = cc.derive_table(key, {"store_path": e["store_path"], "bin_sha256": e["bin_sha256"]}, a.host, ar, ar)
        if t is None:
            print(f"{key}: store path not on {a.host}", file=sys.stderr)
            return 1
        t["derived_from"]["arity"] = f"C++ source of the pinned upstream {UPSTREAM[:8]} (git archive src include)" + (f" plus the + lines of {pathlib.Path(a.hawkeye_patch).name}: {sorted(patch_arity)}" if key == "HW" else "")
        cc.table_path(key).write_text(json.dumps(t, indent=1, sort_keys=True) + "\n")
        print(f"{key}: {len(t['engine_flags'])} engine flags, {len(t['server_flags'] or {})} server flags, binary-only {t['binary_only_unverified']}")
    return 0
if __name__ == "__main__":
    sys.exit(main())

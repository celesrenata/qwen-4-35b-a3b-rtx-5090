#!/usr/bin/env python3
"""CONVERGENCE: closure manifest of a built engine, in the format of results/phoenix/breakout/hw2-closure-manifest.txt (`narHash size path`, sorted by path), from `nix path-info -r --json` over
read-only ssh on the builder. Prints the engine's store path, bin/basalt sha256 and the manifest's own sha256.
  convergence_closure.py --host gremlin-4 --root /home/celes/gcroots-convergence2/batch-a-check --out results/phoenix/convergence/bac-closure-manifest.txt"""
import argparse
import hashlib
import json
import pathlib
import subprocess
ap = argparse.ArgumentParser()
ap.add_argument("--host", required=True)
ap.add_argument("--root", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
sh = lambda c: subprocess.run(["ssh", a.host, c], capture_output=True, text=True, check=True).stdout    # noqa: E731
store = sh(f"readlink -f {a.root}").strip()
binsha = sh(f"sha256sum {store}/bin/basalt").split()[0]
doc = json.loads(sh(f"nix path-info -r --json --json-format 1 {store} 2>/dev/null"))
lines = sorted(f"{v['narHash']} {v['narSize']} {p}" for p, v in doc.items())
text = "\n".join(lines) + "\n"
pathlib.Path(a.out).write_text(text)
print(json.dumps({"store_path": store, "bin_sha256": binsha, "closure_paths": len(lines), "manifest_sha256": hashlib.sha256(text.encode()).hexdigest()}))

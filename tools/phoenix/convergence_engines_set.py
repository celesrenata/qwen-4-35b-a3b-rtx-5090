#!/usr/bin/env python3
"""Records a built engine's identity in results/phoenix/convergence/engines.json (CPU only).
  convergence_engines_set.py KEY --label TEXT --store PATH --bin-sha256 H --drv DRV --closure results/phoenix/convergence/<key>-closure-manifest.txt"""
import argparse
import json
import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser()
ap.add_argument("key")
for f in ("label", "store", "bin-sha256", "drv", "closure"):
    ap.add_argument("--" + f, required=True)
a = ap.parse_args()
p = ROOT / "results/phoenix/convergence/engines.json"
d = json.loads(p.read_text())
d[a.key] = {"label": a.label, "bin_sha256": a.bin_sha256, "store_path": a.store, "closure_manifest": a.closure, "drv": a.drv}
p.write_text(json.dumps(d, indent=1) + "\n")
print(a.key, a.store)

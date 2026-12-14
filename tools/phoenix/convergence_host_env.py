#!/usr/bin/env python3
"""CONVERGENCE: the host campaign environment file for an isolated staging directory (CPU only): every variable the five plans declare, with the repository root replaced by the staging tree, plus the three
unsuffixed control-engine variables campaign.py requires. Prints nothing but the path written.
  convergence_host_env.py --stage /var/lib/foxfire/phoenix/convergence-v4 --out results/phoenix/convergence/host/cv-campaign.env"""
import argparse
import pathlib
import sys
import yaml
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_convergence as g  # noqa: E402
ap = argparse.ArgumentParser()
ap.add_argument("--stage", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
used: set[str] = set()
for n in range(1, 6):
    used |= set(yaml.safe_load((g.ROOT / f"recipes/foxfire/phoenix/foxfire-convergence-w{n}-v1.yaml").read_text())["variables"])
T = f"{a.stage}/tree"
with g.registered():
    hv = dict(g.gwc.HOST_VARS)
lines = [f"{v}={hv[v].replace('/var/lib/foxfire/repo', T)}" for v in sorted(used) if v in hv]
lines += ["FOXFIRE_ENGINE_BIN=/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt", "FOXFIRE_ENGINE_ROOT=/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2",
          f"FOXFIRE_CLOSURE_MANIFEST={T}/results/firstlight/closure-manifest.txt"]
pathlib.Path(a.out).write_text("\n".join(sorted(lines)) + "\n")
print(a.out, len(lines))

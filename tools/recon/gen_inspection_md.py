#!/usr/bin/env python3
"""Render results/ignition_pack/inspection.json (from inspect_pack.py) into the tables of docs/NATIVE_ARTIFACT_INSPECTION.md.
Usage: gen_inspection_md.py INSPECTION.json > tables.md   (the narrative sections of the doc are hand-written)."""
import json, sys

GIB = 2 ** 30
r = json.load(open(sys.argv[1]))
print(f"Pack `{r['pack']['filename']}`, {r['pack']['bytes']:,} bytes ({r['pack']['bytes'] / GIB:.3f} GiB). "
      f"Header: magic `{r['header']['magic']}`, version {r['header']['version']}, {r['header']['n_sections']} sections.\n")
print("| section | offset | bytes | GiB | SHA-256 (header) | recomputed |\n|---|---:|---:|---:|---|---|")
for s in r["sections"]:
    print(f"| {s['name']} | {s['offset']:,} | {s['bytes']:,} | {s['bytes'] / GIB:.4f} | `{s['sha256_stored'][:16]}…` | {s['sha256_verified']} |")
print("\n| check | status |\n|---|---|")
for k, v in r["checks"].items():
    print(f"| {k} | {v['status']} |")
print("\n| category | storage type | tensors | bytes | GiB |\n|---|---|---:|---:|---:|")
for c, d in sorted(r["tensor_categories"].items(), key=lambda kv: -sum(x["bytes"] for x in kv[1].values())):
    for t, x in sorted(d.items(), key=lambda kv: -kv[1]["bytes"]):
        print(f"| {c} | {t} | {x['count']} | {x['bytes']:,} | {x['bytes'] / GIB:.4f} |")

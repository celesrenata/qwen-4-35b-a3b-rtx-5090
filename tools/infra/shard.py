#!/usr/bin/env python3
"""Duration-balanced test sharding (longest-processing-time first).

usage: shard.py --junit DURATIONS.xml [--junit ...] --ids COLLECTED.txt --shards N --out PREFIX [--weights w1,w2,..]
  COLLECTED.txt  output of `pytest --collect-only -q` (one node id per line)
  DURATIONS.xml  junitxml from an earlier run (any host); tests unseen get the median duration
Writes PREFIX.<i> (a pytest @argsfile: one node id per line) and PREFIX.plan.json (predicted seconds per shard).
Units: a test id, except fixed-port modules (list_exclusive.py) which are atomic, so a node never needs to split them.
--weights: relative node speeds (a slower host gets a proportionally smaller share).
"""
import argparse, collections, json, pathlib, statistics, subprocess, sys
import xml.etree.ElementTree as ET

ap = argparse.ArgumentParser()
ap.add_argument("--junit", action="append", required=True)
ap.add_argument("--ids", required=True)
ap.add_argument("--shards", type=int, required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--weights")
ap.add_argument("--repo", default=".")
ap.add_argument("--no-exclusive", action="store_true", help="shards run in private pid/net namespaces, so fixed-port modules need no pinning")
ap.add_argument("--drop", help="file of test ids/module paths to leave out (comments with #)")
a = ap.parse_args()

dur = collections.defaultdict(float)
for j in a.junit:
    for tc in ET.parse(j).iter("testcase"):
        stem = tc.get("classname").split(".")
        # classname is dotted module path (+ optional Class); key on the module stem and the test name
        m = next((p for p in reversed(stem) if p.startswith("test_")), stem[-1])
        dur[(m, tc.get("name"))] = max(dur[(m, tc.get("name"))], float(tc.get("time")))
drop = [l.strip() for l in open(a.drop) if l.strip() and not l.startswith("#")] if a.drop else []
ids = [l.strip() for l in open(a.ids) if "::" in l and not any(l.strip() == x or l.startswith(x + "::") for x in drop)]
def key(i):
    f, _, rest = i.partition("::")
    return pathlib.Path(f).stem, rest.split("::")[-1]
med = statistics.median(dur.values()) if dur else 0.01
d = {i: dur.get(key(i), med) + 0.03 for i in ids}  # +0.03 s per-test overhead so near-zero tests spread over shards
excl = set() if a.no_exclusive else set(subprocess.check_output([sys.executable, str(pathlib.Path(__file__).parent / "list_exclusive.py"), a.repo], text=True).split())
units = collections.defaultdict(list)
for i in ids:
    f = i.partition("::")[0]
    units[f if f in excl else i].append(i)
weights = [float(x) for x in a.weights.split(",")] if a.weights else [1.0] * a.shards
load = [0.0] * a.shards; out = [[] for _ in range(a.shards)]
for u, members in sorted(units.items(), key=lambda kv: -sum(d[m] for m in kv[1])):
    t = sum(d[m] for m in members)
    s = min(range(a.shards), key=lambda k: (load[k] + t) / weights[k])
    load[s] += t; out[s] += members
for k in range(a.shards):
    pathlib.Path(f"{a.out}.{k}").write_text("\n".join(out[k]) + "\n")
json.dump({"shards": a.shards, "n_tests": len(ids), "predicted_serial_s": round(sum(d.values()), 1), "predicted_shard_s": [round(x, 1) for x in load],
           "n_per_shard": [len(o) for o in out]}, open(f"{a.out}.plan.json", "w"), indent=1)
print(open(f"{a.out}.plan.json").read())

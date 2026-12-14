#!/usr/bin/env python3
"""FOXFIRE BREAKOUT cell drivers: a copy of stage1_drive.py (a bound input of earlier frozen plans, unchanged) with the `add:--switch` variant operation, one file per run for the
engine stage dumps (--dump-routing/--dump-residual/--dump-mixed/--dump-final-r), and serve-regress through tools/wildfire/server_regress_breakout.py. Usage as stage1_drive.py:
  stage1_drive.py generate --cell-id ID --out DIR (--ids-file F | --ids-dir D) [--runs N] [--truncate N] [--variant NAME:OPS ...] -- ENGINE ARGV
      Runs the engine once per (ids file, variant, run). The base variant is the cell's own argv; a variant is the same argv with `set:--flag=value` / `del:--flag` operations
      (joined by `;`). Per run it writes DIR/<stem>.<variant>.r<k>.stdout/.stderr (and renames a `--diag-logits PATH` to DIR/<stem>.<variant>.r<k>.logits.bin) and finally
      DIR/runs.json: the cell id, the effective command line of every run, return codes, SHA-256 and sizes. The engine's stderr is forwarded to this process's stderr (the step
      wrapper counts its dispatch lines there). Exit: the first non-zero engine return code, else 0.
  stage1_drive.py serve-bench --cell-id ID --out DIR --workloads W --label L --items I [--variant NAME:OPS ...] -- SERVER COMMAND
      spec_bench_client.py against a fresh server per arm (base into DIR/bench.json, a variant into DIR/<variant>/bench.json); DIR/runs.json records the command lines.
  stage1_drive.py serve-regress --cell-id ID --out DIR --scenarios A,B [--base-url URL] -- SERVER COMMAND
      server_regress.py `reference` (fresh server, every request alone) into DIR/ref, then `run` against that reference into DIR/run; DIR/runs.json records both command lines.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
DUMP_FLAGS = ("--dump-routing", "--dump-residual", "--dump-mixed", "--dump-final-r")   # engine stage dumps (docs/configuration/diagnostics.md), each takes a file
def apply_ops(argv: list[str], ops: str) -> list[str]:
    """`set:--flag=value` replaces the value of --flag (or appends the pair); `del:--flag` removes the flag and its value. Operations are joined by `;`."""
    out = list(argv)
    for op in [o for o in ops.split(";") if o]:
        kind, _, rest = op.partition(":")
        if kind == "set":
            flag, _, val = rest.partition("=")
            if flag in out:
                out[out.index(flag) + 1] = val
            else:
                out += [flag, val]
        elif kind == "del":
            if rest in out:
                i = out.index(rest)
                del out[i:i + 2]
        elif kind == "add":                       # a value-less switch (BREAKOUT: --diag-fixed-experts)
            if rest not in out:
                out.append(rest)
        else:
            raise SystemExit(f"unknown variant operation {op!r}")
    return out
def with_value(argv: list[str], flag: str, value: str) -> list[str]:
    out = list(argv)
    if flag in out:
        out[out.index(flag) + 1] = value
    return out
def generate(a, engine: list[str]) -> int:
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    files = [pathlib.Path(a.ids_file)] if a.ids_file else sorted(pathlib.Path(a.ids_dir).glob("*.txt"))
    if not files:
        print("stage1_drive: no ids file", file=sys.stderr)
        return 2
    variants = [("base", "")] + [(v.split(":", 1)[0], v.split(":", 1)[1]) for v in a.variant]
    runs, rc_first = [], 0
    for f in files:
        toks = re.findall(r"-?\d+", f.read_text())
        if a.truncate:
            toks = toks[:a.truncate]
        ids_file = out / f"{f.stem}.ids.txt"
        ids_file.write_text(",".join(toks) + "\n")
        n_ids = len(toks)
        for name, ops in variants:
            for k in range(1, a.runs + 1):
                stem = f"{f.stem}.{name}.r{k}"
                argv = apply_ops(engine, ops)
                argv = with_value(argv, "--tokens-file", str(ids_file))
                if "--diag-logits" in argv:
                    argv = with_value(argv, "--diag-logits", str(out / f"{stem}.logits.bin"))
                for dump in DUMP_FLAGS:           # BREAKOUT: stage dumps get one file per run, like the logits file
                    if dump in argv:
                        argv = with_value(argv, dump, str(out / f"{stem}.{dump[2:]}.bin"))
                t0 = time.time()
                with open(out / f"{stem}.stdout", "wb") as so, open(out / f"{stem}.stderr", "wb") as se:
                    p = subprocess.Popen(argv, stdout=so, stderr=subprocess.PIPE)
                    for line in p.stderr:
                        se.write(line)
                        sys.stderr.buffer.write(line)
                        sys.stderr.buffer.flush()
                    rc = p.wait()
                runs.append({"ids": f.name, "ids_source_sha256": sha256_file(f), "ids_used": ids_file.name, "ids_used_sha256": sha256_file(ids_file), "n_ids": n_ids, "variant": name, "run": k,
                             "stem": stem, "argv": argv, "returncode": rc, "wall_s": round(time.time() - t0, 3), "stdout": f"{stem}.stdout", "stderr": f"{stem}.stderr",
                             "stdout_sha256": sha256_file(out / f"{stem}.stdout"), "stderr_sha256": sha256_file(out / f"{stem}.stderr"),
                             "logits": f"{stem}.logits.bin" if "--diag-logits" in argv else None,
                             "dumps": {d[2:]: f"{stem}.{d[2:]}.bin" for d in DUMP_FLAGS if d in argv}})
                print(json.dumps({"cell": a.cell_id, "run": stem, "returncode": rc}, sort_keys=True))
                if rc != 0 and rc_first == 0:
                    rc_first = rc
                    break
            if rc_first:
                break
        if rc_first:
            break
    doc = {"schema": "phoenix-stage1-runs-v1", "mode": "generate", "cell": a.cell_id, "out_dir": str(out), "variants": [v[0] for v in variants], "runs_per_variant": a.runs, "runs": runs}
    (out / "runs.json").write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    return rc_first
def serve_regress(a, server: list[str]) -> int:
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sr = str(ROOT / "tools" / "wildfire" / "server_regress_breakout.py")
    py = sys.executable
    ref = [py, sr, "reference", "--base-url", a.base_url, "--scenarios", a.scenarios, "--out", str(out / "ref"), "--engine-log", str(out / "ref" / "server.stderr"), "--"] + server
    run = [py, sr, "run", "--base-url", a.base_url, "--scenarios", a.scenarios, "--out", str(out / "run"), "--reference", str(out / "ref"),
           "--engine-log", str(out / "run" / "server.stderr"), "--"] + server
    rcs, cmds = {}, {}
    for name, cmd in (("reference", ref), ("run", run)):
        t0 = time.time()
        rc = subprocess.run(cmd).returncode
        rcs[name] = rc
        cmds[name] = {"argv": cmd, "returncode": rc, "wall_s": round(time.time() - t0, 3)}
        if rc != 0:
            break
    doc = {"schema": "phoenix-stage1-runs-v1", "mode": "serve-regress", "cell": a.cell_id, "out_dir": str(out), "scenarios": a.scenarios.split(","), "commands": cmds}
    (out / "runs.json").write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    return next((rc for rc in rcs.values() if rc != 0), 0)
def serve_bench(a, server: list[str]) -> int:
    """spec_bench_client.py against a fresh server per arm: the base arm (the cell's own server command) into DIR/bench.json, each variant into DIR/<variant>/bench.json."""
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    client = str(ROOT / "tools" / "wildfire" / "spec_bench_client.py")
    arms = [("base", "", out / "bench.json")] + [(v.split(":", 1)[0], v.split(":", 1)[1], out / v.split(":", 1)[0] / "bench.json") for v in a.variant]
    cmds, rc_first = {}, 0
    for name, ops, bench in arms:
        cmd = [sys.executable, client, "--base-url", a.base_url, "--workloads", a.workloads, "--arm", f"{a.cell_id.lower()}-{name}" if name != "base" else a.cell_id.lower(),
               "--label", a.label, "--items", a.items, "--out", str(bench), "--"] + apply_ops(server, ops)
        t0 = time.time()
        rc = subprocess.run(cmd).returncode
        cmds[name] = {"argv": cmd, "returncode": rc, "wall_s": round(time.time() - t0, 3), "bench": str(bench)}
        if rc != 0:
            rc_first = rc
            break
    (out / "runs.json").write_text(json.dumps({"schema": "phoenix-stage1-runs-v1", "mode": "serve-bench", "cell": a.cell_id, "out_dir": str(out), "commands": cmds}, indent=1, sort_keys=True) + "\n")
    return rc_first
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    tail = argv[argv.index("--") + 1:] if "--" in argv else []
    head = argv[:argv.index("--")] if "--" in argv else argv
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--cell-id", required=True)
    g.add_argument("--out", required=True)
    g.add_argument("--ids-file")
    g.add_argument("--ids-dir")
    g.add_argument("--runs", type=int, default=1)
    g.add_argument("--truncate", type=int, default=0)
    g.add_argument("--variant", action="append", default=[])
    s = sub.add_parser("serve-regress")
    s.add_argument("--cell-id", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--scenarios", required=True)
    s.add_argument("--base-url", default="http://127.0.0.1:18190")
    b = sub.add_parser("serve-bench")
    b.add_argument("--cell-id", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--workloads", required=True)
    b.add_argument("--label", required=True)
    b.add_argument("--items", required=True)
    b.add_argument("--base-url", default="http://127.0.0.1:18190")
    b.add_argument("--variant", action="append", default=[])
    a = ap.parse_args(head)
    if not tail:
        print("breakout_drive: the engine command goes after `--`", file=sys.stderr)
        return 2
    if a.cmd == "generate":
        if bool(a.ids_file) == bool(a.ids_dir):
            print("breakout_drive generate: exactly one of --ids-file, --ids-dir", file=sys.stderr)
            return 2
        return generate(a, tail)
    return serve_bench(a, tail) if a.cmd == "serve-bench" else serve_regress(a, tail)
if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""PHOTON result tooling (CPU only).

  analyze.py bench   OUT_DIR...          collect `PHOTON {json}` / PHOTON-STATS / PHOTON-ENV lines from session outputs -> JSON on stdout
  analyze.py compare A.f32 B.f32 [--scale S]   max abs diff, diff / scale, fraction of elements above 1e-3 * scale (two bench --dump-out files)
  analyze.py nsys    TRACE.sqlite [--match REGEX]  per-kernel launches / total ms / avg us from an nsys sqlite export
  analyze.py excess  --nvfp4-ms X --int8-ms Y --launches N --recovered-ms Z   excess latency and recovery fraction
"""
import argparse, json, re, sqlite3, struct, sys
from pathlib import Path


def cmd_bench(a):
    rows, env, stats = [], [], []
    for d in a.paths:
        for f in sorted(Path(d).rglob("*.out")) if Path(d).is_dir() else [Path(d)]:
            tag = f.parent.name + "/" + f.name
            for line in f.read_text(errors="replace").splitlines():
                if line.startswith("PHOTON "):
                    rows.append({"file": tag, **json.loads(line[7:])})
                elif line.startswith("PHOTON-STATS "):
                    stats.append({"file": tag, **json.loads(line[13:])})
                elif line.startswith("PHOTON-ENV"):
                    env.append({"file": tag, "line": line})
    json.dump({"arms": rows, "stats": stats, "env": env}, sys.stdout, indent=1)
    print()


def read_f32(p):
    import array
    b = array.array("f")
    with open(p, "rb") as f:
        b.frombytes(f.read())
    return b


def cmd_compare(a):
    x, y = read_f32(a.a), read_f32(a.b)
    if len(x) != len(y):
        sys.exit(f"length mismatch {len(x)} vs {len(y)}")
    scale = a.scale or max(abs(v) for v in x)
    mx, over = 0.0, 0
    for u, v in zip(x, y):
        d = abs(u - v)
        mx = max(mx, d)
        over += d > 1e-3 * scale
    print(json.dumps({"n": len(x), "scale": scale, "max_abs_diff": mx, "max_diff_over_scale": mx / scale,
                      "frac_over_1e-3_scale": over / len(x), "bitwise_equal": x == y}))


def cmd_nsys(a):
    c = sqlite3.connect(a.sqlite)
    q = """SELECT s.value, COUNT(*), SUM(k.end-k.start), AVG(k.end-k.start)
           FROM CUPTI_ACTIVITY_KIND_KERNEL k JOIN StringIds s ON s.id = k.demangledName GROUP BY s.value ORDER BY 3 DESC"""
    rx = re.compile(a.match) if a.match else None
    out = []
    for name, n, tot, avg in c.execute(q):
        if rx and not rx.search(name):
            continue
        out.append({"kernel": name[:160], "launches": n, "total_ms": round(tot / 1e6, 3), "avg_us": round(avg / 1e3, 2)})
    print(json.dumps(out, indent=1))


def cmd_excess(a):
    excess = a.nvfp4_ms - a.int8_ms
    print(json.dumps({"excess_ms": excess, "recovered_ms": a.recovered_ms, "recovered_fraction": a.recovered_ms / excess,
                      "meets_50pct": a.recovered_ms >= 0.5 * excess}))


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="c", required=True)
p = sub.add_parser("bench"); p.add_argument("paths", nargs="+"); p.set_defaults(f=cmd_bench)
p = sub.add_parser("compare"); p.add_argument("a"); p.add_argument("b"); p.add_argument("--scale", type=float); p.set_defaults(f=cmd_compare)
p = sub.add_parser("nsys"); p.add_argument("sqlite"); p.add_argument("--match"); p.set_defaults(f=cmd_nsys)
p = sub.add_parser("excess")
for n in ("nvfp4-ms", "int8-ms", "recovered-ms"):
    p.add_argument("--" + n, type=float, required=True)
p.add_argument("--launches", type=int, default=1); p.set_defaults(f=cmd_excess)
args = ap.parse_args(); args.f(args)

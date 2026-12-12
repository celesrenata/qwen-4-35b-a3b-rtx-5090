#!/usr/bin/env python3
"""CROWN CR-03 (#2179): compare the `bench scores` lines of two qsa_scores_parity runs (base = crown-idx kernel, new = butterfly) and grade the kernel-time gate.
  cr03_2179_bench.py base1.out new1.out [base2.out new2.out ...]   (files alternate base/new, any number of repeats)
  cr03_2179_bench.py selftest
Line format (the program's own): `bench scores N rows,  C cells, stride Sx, keys cold|warm:  U us/call, ...`. Per (cells, stride, rows, keys) the time is the median over repeats.
Gate (pre-declared): at the session stride (10x), keys cold, the geometric mean over windows of 1..8 rows of new/base is <= 0.90 at the 129K cell (132096) AND the 223K cell (228352).
Own stride and warm keys are reported, not gated. Prints a table, writes JSON to stdout's last line {"gate": bool, ...}."""
import json, re, statistics, sys, math
RE = re.compile(r"^bench scores (\d+) rows,\s+(\d+) cells, stride (\d+)x, keys (cold|warm)\s*:\s+([\d.]+) us/call")


def parse(text):
    d = {}
    for l in text.splitlines():
        m = RE.match(l)
        if m: d[(int(m.group(2)), int(m.group(3)), int(m.group(1)), m.group(4))] = float(m.group(5))
    return d


def grade(base_runs, new_runs):
    keys = set.intersection(*[set(r) for r in base_runs + new_runs]) if base_runs and new_runs else set()
    med = lambda runs, k: statistics.median(r[k] for r in runs)
    rows = {k: (med(base_runs, k), med(new_runs, k)) for k in sorted(keys)}
    geo = {}
    for ctx in sorted({k[0] for k in rows}):
        for st in (10, 1):
            for kv in ("cold", "warm"):
                rs = [rows[(ctx, st, n, kv)] for n in range(1, 9) if (ctx, st, n, kv) in rows]
                if len(rs) == 8: geo[f"{ctx}/stride{st}x/{kv}"] = round(math.exp(sum(math.log(n / b) for b, n in rs) / 8), 4)
    gated = [geo.get(f"{c}/stride10x/cold") for c in (132096, 228352)]
    gate = all(g is not None and g <= 0.90 for g in gated)
    return rows, geo, gate


def main(files):
    runs = [parse(open(f).read()) for f in files]
    base, new = runs[0::2], runs[1::2]
    if not base or len(base) != len(new) or not all(base + new): print("grader: no bench lines or unpaired files", file=sys.stderr); print(json.dumps({"gate": False, "harness_ok": False})); return 1
    rows, geo, gate = grade(base, new)
    print("ctx stride rows keys   base_us   new_us  new/base")
    for (c, s, n, kv), (b, x) in rows.items(): print(f"{c:7d} {s:3d}x {n:3d} {kv:5s} {b:8.2f} {x:8.2f}  {x / b:.3f}")
    print(json.dumps({"gate": gate, "harness_ok": True, "geomean_new_over_base": geo, "repeats": len(base)}))
    return 0


def selftest():
    t = lambda f: "\n".join(f"bench scores {n} rows, {c:6d} cells, stride {s}x, keys {kv:<5s}: {f(c, s, n, kv):7.2f} us/call, keys 1.0 MB = 5 GB/s"
                            for c in (132096, 228352) for s in (10, 1) for n in range(1, 9) for kv in ("cold", "warm"))
    b = parse(t(lambda c, s, n, kv: 100.0)); fast = parse(t(lambda c, s, n, kv: 85.0)); slow = parse(t(lambda c, s, n, kv: 95.0))
    assert grade([b, b], [fast, fast])[2] and not grade([b], [slow])[2] and abs(grade([b], [fast])[1]["132096/stride10x/cold"] - 0.85) < 1e-3
    print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["selftest"] else sys.exit(main(sys.argv[1:]))

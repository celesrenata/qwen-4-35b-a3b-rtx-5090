#!/usr/bin/env python3
"""LV-02C: verdict and decision from lv02_expert_bench JSON lines.
  lv02c_verdict.py report BENCH.jsonl [BENCH2.jsonl ...] [--mix STATS.jsonl] [--out DIR]
  lv02c_verdict.py capstat DIR [--min-records N] [--min-classes N]   the engine's capture files (BASALT_QWEN4_LV02_CAP): records by rows, exit 1 below the minimums
Control = the engine's deployed expert call (moe::gate_up_tile + down_tile, tensor-core W4A16); control_dp4a (native_expert_grouped) is reported as a reference.
BENCH lines: one per (R, kernel): us (kernels only), us_prep (with the activation preparation), gbs, rel_ref (error against the FP64 reference),
rel_ctl (against the control), num_ok (bench's own check: finite, every row written, repeatable, rel_ref <= 1.25 x control + 1e-4), ctl_sane.
Two verdicts, kept apart:
  valid     the experiment ran: every geometry has the control and every candidate, all numbers finite and positive, the control's error against the
            reference sane, every candidate repeatable.  This is what the gpuq job verdict says.
  decision  integrate | reject, from the measured times and errors only: the best candidate with num_ok at a geometry replaces the control there;
            integrate when the window-time-weighted expert time falls by at least MIN_GAIN (5 percent) including the activation preparation.
The mix (windows by engine rows) comes from a stats JSONL (--mix, field erows) when given, else uniform over the measured geometries."""
import argparse, json, math, pathlib, sys
MIN_GAIN = 0.05
NARROW_MAX = 2
CONTROL = "control_tile"   # the deployed call at this geometry; control_dp4a is a reference line, never a candidate; roofline_read is the memory floor (the unique blobs read, nothing else)
def load(paths):
    rows = []
    for p in paths:
        for line in pathlib.Path(p).read_text().splitlines():
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows
def by_geometry(rows):
    g = {}
    for r in rows:
        g.setdefault(r["R"], {})[r["kernel"]] = r
    return dict(sorted(g.items()))
def mix_weights(stats_path, geoms):
    """window share per measured R: each window's engine rows go to the nearest measured R (log distance)."""
    ks = sorted(geoms)
    if not stats_path:
        return {R: 1.0 / len(ks) for R in ks}
    cnt = {R: 0 for R in ks}
    n = 0
    for line in pathlib.Path(stats_path).read_text().splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        rows = r.get("erows") or 0
        if rows < 1:
            continue
        R = min(ks, key=lambda k: abs(math.log(k) - math.log(rows)))
        cnt[R] += 1
        n += 1
    if n == 0:
        return {R: 1.0 / len(ks) for R in ks}
    return {R: cnt[R] / n for R in ks}
def validate(geoms, kernels):
    why = []
    for R, ks in geoms.items():
        for k in kernels:
            if k not in ks:
                why.append(f"R={R}: no line for {k}")
        for k, r in ks.items():
            for f in ("us", "us_prep", "gbs"):
                v = r.get(f)
                if not (isinstance(v, (int, float)) and math.isfinite(v) and v > 0):
                    why.append(f"R={R} {k}: {f}={v!r} is not a positive number")
            if not r.get("finite", 0):
                why.append(f"R={R} {k}: non-finite output")
            if not r.get("ctl_sane", 0):
                why.append(f"R={R} {k}: the control's own error against the reference is not sane (reference or layout wrong)")
    if not geoms:
        why.append("no bench lines")
    return why
def decide(geoms, mix, kernels):
    cands = [k for k in kernels if not k.startswith(("control_", "roofline_"))]
    out = {"per_geometry": {}, "kernels": {}}
    tot_ctl = tot_best = tot_best_noprep = 0.0
    for R, ks in geoms.items():
        c = ks[CONTROL]["us"]
        ok = [k for k in cands if ks[k].get("num_ok")]
        best = min(ok, key=lambda k: ks[k]["us_prep"], default=None)
        t_best = min(c, ks[best]["us_prep"]) if best else c
        w = mix[R]
        tot_ctl += w * c
        tot_best += w * (ks[best]["us_prep"] if best and ks[best]["us_prep"] < c else c)
        bnp = min(ok, key=lambda k: ks[k]["us"], default=None)
        tot_best_noprep += w * (ks[bnp]["us"] if bnp and ks[bnp]["us"] < c else c)
        out["per_geometry"][R] = {"control_us": c, "best_ok": best, "best_us_prep": ks[best]["us_prep"] if best else None,
                                  "speedup_prep": c / ks[best]["us_prep"] if best else None, "weight": w}
    for k in cands:
        if all(ks[k].get("num_ok") for ks in geoms.values()):
            t = sum(mix[R] * ks[k]["us_prep"] for R, ks in geoms.items()); tc = sum(mix[R] * ks[CONTROL]["us"] for R, ks in geoms.items())
            out["kernels"][k] = {"weighted_us_prep": t, "weighted_control_us": tc, "ratio": t / tc}
    gain = 1.0 - tot_best / tot_ctl if tot_ctl > 0 else 0.0
    gain_np = 1.0 - tot_best_noprep / tot_ctl if tot_ctl > 0 else 0.0
    out.update({"weighted_control_us": tot_ctl, "weighted_best_us_prep": tot_best, "gain_prep": gain, "gain_if_prep_were_free": gain_np,
                "min_gain": MIN_GAIN, "decision": "integrate" if gain >= MIN_GAIN else "reject"})
    return out
def table(geoms, kernels):
    L = ["| R | kernel | us | us +prep | GB/s | err vs ref | err vs control | numerics |", "|---|---|---|---|---|---|---|---|"]
    for R, ks in geoms.items():
        for k in kernels:
            r = ks.get(k)
            if r is None:
                continue
            L.append(f"| {R} | {k} | {r['us']:.1f} | {r['us_prep']:.1f} | {r['gbs']:.0f} | {r['rel_ref']:.2e} | {r.get('rel_ctl', 0):.2e} | {'ok' if r.get('num_ok') else 'WORSE'} |")
    return "\n".join(L)
def capstat(d, min_records, min_classes, k=8, n_embd=2048):
    """records by window rows from cap-L<layer>.bin (header: magic, layer, n_tok, k, n_embd; ids; rows); checks sizes and values, not the content."""
    import struct
    by, bad, n = {}, [], 0
    for f in sorted(pathlib.Path(d).glob("cap-L*.bin")):
        b = f.read_bytes(); o = 0
        while o + 20 <= len(b):
            magic, layer, nt, kk, ne = struct.unpack_from("<Iiiii", b, o)
            size = 20 + 4 * nt * kk + 4 * nt * ne
            if magic != 0x4332564C or nt < 1 or nt > 64 or kk != k or ne != n_embd or o + size > len(b):
                bad.append(f"{f.name}@{o}: bad header or truncated"); break
            ids = struct.unpack_from(f"<{nt * kk}i", b, o + 20)
            if min(ids) < 0 or max(ids) >= 256:
                bad.append(f"{f.name}@{o}: expert id out of range")
            by[nt] = by.get(nt, 0) + 1; n += 1; o += size
    why = list(bad)
    if n < min_records: why.append(f"{n} records < {min_records}")
    if len(by) < min_classes: why.append(f"{len(by)} row classes < {min_classes}")
    if sum(c for r, c in by.items() if r <= NARROW_MAX) < 3: why.append("fewer than 3 narrow (R <= 2) windows")
    if sum(c for r, c in by.items() if r >= 6) < 20: why.append("fewer than 20 wide (R >= 6) windows")
    print(json.dumps({"records": n, "by_rows": dict(sorted(by.items())), "problems": why}))
    return 1 if why else 0
def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="c", required=True)
    q = sub.add_parser("capstat"); q.add_argument("dir"); q.add_argument("--min-records", type=int, default=40); q.add_argument("--min-classes", type=int, default=6)
    p = sub.add_parser("report"); p.add_argument("bench", nargs="+"); p.add_argument("--mix"); p.add_argument("--out")
    a = ap.parse_args()
    if a.c == "capstat":
        return capstat(a.dir, a.min_records, a.min_classes)
    rows = load(a.bench)
    geoms = by_geometry(rows)
    kernels = sorted({r["kernel"] for r in rows}, key=lambda k: (k != CONTROL, k))
    bad = validate(geoms, kernels) if CONTROL in kernels else ["no control lines"]
    res = {"valid": not bad, "why_invalid": bad, "modes": sorted({r.get("mode", "") for r in rows}), "geometries": sorted(geoms)}
    if not bad:
        res["decision"] = decide(geoms, mix_weights(a.mix, geoms), kernels)
    md = table(geoms, kernels) if not bad or geoms else ""
    print(md)
    print(json.dumps({k: v for k, v in res.items() if k != "decision"}, indent=1))
    if "decision" in res:
        d = res["decision"]
        print(f"decision: {d['decision']}  weighted expert time {d['weighted_control_us']:.1f} -> {d['weighted_best_us_prep']:.1f} us/call (gain {100 * d['gain_prep']:.1f}%, "
              f"{100 * d['gain_if_prep_were_free']:.1f}% if the activation preparation were free; threshold {100 * MIN_GAIN:.0f}%)")
    if a.out:
        o = pathlib.Path(a.out); o.mkdir(parents=True, exist_ok=True)
        (o / "table.md").write_text(md + "\n"); (o / "decision.json").write_text(json.dumps(res, indent=1))
    return 0 if res["valid"] else 1
if __name__ == "__main__":
    sys.exit(main())

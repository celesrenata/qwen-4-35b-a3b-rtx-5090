#!/usr/bin/env python3
"""Scoring for R0M-KV gate V2 (docs/phoenix/R0MKV_GATE_V2.md). Pure stdlib. Implements exactly the frozen metrics.
Sign convention: dNLL = NLL_R0MKV(token) - NLL_R0(token); POSITIVE = candidate worse. KLD = KL(P_R0 || P_R0MKV).
Library:  likelihood_report(positions, ...), symmetric_report(r0_gen, kv_gen), paired_report(a, b, c, d, n_required), stratified_sample(...)
CLI:      score_v2.py likelihood METRICS.json [--out F]      positions: [{cluster, category, kld, dnll, flip, margin, mass, ...}]
          score_v2.py paired --abcd A B C D --n-required N      tool-calling / coding paired noninferiority
          score_v2.py --verify-freeze                           gate blob hash vs results/revised/freeze.txt
          score_v2.py --selftest"""
import argparse, json, math, pathlib, random, subprocess, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from r0mkv_stats import margin_buckets, newcombe_paired, mcnemar_exact  # noqa: E402  (frozen helpers, copied unchanged)
SEED, N_BOOT, Z95 = 1234, 10000, 1.6448536269514722   # one-sided 95%
T_KLD, T_KLD_CAT, T_DNLL, T_SYM, T_FLIP, MARGIN = 0.04, 0.06, 0.01, 0.01, 0.10, -0.05
MIN_POS_CAT = 1000
def cluster_stats(positions, key):
    """-> {cluster: (sum, count)} of position-level values."""
    c = {}
    for p in positions:
        s, n = c.get(p["cluster"], (0.0, 0)); c[p["cluster"]] = (s + float(p[key]), n + 1)
    return c
def boot(cl, weighting="position", n_boot=N_BOOT, seed=SEED):
    """Cluster bootstrap of the mean. weighting 'position': ratio estimator sum/count over resampled clusters (every position equal);
    'cluster': mean of cluster means (every cluster equal). Returns dict(mean, lo95, hi95) with one-sided 95% bounds
    (lo95 = 5th percentile, hi95 = 95th percentile) and the two-sided 95% interval (ci_lo = 2.5th, ci_hi = 97.5th)."""
    names = sorted(cl); k = len(names)
    sums, cnts = [cl[n][0] for n in names], [cl[n][1] for n in names]
    means = [s / c for s, c in zip(sums, cnts)]
    point = sum(sums) / sum(cnts) if weighting == "position" else sum(means) / k
    rng = random.Random(seed); st = []
    for _ in range(n_boot):
        idx = [rng.randrange(k) for _ in range(k)]
        st.append(sum(sums[i] for i in idx) / sum(cnts[i] for i in idx) if weighting == "position" else sum(means[i] for i in idx) / k)
    st.sort(); q = lambda p: st[min(n_boot - 1, max(0, int(p * n_boot)))]
    return dict(mean=point, lo95=q(0.05), hi95=q(0.95), ci_lo=q(0.025), ci_hi=q(0.975), n_clusters=k, n_positions=sum(cnts), seed=seed, n_boot=n_boot, weighting=weighting)
def verdict_upper(b, threshold, min_positions=None):
    """Metric must be <= threshold. PASS: one-sided 95% upper bound <= threshold. FAIL: point estimate > threshold or the one-sided lower
    bound > threshold. Otherwise PROVISIONAL. Fewer than min_positions positions: at best PROVISIONAL."""
    if b["mean"] > threshold or b["lo95"] > threshold: return "FAIL"
    if b["hi95"] <= threshold and (min_positions is None or b["n_positions"] >= min_positions): return "PASS"
    return "PROVISIONAL"
def likelihood_report(positions, categories=None):
    """Primary independent-text analysis. positions: list of dicts with cluster (document/task id), category, kld, dnll, flip(bool), margin, mass."""
    out = {"sign": "dNLL = NLL_R0MKV - NLL_R0, positive = candidate worse", "primary_weighting": "position", "n_positions": len(positions)}
    cats = sorted({p["category"] for p in positions}) if categories is None else categories
    for key, thr, name in (("kld", T_KLD, "mean_kld"), ("dnll", T_DNLL, "mean_dnll"), ("flipf", T_FLIP, "top1_disagreement")):
        pos = [dict(p, flipf=1.0 if p["flip"] else 0.0) for p in positions]
        cl = cluster_stats(pos, key)
        prim = boot(cl, "position"); macro = boot(cl, "cluster")
        out[name] = dict(primary=prim, cluster_equal_weight=macro, threshold=thr, verdict=verdict_upper(prim, thr),
                         verdict_cluster_equal_weight=verdict_upper(macro, thr))
    out["kld_by_category"] = {}
    for c in cats:
        pc = [p for p in positions if p["category"] == c]
        b = boot(cluster_stats(pc, "kld"), "position")
        out["kld_by_category"][c] = dict(boot=b, threshold=T_KLD_CAT, verdict=verdict_upper(b, T_KLD_CAT, MIN_POS_CAT))
    out["margin_buckets"] = {k: dict(n=n, flips=f, flip_rate=(f / n if n else None)) for k, (n, f) in margin_buckets(positions, edges=(0.1, 0.25, 0.5, 1.0, 2.0)).items()}
    out["flips_margin_ge_1"] = [dict(cluster=p["cluster"], category=p["category"], margin=p["margin"], pos=p.get("pos")) for p in positions if p["flip"] and p["margin"] >= 1.0]
    srt = sorted(positions, key=lambda p: -abs(p["dnll"]))
    out["extreme_dnll"] = dict(top20=[dict(cluster=p["cluster"], pos=p.get("pos"), dnll=p["dnll"]) for p in srt[:20]], n_abs_ge_3=sum(abs(p["dnll"]) >= 3 for p in positions))
    ms = sorted(p["mass"] for p in positions)
    out["covered_mass"] = dict(mean=sum(ms) / len(ms), p5=ms[int(0.05 * (len(ms) - 1))], n_below_0_9=sum(m < 0.9 for m in ms))
    verdicts = [out[k]["verdict"] for k in ("mean_kld", "mean_dnll", "top1_disagreement")] + [v["verdict"] for v in out["kld_by_category"].values()]
    out["verdict"] = "FAIL" if "FAIL" in verdicts else "PROVISIONAL" if "PROVISIONAL" in verdicts else "PASS"
    out["weighting_disagreement"] = [k for k in ("mean_kld", "mean_dnll", "top1_disagreement") if out[k]["verdict"] != out[k]["verdict_cluster_equal_weight"]]
    if out["weighting_disagreement"] and out["verdict"] == "PASS": out["verdict"] = "PROVISIONAL"   # gate section 3: cluster-equal result differs -> capped
    return out
def symmetric_report(r0_gen, kv_gen):
    """Secondary diagnostic. r0_gen / kv_gen: positions on R0-generated / R0M-KV-generated continuations (cluster = task id, dnll as above).
    Per task: symmetric dNLL = 0.5 * (mean dNLL on the R0-generated continuation + mean dNLL on the R0M-KV-generated one); tasks equal weight."""
    a, b = cluster_stats(r0_gen, "dnll"), cluster_stats(kv_gen, "dnll")
    tasks = sorted(set(a) & set(b))
    cl = {t: (0.5 * (a[t][0] / a[t][1] + b[t][0] / b[t][1]), 1) for t in tasks}
    bb = boot(cl, "cluster")
    return dict(sign="positive = candidate worse", per_task="0.5*(mean dNLL on R0-gen + mean dNLL on R0MKV-gen)", boot=bb, threshold=T_SYM, verdict=verdict_upper(bb, T_SYM), diagnostic_only=True,
                r0_generated=boot(a, "position"), r0mkv_generated=boot(b, "position"))
def paired_report(a, b, c, d, n_required, margin=MARGIN):
    """Paired noninferiority. a both pass, b reference-only pass, c candidate-only pass, d both fail. Candidate-only and reference-only successes count
    equally: diff = (c - b) / n. Lower one-sided 95% bound by Newcombe (method 10, z = 1.645). PASS needs lower >= margin AND n >= n_required.
    FAIL if the point estimate < margin or the one-sided upper bound < margin. Otherwise PROVISIONAL."""
    n = a + b + c + d
    diff, lo, hi = newcombe_paired(a, b, c, d, Z95)
    if diff < margin or hi < margin: v = "FAIL"
    elif lo >= margin and n >= n_required: v = "PASS"
    else: v = "PROVISIONAL"
    return dict(n=n, n_required=n_required, a_both=a, b_ref_only=b, c_cand_only=c, d_neither=d, diff=diff, lower95_onesided=lo, upper95_onesided=hi, margin=margin,
                discordance=(b + c) / n if n else None, mcnemar_exact_p=mcnemar_exact(b, c), verdict=v, short_of_power=n < n_required)
def overall_verdict(likelihood, symmetric, tool, coding, invariants):
    """Gate section 10. likelihood/symmetric/tool/coding: report dicts; invariants: {name: 'PASS'|'FAIL'|'PROVISIONAL'}."""
    parts = [likelihood["verdict"], tool["verdict"], coding["verdict"]] + list(invariants.values())
    if "FAIL" in parts or symmetric["verdict"] == "FAIL": return "FAIL"
    return "PASS" if all(p == "PASS" for p in parts) else "PROVISIONAL"
def stratified_sample(positions, per_category=200, seed=SEED):
    """Representative full-vocabulary subset: per category, stratified by reference-margin bucket, fixed seed. Plus every |dNLL| >= 3 or margin >= 1 flip."""
    rng = random.Random(seed); keep = {}
    edges = (0.1, 0.25, 0.5, 1.0, 2.0)
    bucket = lambda m: sum(m >= e for e in edges)
    for cat in sorted({p["category"] for p in positions}):
        pc = [(i, p) for i, p in enumerate(positions) if p["category"] == cat]
        by = {}
        for i, p in pc: by.setdefault(bucket(p["margin"]), []).append(i)
        quota = max(1, per_category // len(by))
        for bk in sorted(by):
            idx = by[bk][:]; rng.shuffle(idx)
            for i in idx[:quota]: keep[i] = "stratified"
    for i, p in enumerate(positions):
        if abs(p["dnll"]) >= 3 or (p["flip"] and p["margin"] >= 1): keep[i] = "outlier"
    return sorted(keep.items())
def verify_freeze():
    f = HERE.parent / "freeze.txt"
    d = dict(l.split("=", 1) for l in f.read_text().splitlines() if "=" in l)
    repo = HERE.parents[2]
    blob = subprocess.run(["git", "-C", str(repo), "rev-parse", f"{d['commit']}:docs/phoenix/R0MKV_GATE_V2.md"], capture_output=True, text=True, check=True).stdout.strip()
    wt = subprocess.run(["git", "-C", str(repo), "hash-object", "docs/phoenix/R0MKV_GATE_V2.md"], capture_output=True, text=True, check=True).stdout.strip()
    ok = blob == d["blob"] == wt
    print(f"freeze commit {d['commit']} blob {d['blob']} frozen-blob {blob} worktree {wt}: {'OK' if ok else 'MISMATCH'}")
    return 0 if ok else 1
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", nargs="?", choices=["likelihood", "paired"]); ap.add_argument("metrics", nargs="?")
    ap.add_argument("--abcd", nargs=4, type=int); ap.add_argument("--n-required", type=int, default=0); ap.add_argument("--out")
    ap.add_argument("--verify-freeze", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.verify_freeze: return verify_freeze()
    if a.selftest:
        import subprocess as sp; return sp.call([sys.executable, "-m", "pytest", "-q", str(HERE.parents[2] / "tests/revised/test_score_v2.py")])
    res = likelihood_report(json.loads(pathlib.Path(a.metrics).read_text())) if a.cmd == "likelihood" else paired_report(*a.abcd, a.n_required)
    s = json.dumps(res, indent=1)
    if a.out: pathlib.Path(a.out).write_text(s + "\n")
    else: print(s)
    return 0
if __name__ == "__main__":
    sys.exit(main())

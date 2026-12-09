#!/usr/bin/env python3
"""Sample-size calculation for the paired noninferiority tests of gate V2 (pure stdlib).
Design: H0: d <= -m (candidate worse by at least m), H1: d = 0, m = 0.05, one-sided alpha 0.05, power 0.80.
d = P(cand pass) - P(ref pass) on the same task; p_d = P(discordant). Var(paired difference) = p_d - d^2.
n = (z_a + z_b)^2 * p_d / m^2 at d = 0 (the primary figure). p_d is the one-sided 80% Clopper-Pearson upper bound
of the discordance observed in the failed gate (coding 2/30, toolcall 18/315): a conservative planning value.
Usage: power.py [--out results/revised/power.json] [--sim-reps 2000]"""
import argparse, json, math, pathlib, random, sys
from statistics import NormalDist
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from r0mkv_stats import newcombe_paired

M, ALPHA, POWER, FLOOR_CODING = 0.05, 0.05, 0.80, 300
ND = NormalDist()

def n_paired(p_d, m=M, alpha=ALPHA, power=POWER, d=0.0):
    """Pairs needed for lower bound of d >= -m with the given power at true difference d.
    Uses variance p_d - (-m)^2 under H0 and p_d - d^2 under H1; d = 0 and the simple form p_d when exact=False."""
    za, zb = ND.inv_cdf(1 - alpha), ND.inv_cdf(power)
    if d == 0.0:
        return math.ceil((za + zb) ** 2 * p_d / m ** 2)
    s0, s1 = math.sqrt(max(p_d - m * m, 1e-12)), math.sqrt(max(p_d - d * d, 1e-12))
    return math.ceil((za * s0 + zb * s1) ** 2 / (d + m) ** 2)

def cp_upper(k, n, alpha):
    """One-sided Clopper-Pearson upper bound: p with P(X <= k | n, p) = alpha (bisection)."""
    if k >= n: return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        cdf = sum(math.comb(n, i) * mid ** i * (1 - mid) ** (n - i) for i in range(k + 1))
        lo, hi = (mid, hi) if cdf > alpha else (lo, mid)
    return (lo + hi) / 2

def simulate(n, p_d, d, reps, seed, z=ND.inv_cdf(0.95)):
    """Fraction of simulated paired studies whose Newcombe lower one-sided 95% bound is >= -M."""
    rng = random.Random(seed)
    pb, pc = (p_d - d) / 2, (p_d + d) / 2  # ref-only, cand-only
    ok = 0
    for _ in range(reps):
        b = c = 0
        for _ in range(n):
            u = rng.random()
            if u < pb: b += 1
            elif u < pb + pc: c += 1
        a = int((1 - p_d) * n * 0.9)  # concordant split does not affect discordance-driven width materially
        dd = n - a - b - c
        _, lo, _ = newcombe_paired(a, b, c, dd, z)
        ok += lo >= -M
    return ok / reps

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(pathlib.Path(__file__).resolve().parents[1] / "power.json"))
    ap.add_argument("--sim-reps", type=int, default=2000)
    a = ap.parse_args(argv)
    old = {"coding": (2, 30), "toolcall": (18, 315)}
    out = {"design": {"margin": M, "alpha_one_sided": ALPHA, "power": POWER, "true_difference": 0.0,
                      "formula": "n = ceil((z_a+z_b)^2 * p_d / m^2); z_a=%.6f z_b=%.6f" % (ND.inv_cdf(1 - ALPHA), ND.inv_cdf(POWER)),
                      "floor_coding": FLOOR_CODING, "pd_upper_confidence": "one-sided 80% Clopper-Pearson"}}
    for name, (k, n) in old.items():
        pt, up = k / n, cp_upper(k, n, 0.20)
        npt, ncons = n_paired(pt), n_paired(up)
        out[name] = {"old_discordant": k, "old_n": n, "pd_point": pt, "pd_upper80": up,
                     "n_point": npt, "n_conservative": ncons,
                     "n_final": max(ncons, FLOOR_CODING) if name == "coding" else ncons,
                     "n_at_true_diff_minus_2pp": n_paired(up, d=-0.02)}
    out["n_coding"], out["n_toolcall"] = out["coding"]["n_final"], out["toolcall"]["n_final"]
    out["table_pd"] = [{"p_d": round(p / 100, 2), "n_d0": n_paired(p / 100), "n_d_minus_2pp": n_paired(p / 100, d=-0.02)}
                       for p in range(5, 21)]
    sims = []
    for name in ("coding", "toolcall"):
        n, pd_ = out[name]["n_final"], out[name]["pd_upper80"]
        sims.append({"task": name, "n": n, "p_d": pd_, "reps": a.sim_reps,
                     "power_at_d0": simulate(n, pd_, 0.0, a.sim_reps, 11),
                     "type1_at_d_minus_5pp": simulate(n, pd_, -M, a.sim_reps, 12)})
    out["simulation"] = sims
    out["note"] = ("Deterministic repeats do not add to n. If observed discordance exceeds p_d_upper80 the verdict is PROVISIONAL "
                   "unless the interval already excludes the margin.")
    pathlib.Path(a.out).write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({k: out[k] for k in ("n_coding", "n_toolcall")}), json.dumps(sims))
    for name in old: print(name, {k: out[name][k] for k in ("pd_point", "pd_upper80", "n_point", "n_conservative", "n_final")})

if __name__ == "__main__":
    main()

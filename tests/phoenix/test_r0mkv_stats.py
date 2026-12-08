import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "results/r0mkv/scripts"))
import r0mkv_stats as S

def row(tok, nll, top):
    return (tok, nll, {k: math.log(v) for k, v in top.items()})

def test_identical_rows_zero_kld_and_no_flip():
    r = row(1, 0.5, {1: 0.6, 2: 0.3, 3: 0.1})
    m = S.position_metrics(r, r)
    assert abs(m["kld"]) < 1e-12 and m["dnll"] == 0 and not m["flip"]
    assert abs(m["mass"] - 1.0) < 1e-9

def test_flip_margin_and_kld_positive():
    a = row(1, 0.1, {1: 0.7, 2: 0.2, 3: 0.1})
    b = row(1, 0.9, {1: 0.2, 2: 0.7, 3: 0.1})
    m = S.position_metrics(a, b)
    assert m["flip"] and m["kld"] > 0 and abs(m["dnll"] - 0.8) < 1e-12
    assert abs(m["margin"] - (math.log(0.7) - math.log(0.2))) < 1e-9
    assert S.high_confidence_flips([("x", m)], 1.0) and not S.high_confidence_flips([("x", m)], 1.5)

def test_margin_buckets_counts():
    rows = [dict(margin=0.1, flip=True), dict(margin=0.1, flip=False), dict(margin=3.0, flip=False)]
    b = S.margin_buckets(rows)
    assert b["[0.0,0.25)"] == (2, 1) and b["[2.0,inf)"] == (1, 0)

def test_bootstrap_ci_and_verdicts():
    cl = {f"s{i}": [0.01] * 5 for i in range(10)}
    ci = S.cluster_bootstrap(cl, "kld", n_boot=500)
    assert abs(ci[0] - 0.01) < 1e-12 and ci[1] <= ci[0] + 1e-12 and ci[0] <= ci[2] + 1e-12
    assert S.verdict_upper(ci, 0.04) == "PASS" and S.verdict_upper(ci, 0.005) == "FAIL"
    assert S.verdict_upper((0.02, 0.01, 0.05), 0.04) == "PROVISIONAL"
    assert S.verdict_upper((0.05, 0.01, 0.07), 0.04) == "FAIL" and S.verdict_upper((0.05, 0.045, 0.07), 0.04) == "FAIL"
    assert S.cluster_bootstrap(cl, "kld", n_boot=200, seed=3) == S.cluster_bootstrap(cl, "kld", n_boot=200, seed=3)

def test_extremes_and_mass():
    lab = [("a", dict(dnll=0.1)), ("b", dict(dnll=-4.0)), ("c", dict(dnll=3.0))]
    e = S.extreme_dnll(lab, top=2)
    assert [k for k, _ in e["top"]] == ["b", "c"] and len(e["beyond"]) == 2
    ms = S.mass_summary([1.0] * 19 + [0.5])
    assert abs(ms["mean"] - 0.975) < 1e-9 and ms["p5"] == 0.5

def test_mcnemar_wilson_newcombe():
    assert S.mcnemar_exact(0, 0) == 1.0
    assert abs(S.mcnemar_exact(5, 0) - 0.0625) < 1e-9
    lo, hi = S.wilson(5, 10); assert lo < 0.5 < hi
    d, lo, hi = S.newcombe_paired(8, 1, 1, 0)
    assert d == 0 and lo < 0 < hi

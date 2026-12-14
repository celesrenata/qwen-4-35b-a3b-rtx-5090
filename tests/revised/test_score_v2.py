import pathlib, random, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "results/revised/scripts"))
import score_v2 as S

def synth(n_clusters=40, per=50, dnll_shift=0.0, kld=0.01, seed=3, cats=("code", "docs")):
    rng = random.Random(seed); out = []
    for c in range(n_clusters):
        for i in range(per):
            out.append(dict(cluster=f"d{c}", category=cats[c % len(cats)], kld=abs(rng.gauss(kld, 0.004)), dnll=rng.gauss(dnll_shift, 0.05),
                            flip=rng.random() < 0.03, margin=rng.random() * 3, mass=0.98, pos=i))
    return out

def test_sign_positive_is_candidate_worse():
    r = S.likelihood_report(synth(dnll_shift=0.05))
    assert r["mean_dnll"]["primary"]["mean"] > 0.04 and r["mean_dnll"]["verdict"] == "FAIL"

def test_pass_when_clearly_good():
    r = S.likelihood_report(synth(dnll_shift=-0.001, n_clusters=60, per=100))
    assert r["mean_dnll"]["verdict"] == "PASS" and r["mean_kld"]["verdict"] == "PASS" and r["top1_disagreement"]["verdict"] == "PASS"
    assert r["verdict"] == "PASS"

def test_provisional_when_interval_contains_threshold():
    r = S.likelihood_report(synth(dnll_shift=0.012, n_clusters=10, per=20))
    assert r["mean_dnll"]["verdict"] == "PROVISIONAL"
    assert r["verdict"] in ("PROVISIONAL", "FAIL")

def test_category_with_few_positions_is_provisional():
    r = S.likelihood_report(synth(n_clusters=4, per=50))
    assert all(v["verdict"] == "PROVISIONAL" for v in r["kld_by_category"].values())

def test_bootstrap_fixed_seed_reproducible_and_weighting_differs():
    cl = {"a": (10.0, 10), "b": (0.0, 90)}
    x, y = S.boot(cl, "position"), S.boot(cl, "position")
    assert x == y and abs(x["mean"] - 0.1) < 1e-12
    assert abs(S.boot(cl, "cluster")["mean"] - 0.5) < 1e-12

def test_symmetric_averages_both_directions():
    a = [dict(cluster=f"t{i}", dnll=0.02) for i in range(30) for _ in range(3)]
    b = [dict(cluster=f"t{i}", dnll=-0.02) for i in range(30) for _ in range(3)]
    r = S.symmetric_report(a, b)
    assert abs(r["boot"]["mean"]) < 1e-12 and r["verdict"] == "PASS" and r["diagnostic_only"]

def test_paired_counts_both_directions_equally():
    r1 = S.paired_report(250, 10, 10, 30, 176); r2 = S.paired_report(250, 10, 30, 10, 176); r3 = S.paired_report(250, 30, 10, 10, 176)
    assert r1["diff"] == 0 and r2["diff"] > 0 > r3["diff"] and abs(r2["diff"] + r3["diff"]) < 1e-12

def test_paired_verdicts():
    assert S.paired_report(280, 5, 5, 10, 176)["verdict"] == "PASS"
    assert S.paired_report(100, 5, 5, 10, 176)["verdict"] == "PROVISIONAL"      # n below required power: never PASS
    assert S.paired_report(200, 40, 5, 55, 176)["verdict"] == "FAIL"           # -11.7 pp
    assert S.paired_report(80, 6, 2, 12, 176)["verdict"] == "PROVISIONAL"      # point > -5 pp, bound crosses the margin

def test_margin_is_minus_five_points_onesided_95():
    r = S.paired_report(300, 8, 8, 30, 100)
    assert r["margin"] == -0.05 and r["lower95_onesided"] > -0.05 and S.Z95 < 1.65

def test_stratified_sample_includes_outliers_and_is_seeded():
    pos = synth(); pos[5]["dnll"] = 4.0; pos[9]["flip"] = True; pos[9]["margin"] = 1.5
    s1, s2 = S.stratified_sample(pos, 20), S.stratified_sample(pos, 20)
    assert s1 == s2 and dict(s1)[5] == "outlier" and dict(s1)[9] == "outlier"

def test_overall_verdict_rules():
    P, V, F = {"verdict": "PASS"}, {"verdict": "PROVISIONAL"}, {"verdict": "FAIL"}
    inv = {"critical": "PASS", "retrieval": "PASS", "isolation": "PASS", "rollback": "PASS"}
    assert S.overall_verdict(P, P, P, P, inv) == "PASS"
    assert S.overall_verdict(P, F, P, P, inv) == "FAIL"           # symmetric diagnostic may not fail
    assert S.overall_verdict(P, V, P, V, inv) == "PROVISIONAL"    # low power never PASS
    assert S.overall_verdict(P, P, P, P, dict(inv, rollback="FAIL")) == "FAIL"

def test_cluster_equal_weight_disagreement_caps_pass():
    pos = synth(n_clusters=60, per=100, dnll_shift=-0.001)
    for p in pos:
        if p["cluster"] == "d0": p["dnll"] += 0.5          # one long-tailed cluster
    r = S.likelihood_report(pos)
    assert r["verdict"] != "PASS" or not r["weighting_disagreement"]

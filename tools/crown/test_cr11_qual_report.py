import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cr11_qual_report as Q
FULL = dict(corpus=dict(n=170), e3=dict(kld=0.07, dkld_hi=-0.01, top1=93.5), e2=dict(kld=0.008, dnll=-0.001, dnll_hi=0.002, top1_dis=0.03), e4=dict(ok=706, p=0.2),
            tool=dict(raw_new_critical=[], filtered_new_critical=[]), isolation=dict(contamination=0, bad_rollback=0, corruption=0),
            held=dict(tool_lower95_pp=-1.0, coding_lower95_pp=0.4, tool_n=176, coding_n=340, new_critical=[]), fv=dict(scored=1433, missing_rows=0, r0_self_kld=0, r0_self_flips=0))
def status(ev): return {n: s for n, s, _ in Q.criteria(ev)}
def test_all_met_is_pass():
    assert Q.verdict(Q.criteria(FULL)) == "PASS"
def test_unmeasured_is_provisional_and_named():
    ev = {k: v for k, v in FULL.items() if k != "e3"}
    assert Q.verdict(Q.criteria(ev)) == "PROVISIONAL" and status(ev)[2] == "unmeasured"
def test_retrieval_boundaries():
    assert status(dict(FULL, e4=dict(ok=704, p=0.5)))[4] == "unmet"
    assert status(dict(FULL, e4=dict(ok=705, p=0.049)))[4] == "unmet"
    assert status(dict(FULL, e4=dict(ok=705, p=0.05)))[4] == "met"
def test_corpus_threshold_and_any_unmet_fails():
    assert status(dict(FULL, corpus=dict(n=156)))[1] == "unmet" and Q.verdict(Q.criteria(dict(FULL, corpus=dict(n=156)))) == "FAIL"
def test_critical_tool_in_filtered_view_alone_is_unmet():
    assert status(dict(FULL, tool=dict(raw_new_critical=[], filtered_new_critical=["x"])))[5] == "unmet"
def test_heldout_short_n_is_unmeasured_and_missing_rows_unmet():
    assert status(dict(FULL, held=dict(FULL["held"], tool_n=100)))[9] == "unmeasured"
    assert status(dict(FULL, fv=dict(FULL["fv"], missing_rows=3)))[10] == "unmet"
def test_e2_mean_above_reference_is_unmet_even_under_gate_thresholds():
    assert status(dict(FULL, e2=dict(FULL["e2"], kld=0.02)))[3] == "unmet"

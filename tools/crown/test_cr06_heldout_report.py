import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cr06_heldout_report as H
def test_pair_counts():
    ref = dict(t1=True, t2=True, t3=False, t4=False); cand = dict(t1=True, t2=False, t3=True, t4=False)
    assert H.pair_counts(ref, cand, sorted(ref)) == (1, 1, 1, 1)
def test_new_critical_needs_candidate_hard_and_reference_clean():
    assert H.new_critical({"a": [], "b": ["unauthorized_action"], "c": []}, {"a": ["fabricated_execution"], "b": ["unauthorized_action"], "c": []}) == ["a"]
def test_required_n_matches_power_json_values():
    assert (H.N_TOOL, H.N_CODING) == (176, 340)

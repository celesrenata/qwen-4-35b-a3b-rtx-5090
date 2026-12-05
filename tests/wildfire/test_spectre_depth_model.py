"""FEAT-004 step 2: the depth yield MODEL (labeled model, not a measurement): arithmetic, reproduction of the measured width costs, drift."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import spectre_depth_model as dm  # noqa: E402
import verify_width_model as vw  # noqa: E402
def test_committed_matches_the_existing_geometric_window_model():
    for q1 in (0.5, 0.843, 1.0):
        for rho in (1.0, 0.9, 0.8):
            for T in range(1, 9):
                q = [q1 * rho ** j for j in range(T - 1)]
                assert abs(dm.committed(T, q1, rho) - vw.expected_committed(q)) < 1e-12
    assert dm.committed(1, 0.9, 1.0) == 1.0 and dm.committed(8, 1.0, 1.0) == 8.0 and dm.committed(4, 0.0, 1.0) == 1.0
def test_width_costs_reproduce_the_measured_o02_points():
    m = dm.measured_inputs()
    wc = dm.WidthCost(m["window_ms_points"])
    for T, doc in ((1, 4.396), (2, 5.203), (4, 6.530)):                # docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md section 3
        assert abs(wc.ms(T) - doc) < 1e-3 and wc.provenance(T) == "measured"
    assert m["window_ms_points_n"] == {1: 110, 2: 51, 4: 4}
    assert abs(wc.ms(3) - (wc.ms(2) + wc.ms(4)) / 2) < 1e-12 and wc.provenance(3) == "interpolated"
    assert [wc.provenance(T) for T in (5, 6, 7, 8)] == ["extrapolated"] * 4
    assert wc.ms(8) > wc.ms(4) and abs(wc.ms(8) - (wc.ms(4) + 4 * (wc.ms(4) - wc.ms(2)) / 2)) < 1e-12
    steep = dm.WidthCost(m["window_ms_points"], "steep")
    assert steep.ms(8) > wc.ms(8) and steep.ms(4) == wc.ms(4)
def test_measured_inputs_come_from_the_committed_fixtures():
    m = dm.measured_inputs()
    assert m["q1_o02_generate"]["accepted"] == 113 and m["q1_o02_generate"]["offered"] == 134 and abs(m["q1_o02_generate"]["q1"] - 113 / 134) < 1e-12
    assert m["q1_campaign_r_drafter"]["accepted"] == 117 - 18 and m["q1_campaign_r_drafter"]["offered"] == 118
    assert m["lookup_per_draft_campaign_r"] == {"windows": 11, "accepted": 18, "offered": 30, "q": 0.6}
    assert m["drafter_ms_per_step"] == 0.584 and m["other_ms_per_round"] == 0.0
    assert m["campaign_r_accepted_hist"] == {0: 32, 1: 102, 2: 3, 3: 3} and m["campaign_r_window_hist"] == {1: 11, 2: 118, 3: 3, 4: 8}
def test_round_and_yield_arithmetic():
    m = dm.measured_inputs()
    wc = dm.WidthCost(m["window_ms_points"])
    assert abs(dm.round_ms(1, wc, 0.0, 0.584, "per_step") - wc.ms(1)) < 1e-12                      # width 1 runs no drafter
    assert abs(dm.round_ms(4, wc, 0.0, 0.5, "per_step") - (wc.ms(4) + 1.5)) < 1e-12
    assert abs(dm.round_ms(8, wc, 0.0, 0.5, "flat") - (wc.ms(8) + 0.5)) < 1e-12
    r = dm.yield_row(2, 0.8, 1.0, wc, 0.0, 0.584, "per_step")
    assert r["committed_per_round"] == 1.8 and abs(r["round_ms"] - (5.203 + 0.584)) < 1e-9 and abs(r["committed_per_ms"] - round(1.8 / (5.203 + 0.584), 5)) < 1e-9
def test_model_is_labeled_and_every_table_is_consistent():
    d = dm.model()
    assert d["evidence_class"] == "model" and d["label"].startswith("MODEL, not a measurement")
    assert any("unmeasured" in a for a in d["assumptions"])
    assert {k: [x["basis"] for x in v.values()] for k, v in d["width_cost_ms"].items()}["central"] == ["measured", "measured", "interpolated", "measured"] + ["extrapolated"] * 4
    assert len(d["depth_tables"]) == 2 * 2 * 3 and len(d["block8"]) == 12
    for t in d["depth_tables"]:
        assert [r["width"] for r in t["rows"]] == list(dm.DEPTHS) and t["best_depth"] in dm.DEPTHS
        assert max(t["rows"], key=lambda r: r["committed_per_ms"])["width"] == t["best_depth"]
        assert t["gain_over_depth2"]["2"] == 0.0
        assert all(r["committed_per_round"] >= 1 and r["committed_per_ms"] > 0 for r in t["rows"])
    for b in d["block8"]:
        assert [r["block_draft_x_mtp_step"] for r in b["rows"]] == [1, 2, 4]
        assert b["rows"][0]["committed_per_ms"] > b["rows"][2]["committed_per_ms"]           # a costlier block drafter yields less
    rep = d["reproduction"]
    for k, v in rep["doc_values_ms"].items():
        assert abs(rep["width_cost_ms_model"][k] - v) < 1e-3
def test_a_steeper_acceptance_decay_moves_the_best_depth_down():
    d = dm.model()
    best = {t["rho"]: t["best_depth"] for t in d["depth_tables"] if t["width_extrapolation"] == "central" and t["q1_source"] == "o02_generate_lookup_off"}
    assert best[1.0] >= best[0.9] >= best[0.8] and best[1.0] > 2
def test_committed_json_is_current():
    assert json.loads(dm.OUT.read_text()) == json.loads(json.dumps(dm.model())), "run: python tools/wildfire/spectre_depth_model.py --write"
@pytest.mark.skipif(not (ROOT.parent.parent / "results" / "overdrive" / "raw" / "co-w1-r1").exists() and not (ROOT / "results" / "overdrive" / "raw" / "co-w1-r1").exists(),
                    reason="gitignored O-02 raw evidence is absent")
def test_fixtures_equal_the_raw_o02_files():
    import hashlib
    for base in (ROOT, ROOT.parent.parent):
        raw = base / "results" / "overdrive" / "raw" / "co-w1-r1" / "o-02-spectre-controls"
        if raw.exists():
            break
    fx = ROOT / "tests" / "wildfire" / "fixtures"
    for a, b in (("sp-s-on.draft.log", "o02_sp_s_on.draft.log"), ("sp-s-off.draft.log", "o02_sp_s_off.draft.log")):
        assert hashlib.sha256((raw / a).read_bytes()).hexdigest() == hashlib.sha256((fx / b).read_bytes()).hexdigest()
    keep = [l for l in (raw / "sp-g-lookup-off.stdout").read_text().splitlines() if l.startswith(("speculation", "window sizes", "suffix drafts", "accepted per round", "mtp ", "decode "))]
    assert keep == (fx / "o02_lookup_off_8K.stdout").read_text().splitlines()

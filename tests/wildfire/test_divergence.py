"""divergence.py: stdout/stderr parsing, first divergence, round bounds, and the Campaign O token-20 evidence (copied stdout fixtures)."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import divergence as dv  # noqa: E402

FIX = pathlib.Path(__file__).parent / "fixtures" / "divergence"


def run(name):
    return dv.load_run(FIX, name)


def test_first_divergence_basic():
    assert dv.first_divergence([1, 2, 3], [1, 2, 3]) is None
    assert dv.first_divergence([1, 2, 3], [1, 9, 3]) == 1
    assert dv.first_divergence([1, 2], [1, 2, 3]) == 2
    assert dv.first_divergence([], []) is None


def test_round_bounds_from_histogram():
    # 3 rounds delivering 1, 2, 4 tokens: token 4 (the fifth) lies in the third round only when the order is ascending
    h = {0: 1, 1: 1, 3: 1}
    assert dv.round_bounds(h, 0) == {"earliest_round": 1, "latest_round": 1, "rounds_total": 3, "tokens_from_rounds": 7}
    b = dv.round_bounds(h, 4)
    assert (b["earliest_round"], b["latest_round"]) == (2, 3)
    assert dv.round_bounds(h, 7) is None
    assert dv.tokens_per_round({0: 17, 2: 6}) == {1: 17, 3: 6}


def test_parse_ctrl_stdout():
    ctrl, err, src = run("corr_ctrl_8K_c256")
    assert (ctrl["rounds"], ctrl["drafts_accepted"], ctrl["drafts_proposed"], ctrl["acceptance"]) == (67, 61, 70, 0.871)
    assert ctrl["window_sizes"] == {1: 9, 2: 51, 3: 2, 4: 5}
    assert ctrl["accepted_per_round"] == {0: 15, 1: 46, 2: 3, 3: 3}
    assert (ctrl["lookup_windows"], ctrl["lookup_drafts_accepted"], ctrl["lookup_drafts_proposed"]) == (7, 16, 19)
    assert len(ctrl["prompt_ids"]) == 7662 - 0 or len(ctrl["prompt_ids"]) > 1000
    assert len(ctrl["output_ids"]) == 128 and ctrl["decode_tokens"] == 128
    assert sum((k + 1) * v for k, v in ctrl["accepted_per_round"].items()) == 128
    assert err["decode_path"] == "grouped kernels" and err["prefill_chunks"] == 30 and err["experts_on_cpu"] == 0
    assert len(src["stdout_sha256"]) == 64


def test_parse_up_stdout_and_dispatch():
    up, err, _ = run("corr_up_8K_c256")
    assert (up["rounds"], up["drafts_accepted"], up["drafts_proposed"], up["acceptance"]) == (70, 59, 77, 0.766)
    assert up["cut_by_max_new"] == 1 and up["non_lookup_windows"] == 56
    assert err["decode_path"] == "device-planned tail + grouped kernels"
    assert err["resident_experts"] == 10240 and err["expert_cache_slots"] == 10240
    assert err["device_planned_tail_off"] == "every expert is resident"
    assert err["window_launches"] == {1: 229, 2: 229, 3: 229, 4: 229}


def test_control_graph_launches_differ_from_up():
    _, err, _ = run("corr_ctrl_8K_c256")
    assert err["window_launches"] == {1: 360, 2: 410, 3: 410, 4: 410} and err["device_planned_tail_off"] == "every expert is resident"


def test_token_20_divergence_ctrl_vs_up():
    a, a_err, _ = run("corr_ctrl_8K_c256")
    b, b_err, _ = run("corr_up_8K_c256")
    c = dv.compare(a, b, a_err, b_err)
    assert c["first_divergence_index"] == 20
    assert c["tokens_at_divergence"] == [369, 3425]
    assert c["prompt_identical"] is True
    assert c["context_before"] == a["output_ids"][17:20] == b["output_ids"][17:20]
    assert c["rounds_containing_index"]["a"] == {"earliest_round": 6, "latest_round": 18, "rounds_total": 67, "tokens_from_rounds": 128}
    assert c["rounds_containing_index"]["b"]["earliest_round"] == 8
    assert c["acceptance_delta"] == -0.105
    assert c["acceptance_like_for_like"] is False
    assert c["placement_equal"] is True and c["decode_path_equal"] is False
    assert c["positions_after_divergence"] == 107


def test_ghostwire_c1024_matches_control_token_for_token():
    a, a_err, _ = run("corr_ctrl_8K_c1024")
    b, b_err, _ = run("corr_gw_8K_c1024")
    c = dv.compare(a, b, a_err, b_err)
    assert c["first_divergence_index"] is None and c["acceptance_like_for_like"] is True
    assert c["lengths"] == [32, 32]


def test_analyze_matches_committed_result():
    res = dv.analyze(FIX)
    committed = json.loads((ROOT / "results" / "wildfire" / "overdrive2" / "divergence-existing.json").read_text())
    assert [p["first_divergence_index"] for p in res["pairs"]] == [p["first_divergence_index"] for p in committed["pairs"]] == [20, None]
    assert [p["a"]["stdout_sha256"] for p in res["pairs"]] == [p["a"]["stdout_sha256"] for p in committed["pairs"]]

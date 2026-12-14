import json
import pathlib
import sys

import pytest

W = pathlib.Path(__file__).resolve().parents[2] / "tools" / "wildfire"
sys.path.insert(0, str(W))
import neutral_needle_probe as nn  # noqa: E402

WATCH = """[server] loading
basalt qsa watch: watching block 5 (cell 20) of every qsa layer, rows 8, verbose 0
basalt qsa watch: dec w0 prefill l3 pos 99/100 rank 2 tie 0 of 25 blocks, width 2051 cells, score 1.5 cut 1.0, sel 1 (512 blocks)
basalt qsa watch: dec w1 l3 r7 pos 100/101 rank 700 tie 2 of 800 blocks, width 2051 cells, score 0.5 cut 1.25, sel 0 (512 blocks)
basalt qsa watch: dec w1 l7 r7 pos 100/101 rank 3 tie 0 of 800 blocks, width 2051 cells, score 2 cut 1.25, sel 1 (512 blocks)
basalt qsa watch: dec w2 l3 r7 pos 101/102 rank 9 tie 0 of 800 blocks, width 2051 cells, score -inf cut nan, sel 1 (512 blocks)
"""


def test_gen_is_deterministic_and_matched(tmp_path):
    a = nn.build_case(65536, 50, 2)
    b = nn.build_case(65536, 50, 2)
    assert a["prompt_sha256"] == b["prompt_sha256"]
    assert nn.build_case(65536, 50, 3)["prompt_sha256"] != a["prompt_sha256"]
    t = a["messages"][0]["content"]
    assert a["expected"] in t and len(a["expected"]) == 6
    low = t.lower()
    assert "passcode" not in low and "secret" not in low and "confidential" not in low
    assert t.endswith("Answer with the six digits only.")
    assert a["prefix_messages"][0]["content"].endswith(f"LOT-{a['lot']} is") and a["expected"] not in a["prefix_messages"][0]["content"]
    at = a["filler_blocks_before"]
    assert abs(at - round(a["blocks"] * 0.5)) <= 1


def test_gen_cli_manifest(tmp_path):
    assert nn.main(["gen", "--out", str(tmp_path), "--contexts", "65536", "--depths", "10,90", "--seeds", "2"]) == 0
    man = json.loads((tmp_path / "manifest.json").read_text())
    assert [c["id"] for c in man["cases"]] == ["c64k-d10-s1", "c64k-d10-s2", "c64k-d90-s1", "c64k-d90-s2"]
    assert (tmp_path / "prompts" / "c64k-d10-s1.json").exists()


def test_score_answer():
    assert nn.score_answer("The label is 123456.", "123456")["kind"] == "exact"
    assert nn.score_answer("123 456", "123456")["kind"] == "exact"
    assert nn.score_answer("654321", "123456")["kind"] == "wrong_digits"
    assert nn.score_answer("I cannot say.", "123456")["kind"] == "no_number"


def test_parse_watch_and_summary():
    recs = nn.parse_watch(WATCH)
    assert len(recs) == 4 and recs[0]["phase"] == "prefill" and recs[1]["rank"] == 700 and recs[1]["tie"] == 2
    s = nn.summarize_watch(recs, 2051)
    assert s["width_matches_arm"] is True and s["decode"]["records"] == 3
    assert s["decode"]["layers"] == 2 and s["decode"]["missed_layers"] == [3] and s["decode"]["layers_never_selected"] == 0
    assert s["decode"]["margin_min"] == pytest.approx(-0.75) and s["prefill"]["member_fraction"] == 1.0
    assert nn.summarize_watch(recs, 4099)["width_matches_arm"] is False


def test_arm_checks_and_env():
    assert nn.check_arm("A", ["x"]) == [] and nn.check_arm("A", ["x", "--indexer-fp8"])
    assert nn.check_arm("B", ["x"]) and nn.check_arm("C", ["x", "--indexer-fp8"]) == []
    assert nn.arm_env("A") == {} and nn.arm_env("B") == {"BASALT_QSA_FP8_BUDGET_MULT": "1"}
    assert nn.arm_env("C", 7) == {"BASALT_QSA_FP8_BUDGET_MULT": "2", "BASALT_QSA_WATCH_BLOCK": "7"}


def test_common_window_asserts_active_sessions():
    rec = lambda a, b: {"stamps": [a + i * 0.1 for i in range(int((b - a) / 0.1))]}   # noqa: E731
    ok = nn.common_window([rec(0, 5), rec(1, 6), rec(2, 7)])
    assert ok["asserted"] and ok["active_sessions"] == 3
    bad = nn.common_window([rec(0, 2), rec(3, 6)])
    assert not bad["asserted"]


def test_kld_case_identical_and_shifted():
    row = lambda lp: "0\t5\t0.1\t0.0\t" + "\t".join(f"{t}:{v}" for t, v in lp.items())   # noqa: E731
    a = row({5: -0.1, 6: -3.0, 7: -4.0})
    assert nn.kld_case(a, a)["kld_max"] == pytest.approx(0.0, abs=1e-12)
    assert nn.kld_case(a, row({5: -0.5, 6: -1.5, 7: -4.0}))["kld_mean"] > 0

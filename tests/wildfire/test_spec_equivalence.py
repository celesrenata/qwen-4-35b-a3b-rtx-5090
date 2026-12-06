"""spec_equivalence.py: end-to-end speculative correctness against direct decoding of the same target configuration, and the window invariants of the verifier."""
import json
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import spec_equivalence as se  # noqa: E402
F = ROOT / "tests/wildfire/fixtures/wildfire2_h02"
OUT = {"a": "def f():\n    return 1\n", "b": "x = [1, 2, 3]\n"}


def real_proposals():
    return (F / "proposals.jsonl").read_text()


def test_every_window_of_the_real_h02_run_obeys_the_verification_invariants():
    assert se.window_violations(real_proposals()) == []
    assert len([x for x in real_proposals().splitlines() if x]) == 227


def test_a_committed_token_that_is_not_the_verifiers_pick_is_incorrect():
    lines = real_proposals().splitlines()
    w = json.loads(lines[3])
    w["committed"][0] += 1
    lines[3] = json.dumps(w)
    v = se.window_violations("\n".join(lines))
    assert v and "not the verifier's picks" in v[0]
    r = se.compare(OUT, OUT, OUT, "\n".join(lines))
    assert r["verdict"] == "incorrect" and r["pass"] is False


def test_accepted_must_be_the_longest_agreeing_prefix():
    lines = real_proposals().splitlines()
    i = next(n for n, x in enumerate(lines) if json.loads(x)["T"] == 8 and json.loads(x)["accepted"] == 7)
    w = json.loads(lines[i])
    w["accepted"] = 5
    w["committed"] = w["target_rows"][:6]
    w["reject_row"] = 5
    lines[i] = json.dumps(w)
    v = se.window_violations("\n".join(lines))
    assert any("agree on the first 7" in x for x in v) and any("equals the verifier's pick" in x for x in v)


def test_equal_outputs_with_a_reproducible_control_are_equivalent():
    r = se.compare(OUT, dict(OUT), dict(OUT), real_proposals())
    assert r["verdict"] == "equivalent" and r["pass"] is True and r["equal"] == 2 and r["divergent"] == {}


def test_a_divergent_output_is_a_finding_not_a_near_tie():
    cand = dict(OUT, b="x = [1, 2, 4]\n")
    r = se.compare(OUT, cand, dict(OUT), real_proposals())
    assert r["verdict"] == "divergent" and r["pass"] is False and r["divergent"]["b"]["first_difference_char"] == 11


def test_an_unstable_reference_makes_the_comparison_inconclusive():
    ctl = dict(OUT, a="def f():\n    return 2\n")
    r = se.compare(OUT, dict(OUT), ctl, real_proposals())
    assert r["verdict"] == "inconclusive" and any("does not reproduce itself" in x for x in r["reasons"])


def test_no_control_or_no_proposal_log_is_never_a_pass():
    assert se.compare(OUT, dict(OUT), None, real_proposals())["verdict"] == "inconclusive"
    assert se.compare(OUT, dict(OUT), dict(OUT), None)["verdict"] == "inconclusive"
    assert se.compare({}, {}, {}, "")["pass"] is False


def test_a_missing_candidate_output_is_reported():
    r = se.compare(OUT, {"a": OUT["a"]}, dict(OUT), real_proposals())
    assert r["missing_in_candidate"] == ["b"] and r["pass"] is False


def test_cli(tmp_path):
    for n, d in (("ref", OUT), ("cand", OUT), ("ctl", OUT)):
        (tmp_path / f"{n}.json").write_text(json.dumps(d))
    args = ["check", "--reference", str(tmp_path / "ref.json"), "--candidate", str(tmp_path / "cand.json"), "--control", str(tmp_path / "ctl.json"),
            "--proposals", str(F / "proposals.jsonl"), "--json", str(tmp_path / "o.json")]
    assert se.main(args) == 0 and json.loads((tmp_path / "o.json").read_text())["verdict"] == "equivalent"
    (tmp_path / "cand.json").write_text(json.dumps({"a": "zzz", "b": OUT["b"]}))
    assert se.main(args) == 1
    assert se.main(["check", "--reference", str(tmp_path / "nope.json"), "--candidate", str(tmp_path / "cand.json")]) == 1


def test_bench_json_requests_are_read_as_outputs(tmp_path):
    (tmp_path / "bench.json").write_text(json.dumps({"requests": [{"id": "novel_code-8K-0", "completion_text": "abc"}, {"id": "debugging-8K-0", "completion_text": None}]}))
    assert se._outputs(str(tmp_path / "bench.json")) == {"novel_code-8K-0": "abc", "debugging-8K-0": ""}


def test_the_h02_draft_log_marks_every_pass_start_with_an_r_line():
    """Corroborates the pass segmentation: 4 requests plus the 2 continuation passes (thinking-budget wrap-ups) = 6 `R` lines."""
    log = (F / "h02-natural-gate-upgl.draft.log").read_text()
    assert sum(1 for x in log.splitlines() if x.startswith("R ")) == 6

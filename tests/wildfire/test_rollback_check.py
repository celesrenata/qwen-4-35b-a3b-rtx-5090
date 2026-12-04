"""rollback_check comparison logic on fixtures in the real generate-mode stdout format (fl01_greedy_run_1.stdout line shapes)."""
import json
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import rollback_check as rc  # noqa: E402
FX = ROOT / "tests" / "wildfire" / "fixtures"
IDS = [760, 1156, 16561, 264, 4145, 3296, 25, 328]
def stdout(ids, accepted, drafted, rounds=29):
    return (f"speculation              {rounds} rounds of 4, drafts accepted {accepted} of {drafted} (0.931), 1.93 tokens per round\n"
            "window sizes             T1:2 T2:26 T3:0 T4:1  (cumulative draft rule)\n"
            "prompt  : 248045 8678 198\n" + "output  : " + " ".join(map(str, ids)) + "\n" + "decode                   8 tokens in 21.1 ms  ->  258.07 tok/s\n")
def steps(**over):
    base = {"rb_off": stdout(IDS, 0, 0, 8), "rb_on": stdout(IDS, 27, 29), "rb_forced_3": stdout(IDS, 18, 29), "rb_forced_1": stdout(IDS, 0, 29), "rb_rerun": stdout(IDS, 18, 29)}
    base.update(over)
    return {k: rc.parse_step(v) for k, v in base.items()}
def test_real_fl01_stdout_parses():
    p = rc.parse_step((FX / "fl01_greedy_run_1.stdout").read_text())
    assert p["spec"] == {"rounds": 29, "window": 4, "accepted": 27, "drafted": 29} and len(p["output"]) > 40
def test_pass_when_ids_equal_and_rejections_forced():
    r = rc.compare(steps())
    assert r["verdict"] == "pass" and r["missing"] == []
    assert r["steps"]["rb_forced_1"]["acceptance"] == 0 and r["steps"]["rb_forced_3"]["rejections_forced"]
    assert r["steps"]["rb_rerun"]["equals_forced_3"]
def test_divergence_is_reported_with_position():
    bad = IDS[:5] + [999] + IDS[6:]
    r = rc.compare(steps(rb_forced_3=stdout(bad, 18, 29)))
    assert r["verdict"] == "differs_or_not_forced"
    assert r["steps"]["rb_forced_3"]["first_divergence_vs_mtp_off"] == {"index": 5, "a": 3296, "b": 999}
    assert r["steps"]["rb_rerun"]["first_divergence_vs_forced_3"]["index"] == 5          # the repeat no longer matches the diverged run
def test_forced_run_that_never_rejected_is_not_a_test():
    r = rc.compare(steps(rb_forced_3=stdout(IDS, 29, 29)))
    assert r["steps"]["rb_forced_3"]["rejections_forced"] is False and r["verdict"] == "differs_or_not_forced"
def test_rerun_difference_alone_fails():
    r = rc.compare(steps(rb_rerun=stdout(IDS[:-1], 18, 29)))
    assert r["steps"]["rb_rerun"]["first_divergence_vs_forced_3"] == {"index": 7, "a": 328, "b": None} and r["verdict"] == "differs_or_not_forced"
def test_missing_steps_are_incomplete_not_defaulted():
    s = steps()
    del s["rb_off"]
    r = rc.compare(s)
    assert r["missing"] == ["rb_off"] and r["verdict"] == "incomplete" and r["steps"] == {"rb_rerun": r["steps"]["rb_rerun"]} | {}
def test_first_divergence_length_difference():
    assert rc.first_divergence([1, 2], [1, 2, 3]) == {"index": 2, "a": None, "b": 3}
    assert rc.first_divergence([1, 2], [1, 2]) is None
def test_cli_exit_codes(tmp_path, capsys):
    for n, text in {"rb_off": stdout(IDS, 0, 0, 8), "rb_on": stdout(IDS, 27, 29), "rb_forced_3": stdout(IDS, 18, 29), "rb_forced_1": stdout(IDS, 0, 29), "rb_rerun": stdout(IDS, 18, 29)}.items():
        (tmp_path / f"{n}.stdout").write_text(text)
    assert rc.main([str(tmp_path)]) == 0 and json.loads(capsys.readouterr().out)["verdict"] == "pass"
    (tmp_path / "rb_off.stdout").unlink()
    assert rc.main([str(tmp_path)]) == 1

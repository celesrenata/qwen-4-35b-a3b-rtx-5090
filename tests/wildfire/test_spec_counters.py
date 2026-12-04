"""SPECTRE counters reconciled on the real FL-01 stdout (fixtures copied from results/firstlight/fl-01-r2/fl-01)."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import spec_counters as sc  # noqa: E402

FX = ROOT / "tests" / "wildfire" / "fixtures"


def rep(name):
    return sc.parse_report((FX / name).read_text())


def test_fl01_greedy_report_parses():
    r = rep("fl01_greedy_run_1.stdout")
    assert (r["rounds"], r["verify_width_cap"], r["drafts_accepted"], r["drafts_offered"]) == (29, 4, 27, 29)
    assert r["window_hist"] == {1: 2, 2: 26, 3: 0, 4: 1}
    assert r["accepted_hist"] == {0: 4, 1: 24, 2: 0, 3: 1}
    assert (r["lookup_windows"], r["lookup_accepted"], r["lookup_offered"]) == (1, 3, 3)
    assert r["draft_rounds"] == 28 and len(r["output_ids"]) == 55


def test_fl01_reconciled_numbers_and_no_violation():
    c = sc.derive(rep("fl01_greedy_run_1.stdout"))
    assert c["violations"] == []
    assert c["verification_calls"] == 29 and c["bonus_tokens"] == 29
    assert (c["proposals_drafter"], c["accepted_drafter"]) == (26, 24)
    assert (c["proposals_lookup"], c["accepted_lookup"]) == (3, 3)
    assert c["rejected"] == 2 and c["accepted_total"] == 27
    assert c["committed_engine"] == 56 and c["delivered"] == 55 and c["eos_truncated_tokens"] == 1
    assert c["committed_engine"] == c["accepted_total"] + c["bonus_tokens"]
    assert c["delivered"] == c["accepted_total"] + c["bonus_tokens"] - c["eos_truncated_tokens"]
    assert abs(c["tokens_per_round_delivered"] - 55 / 29) < 1e-12 and round(56 / 29, 2) == 1.93
    assert abs(c["verify_width_mean"] - 58 / 29) < 1e-12
    assert "28 times for 29 windows" in c["draft_rounds_note"]


def test_second_run_has_identical_counters_and_load_step_is_one_round():
    a, b = sc.derive(rep("fl01_greedy_run_1.stdout")), sc.derive(rep("fl01_greedy_run_2.stdout"))
    for k in ("verification_calls", "rejected", "committed_engine", "delivered", "eos_truncated_tokens", "verify_width_hist"):
        assert a[k] == b[k]
    c = sc.derive(rep("fl01_load.stdout"))
    assert c["violations"] == [] and c["verification_calls"] == 1 and c["committed_engine"] == 1 and c["eos_truncated_tokens"] == 0


def test_inconsistent_report_is_reported_not_hidden():
    text = (FX / "fl01_greedy_run_1.stdout").read_text().replace("0:4 1:24 2:0 3:1", "0:4 1:23 2:0 3:1")
    c = sc.derive(sc.parse_report(text))
    assert any("accepted per round sums to 28" in x for x in c["violations"])
    assert any("sum of accepted-per-round" in x for x in c["violations"])


def test_spectre_counters_line_of_patch_0004():
    text = (FX / "fl01_greedy_run_1.stdout").read_text() + (
        "spectre counters         non-lookup windows 26 (T>1), drafts accepted 24 of 26; lookup windows 1, drafts accepted 3 of 3; "
        "windows cut short by EOS 1 (1 tokens not delivered), tokens cut by --max-new 0\n")
    c = sc.derive(sc.parse_report(text))
    assert c["violations"] == [] and c["eos_truncated_windows"] == 1
    c2 = sc.derive(sc.parse_report(text.replace("(1 tokens not delivered)", "(2 tokens not delivered)")))
    assert c2["violations"] == ["spectre counters cut tokens differ from committed - delivered"]


def test_metrics_and_draft_log():
    m = sc.derive_metrics(sc.parse_metrics((FX / "metrics_sample.txt").read_text()))
    assert (m["drafts_offered"], m["drafts_accepted"], m["generation_tokens"]) == (29, 27, 55) and m["violations"] == []
    assert abs(m["accept_rate"] - 27 / 29) < 1e-12
    d = sc.parse_draft_log((FX / "draft_log_sample.txt").read_text())
    assert d["windows"] == 4 and d["lookup"] == {"windows": 1, "drafts_offered": 3, "drafts_accepted": 3}
    assert d["drafter"] == {"windows": 3, "drafts_offered": 2, "drafts_accepted": 1} and d["width_hist"] == {1: 1, 2: 2, 4: 1}


def test_cli_exit_code_follows_violations(tmp_path, capsys):
    assert sc.main([str(FX / "fl01_greedy_run_1.stdout")]) == 0
    bad = tmp_path / "bad.stdout"
    bad.write_text((FX / "fl01_greedy_run_1.stdout").read_text().replace("27 of 29", "26 of 29"))
    assert sc.main([str(bad)]) == 1


def test_series_spectre_is_control_series_plus_patch_0004_and_prints_the_line_the_parser_reads():
    ser = lambda f: [l.split()[0] for l in (ROOT / "patches/basalt" / f).read_text().splitlines() if l.strip() and not l.startswith("#")]  # noqa: E731
    assert ser("series.spectre") == ser("series") + ["0004-qwen4exp-spectre-counters.patch"]
    patch = (ROOT / "patches/basalt/0004-qwen4exp-spectre-counters.patch").read_text()
    assert "+        std::printf(\"%-24s non-lookup windows %lld (T>1)" in patch and patch.count("\ndiff --git ") + 1 == 1
    assert all(not l.startswith("-") or l.startswith("---") for l in patch.splitlines())      # additions only: no existing line changes

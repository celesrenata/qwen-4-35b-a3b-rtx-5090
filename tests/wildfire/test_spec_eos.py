"""SPECTRE reconciliation: the Campaign R cr-03 identity, EOS and --max-new truncation, and the control matrix."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import spec_counters as sc  # noqa: E402
import spectre_matrix as sm  # noqa: E402
import spectre_reconcile as sr  # noqa: E402

FX = ROOT / "tests" / "wildfire" / "fixtures"
EOS = (248046, 248044)


def report(rounds, accepted, offered, delivered_ids, *, windows="T1:1 T2:3", cut=None, decode_ms=100.0, lookup=(0, 0, 0)):
    """A generate-mode stdout reduced to the lines the parser reads; `cut` = (eos windows, eos tokens cut, max-new tokens cut) adds patch 0004's line."""
    lines = [f"speculation              {rounds} rounds of 4, drafts accepted {accepted} of {offered} ({accepted / offered:.3f}), {(accepted + rounds) / rounds:.2f} tokens per round",
             f"window sizes             {windows}  (cumulative draft rule)",
             f"suffix drafts            {lookup[0]} windows, drafts accepted {lookup[1]} of {lookup[2]}"]
    if cut is not None:
        lines.append(f"{'spectre counters':<24} non-lookup windows {rounds} (T>1), drafts accepted {accepted} of {offered}; lookup windows {lookup[0]}, "
                     f"drafts accepted {lookup[1]} of {lookup[2]}; windows cut short by EOS {cut[0]} ({cut[1]} tokens not delivered), tokens cut by --max-new {cut[2]}")
    lines += ["output  : " + " ".join(str(i) for i in delivered_ids), f"decode                   {len(delivered_ids)} tokens in {decode_ms} ms  ->  1.00 tok/s"]
    return "\n".join(lines) + "\n"


def test_campaign_r_cr03_identity_reproduced():
    o = sr.reconcile((FX / "cr03_base_8K_a.stdout").read_text(), max_new=256)
    assert o["violations"] == []
    i = o["identity"]
    assert (i["delivered"], i["rounds"], i["accepted"], i["truncated"]) == (256, 140, 117, 1)
    assert i["text"] == "256 delivered = 140 rounds + 117 accepted - 1 truncated" and i["initial_tokens"] == 0
    assert o["truncation_cause"]["cause"] == "max-new"
    assert o["counters"]["bonus_tokens"] == 140 and o["counters"]["rejected"] == 148 - 117
    y = o["yield"]
    assert abs(y["ms_per_round_mean"] - 902.1 / 140) < 1e-9 and abs(y["committed_per_ms"] - 257 / 902.1) < 1e-12
    assert abs(y["delivered_tok_per_s"] - 283.78) < 0.01
    assert o["width"]["hist"] == {1: 11, 2: 118, 3: 3, 4: 8}


def test_max_new_truncation_with_counters_line():
    # 4 rounds (windows 1, 2, 2, 3 wide: 4 drafts offered), 3 accepted -> committed 7; the run stops at 6 delivered: one token cut by --max-new
    o = sr.reconcile(report(4, 3, 4, range(6), windows="T1:1 T2:2 T3:1", cut=(0, 0, 1)))
    assert o["violations"] == [] and o["identity"]["truncated"] == 1
    assert o["truncation_cause"]["maxnew_tokens_cut"] == 1 and o["truncation_cause"]["eos_tokens_cut"] == 0


def test_eos_truncation_with_counters_line_and_inferred():
    ids = [5, 6, EOS[0]]                       # a 1-wide window, then a 4-wide window (3 accepted, 4 committed) that EOS ends after 2 tokens: 2 cut
    text = report(2, 3, 3, ids, windows="T1:1 T4:1", cut=(1, 2, 0))
    o = sr.reconcile(text, max_new=256, stop_eos=True, eos_ids=EOS)
    assert o["violations"] == [] and o["identity"]["truncated"] == 2
    assert o["truncation_cause"]["eos_windows"] == 1 and o["truncation_cause"]["eos_tokens_cut"] == 2
    no_line = sr.reconcile(report(2, 3, 3, ids, windows="T1:1 T4:1"), max_new=256, stop_eos=True, eos_ids=EOS)
    assert no_line["truncation_cause"]["cause"] == "eos" and no_line["violations"] == []


def test_eos_on_the_last_committed_token_cuts_nothing():
    o = sr.reconcile(report(2, 3, 3, [1, 2, 3, 4, EOS[1]], windows="T1:1 T4:1"), stop_eos=True, eos_ids=EOS)
    assert o["identity"]["truncated"] == 0 and o["truncation_cause"]["cause"] == "none" and o["violations"] == []


def test_counter_mismatch_and_unexplained_cut_are_violations():
    bad = sr.reconcile(report(4, 3, 4, range(6), windows="T1:1 T2:2 T3:1", cut=(0, 0, 0)))
    assert any("spectre counters cut 0 tokens" in v for v in bad["violations"])
    unexplained = sr.reconcile(report(4, 3, 4, range(6), windows="T1:1 T2:2 T3:1"), max_new=100)
    assert any("neither EOS nor --max-new" in v for v in unexplained["violations"])
    over = sr.reconcile(report(1, 1, 1, range(5), windows="T2:1"))
    assert any("delivered exceeds committed" in v for v in over["violations"])


def test_cli_exit_codes(tmp_path):
    good = tmp_path / "g.stdout"
    good.write_text((FX / "cr03_base_8K_a.stdout").read_text())
    assert sr.main([str(good), "--max-new", "256"]) == 0
    assert sr.main([str(good)]) == 1                               # without --max-new the 1 cut token has no stated cause


def test_control_matrix_is_frozen_and_labels_the_not_true_arm():
    m = sm.matrix()
    assert json.loads(sm.OUT.read_text()) == json.loads(json.dumps(m))        # committed == generated
    by = {c["id"]: c for c in m["cells"]}
    assert by["sp-s-off"]["true_no_spec"] and by["sp-s-off"]["spec"] == 0 and not by["sp-s-off"]["drafter_runs"]
    t1 = by["sp-g-mtp-t1"]
    assert not t1["true_no_spec"] and t1["drafter_runs"] and "--mtp-max-t" in t1["args"] and "NOT a true no-spec" in t1["label"]
    assert not any(c["true_no_spec"] for c in m["cells"] if c["mode"] == "generate")
    assert by["sp-g-default"]["verifier_width_cap"] == 4 and by["sp-g-spec8"]["verifier_width_cap"] == 8 and by["sp-g-spec4-nolookup"]["verifier_width_cap"] == 4
    assert by["sp-g-lookup-off"]["args"][-2:] == ["--max-new", "256"] and "--suffix-draft" in by["sp-g-lookup-off"]["args"]
    assert "--suffix-draft" not in by["sp-g-default"]["args"]
# ---------------------------------------------------------------- FEAT-004: server-mode EOS accounting (DONE lines, windows column) and O-02 fixtures
def test_done_lines_parse_with_and_without_the_windows_column():
    recs = sc.parse_done_lines((FX / "server_done_sample.txt").read_text())
    assert [r["finish"] for r in recs] == ["stop", "stop", "length", "stop"]
    assert recs[0]["generated"] == 54 and recs[0]["drafts_accepted"] == 27 and recs[0]["drafts_offered"] == 32 and recs[0]["windows"] == 29
    assert "windows" not in recs[3]
    d = sc.derive_done(recs, verify_width_cap=4)
    assert d["unreconciled"] == [3] and d["violations"] == []
    assert [r.get("undelivered") for r in d["per_request"]] == [2, 2, 1, None]
    assert d["totals"]["windows"] == 29 + 29 + 25 and d["by_finish"] == {"length": 1, "stop": 3}
def test_done_accounting_flags_inconsistent_lines():
    bad = sc.parse_done_lines("DONE 10 5 1.0 1.0 stop 3 4 0 0 0 0 0 0.0 5 0 2\nDONE 3 5 1.0 1.0 maybe 1 2 0 0 0 0 0 0.0 5 0 3\nDONE 4 5 1.0 1.0 stop 5 4 0 0 0 0 0 0.0 5 0 4\n")
    v = sc.derive_done(bad)["violations"]
    assert any("generated 10 exceeds committed 5" in x for x in v) and any("neither stop nor length" in x for x in v) and any("accepted 5 > offered 4" in x for x in v)
def test_o02_server_evidence_reconciles_with_the_done_identity():
    # O-02 sp-s-on: 58 windows, 54 drafts accepted over two requests, 108 tokens delivered, 112 committed (two requests ended end=stop, 2 tokens cut each)
    log = sc.parse_draft_log((FX / "o02_sp_s_on.draft.log").read_text())
    acc = log["lookup"]["drafts_accepted"] + log["drafter"]["drafts_accepted"]
    assert log["windows"] == 58 and acc == 54 and log["windows"] + acc == 112 and 112 - 2 * 54 == 4
    assert log["width_hist"] == {1: 3, 2: 51, 4: 4} and log["lookup"]["windows"] == 4
    assert sc.parse_draft_log((FX / "o02_sp_s_off.draft.log").read_text())["width_hist"] == {1: 110}
def test_o02_lookup_off_generate_fixture_reconciles_through_the_report_parser():
    p = sc.parse_report((FX / "o02_lookup_off_8K.stdout").read_text())
    assert (p["rounds"], p["drafts_accepted"], p["drafts_offered"]) == (144, 113, 134) and p["window_hist"] == {1: 10, 2: 134} and p["accepted_hist"] == {0: 31, 1: 113}
    assert 144 + 113 == 257 and p["decode_tokens"] == 256                # committed 257, delivered 256: one token cut by --max-new
    assert p["draft_ms_per_round"] == 0.584 and p["draft_rounds"] == 143
def test_cli_done_log_option_and_exit_code(tmp_path):
    out = tmp_path / "s.stdout"
    out.write_text((FX / "cr03_base_8K_a.stdout").read_text())
    done = tmp_path / "done.txt"
    done.write_text("DONE 54 33 1.0 1.0 stop 27 32 0 0 0 0 0 0.0 33 0 29\n")
    assert sc.main([str(out), "--done-log", str(done)]) == 0
    done.write_text("DONE 99 33 1.0 1.0 stop 27 32 0 0 0 0 0 0.0 33 0 29\n")
    assert sc.main([str(out), "--done-log", str(done)]) == 1

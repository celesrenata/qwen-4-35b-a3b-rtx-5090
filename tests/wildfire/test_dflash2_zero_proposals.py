"""dflash2_zero_proposals.py on the real G-01 evidence (results/campaign-g-cg-w1-r1/raw/cg-w1-r1/g01-bf16-updf), the natural-window rule and the
PROCEED / REPAIR / INCONCLUSIVE decision."""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import dflash2_zero_proposals as zp  # noqa: E402

G01 = ROOT / "results/campaign-g-cg-w1-r1/raw/cg-w1-r1/g01-bf16-updf"
PIN = ROOT / "work/upstream/basalt"
PATCHES = ROOT / "patches/basalt"


def rec(**kw):
    r = {"window": 0, "session": 0, "pos": 10, "T": 4, "source": "dflash2", "corrupted": False, "anchor": 1, "proposals": [5, 6, 7], "target_rows": [5, 6, 8, 9],
         "sampled": [5, 6, 8, 9], "accepted": 2, "committed": [5, 6, 8], "verify_rows": [0, 1, 2, 3]}
    r.update(kw)
    return r


@pytest.fixture(scope="module")
def g01():
    return zp.g01(G01, PIN if PIN.exists() else None, PATCHES)


def test_g01_numbers_are_the_real_files(g01):
    assert g01["draft_log_windows"] == 17 and g01["draft_log_drafter_windows"] == 17
    assert g01["draft_log_drafts_offered"] == 97 and g01["draft_log_drafts_accepted"] == 90   # 93 % of 97, the server line's acc=93%
    assert g01["width_hist"] == {"1": 2, "2": 1, "6": 1, "8": 13} or g01["width_hist"] == {1: 2, 2: 1, 6: 1, 8: 13}
    assert g01["draft_windows_wider_than_1"] == 15
    assert g01["proposal_records"] == 1 and g01["proposal_record_T"] == [1]
    d = g01["server_done"][0]
    assert d["acc_pct"] == 93 and d["tokens_per_window"] == 6.6 and d["generated"] == 105


def test_g01_has_no_natural_window_and_is_not_credited_from_the_draft_log(g01):
    assert g01["natural"]["natural"] == 0 and g01["natural"]["rejected"] == {"no proposals (T = 1)": 1}
    assert g01["verifier_consumption_evidenced"] is False
    assert "not proposal-and-verifier-row evidence" in g01["what_the_draft_log_does_not_prove"]
    assert g01["verdict"] == "REPAIR" and g01["drafting_indicated_by_draft_log"] is True


@pytest.mark.skipif(not PIN.exists(), reason="the pinned upstream tree is not checked out")
def test_h1_supported_by_the_sources(g01):
    s = g01["source_sites"]
    assert s["pin_batch_round_writes_W_line"] is True and s["pin_batch_round_calls_proposal_record"] is False
    assert s["0013_touches_batch_round"] is False and s["0013_call_sites"] == ["src/program/serve/session_engine.cpp"]
    assert s["0016_adds_batch_round_proposal_record"] is True and s["H1_supported_by_source"] is True


def test_natural_window_rule():
    assert zp.is_natural(rec())[0]
    for kw, why in (({"source": "mtp"}, "source mtp"), ({"source": "lookup"}, "source lookup"), ({"source": "forced_oracle"}, "source forced_oracle"),
                    ({"source": "placeholder"}, "source placeholder"), ({"corrupted": True}, "corrupted"), ({"T": 1, "proposals": []}, "no proposals (T = 1)"),
                    ({"proposals": [5]}, "proposals != T - 1"), ({"target_rows": [5, 6]}, "no verifier row for every window row"),
                    ({"committed": [5]}, "committed != accepted + 1")):
        ok, w = zp.is_natural(rec(**kw))
        assert not ok and w == why, (kw, w)


def test_three_natural_windows_are_required():
    two = zp.natural_windows([rec(window=0), rec(window=1), rec(source="forced_oracle", window=2)])
    assert two["natural"] == 2 and two["rejected"] == {"source forced_oracle": 1}
    three = zp.natural_windows([rec(window=i) for i in range(3)])
    assert three["natural"] == 3 and three["offered"] == 9 and three["accepted"] == 6 and three["consumed_rows"] == 12


def test_reasons_summary():
    recs = [{"ev": "draft_call", "slot": 0, "history_rows": 83, "history_short": True},
            {"ev": "drafts", "slot": 0, "n": 7, "offered": 7, "truncated_by_max_n": False, "conf": [0.9, 0.5], "ids": []},
            {"ev": "window_decision", "reason": "submitted", "submitted": 7, "early_terminated": False},
            {"ev": "window_decision", "reason": "draft_keep_rejected_first_draft", "submitted": 0, "early_terminated": False},
            {"ev": "window_decision", "reason": "submitted", "submitted": 3, "early_terminated": True},
            {"ev": "draft_skipped", "slot": 1}]
    s = zp.reasons_summary(recs)
    assert s["by_reason"] == {"draft_keep_rejected_first_draft": 1, "submitted": 2} and s["submitted_windows"] == 2 and s["early_terminated"] == 1
    assert s["draft_calls"] == 1 and s["draft_skipped"] == 1 and s["history_rows_at_first_call"] == 83 and s["conf_min"] == 0.5


RES_OK = {"pass": True}
NAT3 = {"natural": 3}
REPLAY_OK = {"status": "complete", "earliest_divergence": None, "first_proposals_equal": True}


def test_decision_logic():
    d = zp.decide
    assert d(NAT3, REPLAY_OK, RES_OK, True)["decision"] == "PROCEED"
    assert d(NAT3, {**REPLAY_OK, "earliest_divergence": "l2.q"}, RES_OK, True)["decision"] == "REPAIR"
    assert d(NAT3, {**REPLAY_OK, "first_proposals_equal": False}, RES_OK, True)["decision"] == "REPAIR"
    assert d(NAT3, {"status": "partial"}, RES_OK, True)["decision"] == "INCONCLUSIVE"       # windows without the dump
    assert d(NAT3, None, RES_OK, True)["decision"] == "INCONCLUSIVE"
    assert d(NAT3, REPLAY_OK, RES_OK, False)["decision"] == "INCONCLUSIVE"                   # the engine did not start
    assert d(NAT3, REPLAY_OK, {"pass": False}, True)["decision"] == "INCONCLUSIVE"           # residency not verified
    assert d(NAT3, REPLAY_OK, None, True)["decision"] == "INCONCLUSIVE"
    short = {"natural": 1, "reasons": {"by_reason": {"submitted": 1, "draft_keep_rejected_first_draft": 9}, "draft_calls": 10}}
    assert d(short, REPLAY_OK, RES_OK, True)["decision"] == "REPAIR"                         # a code-controlled cause held the windows at one row
    assert d({"natural": 1, "reasons": {"by_reason": {"bound_context_or_window": 3}, "draft_calls": 3}}, None, RES_OK, True)["decision"] == "INCONCLUSIVE"
    assert d({"natural": 0}, None, RES_OK, True)["decision"] == "INCONCLUSIVE"


def test_cli_natural_gate(tmp_path):
    p = tmp_path / "p.jsonl"
    p.write_text("".join(json.dumps(rec(window=i)) + "\n" for i in range(3)))
    assert zp.main(["natural", "--proposals", str(p)]) == 0
    p.write_text("".join(json.dumps(rec(window=i)) + "\n" for i in range(2)))
    assert zp.main(["natural", "--proposals", str(p)]) == 1
def test_workload_opportunity_floor():
    wl = json.loads((ROOT / "results/wildfire/gridlock/workloads/dflash2-natural.json").read_text())
    assert wl["forced_proposals_as_evidence"] is False and wl["natural_window_required"] == zp.MIN_NATURAL
    assert "--no-capture" in wl["engine_flags_forbidden"] and "--spec-oracle" in wl["engine_flags_forbidden"]
    ok = zp.opportunity({"draft_calls": 40, "history_rows_at_first_call": 120}, wl, [105, 300])
    assert ok["pass"]
    short = zp.opportunity({"draft_calls": 10, "history_rows_at_first_call": 3}, wl, [30])
    assert not short["pass"] and len(short["why"]) == 3
def test_workload_tasks_exist_in_the_task_set():
    import task_eval
    wl = json.loads((ROOT / "results/wildfire/gridlock/workloads/dflash2-natural.json").read_text())
    ids = {t["id"] for t in task_eval.CODING}
    assert set(wl["tasks"]) <= ids


def test_oracle_replay_json_feeds_the_decision():
    ok = {"status": "complete", "earliest_divergence": None, "tolerance": 0.0078125,
          "calls": [{"status": "replayed", "defs": {"mixed_rmsnorm": {"agree": 7, "first_matches": True, "proposals": [1]}}}]}
    s = zp.summarize_replay(ok)
    assert s["status"] == "complete" and s["first_proposals_equal"] is True and zp.decide(NAT3, s, RES_OK, True)["decision"] == "PROCEED"
    bad = {**ok, "earliest_divergence": "l1.attn_out"}
    assert zp.decide(NAT3, zp.summarize_replay(bad), RES_OK, True)["decision"] == "REPAIR"
    nodefs = {"status": "complete", "earliest_divergence": None, "calls": [{"status": "replayed", "defs": None}]}
    assert zp.summarize_replay(nodefs)["first_proposals_equal"] is None
    assert zp.summarize_replay({"status": "no_evidence", "calls": []})["status"] == "no_evidence"
